"""
JamiiTek ChatBot SaaS — Views
NEW APPROACH: William manages ONE Meta account.
- Client provides WhatsApp number only
- William adds Phone Number ID via manage panel
- ONE global webhook URL routes by phone_number_id
"""
import json
import logging
import re
import secrets
import threading

import requests
from datetime import date, timedelta
from django.views.decorators.cache import never_cache
from django.contrib.auth.decorators import login_required


from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse, HttpResponse
from django.contrib import messages
from django.db import transaction
from django.utils import timezone
from django.db.models import Sum, Count
from django.conf import settings

from .models import (
    ChatbotClient, BotConfig, BotService, BotFAQ,
    BotSubscription, SubscriptionPlan, SubscriptionPayment,
    Conversation, Message, BotAnalytics
)
from .ai_engine import BotAIEngine
from .whatsapp import build_services_menu
from .bridge import BaileysHandler
from . import handoff
from . import knowledge
from . import ratelimit
from . import shop
from . import appointments
from . import plans
from apps.contact import contact as _contact
from apps.security import same_site_logout

logger = logging.getLogger('chatbot.views')


# ════════════════════════════════════════════════════════
# HELPERS
# ════════════════════════════════════════════════════════

def _get_or_create_client(user):
    """
    Return the ChatbotClient for this user, creating one if needed.
    Handles users who logged in via the main portal (not chatbot_login).
    """
    client = ChatbotClient.objects.filter(user=user).first()
    if client:
        return client
    # Mhudumu (TeamMember) anafanya kazi kwenye akaunti ya mmiliki wake —
    # hatengenezewi akaunti yake.
    from .account import member_of
    member = member_of(user)
    if member is not None:
        return member.client
    full_name     = user.get_full_name() or user.username
    business_name = user.username
    email         = user.email or f"{user.username}@jamiitek.com"
    phone         = ''
    try:
        from apps.models import Client as PortalClient
        pc = PortalClient.objects.get(user=user)
        full_name     = pc.name or full_name
        business_name = pc.company or pc.name or business_name
        phone         = pc.phone or ''
    except Exception:
        pass
    return ChatbotClient.objects.create(
        user=user, full_name=full_name,
        business_name=business_name, email=email, phone=phone,
    )


def _notify_william(bot):
    """
    Notify William via WhatsApp that a new bot needs setup.
    Sends to WILLIAM_WHATSAPP from settings using master token.
    """
    try:
        master_token = getattr(settings, 'WHATSAPP_MASTER_TOKEN', '')
        william_phone = getattr(settings, 'WILLIAM_WHATSAPP', '')
        william_phone_id = getattr(settings, 'WILLIAM_PHONE_NUMBER_ID', '')

        if not all([master_token, william_phone, william_phone_id]):
            logger.warning("William notification skipped — WILLIAM_WHATSAPP or WILLIAM_PHONE_NUMBER_ID not set")
            return

        msg = (
            f"🤖 *BOT MPYA — INAHITAJI SETUP*\n\n"
            f"👤 Mteja: {bot.client.full_name}\n"
            f"🏢 Biashara: {bot.client.business_name}\n"
            f"📱 WhatsApp: {bot.whatsapp_number}\n"
            f"🤖 Bot: {bot.bot_name}\n\n"
            f"➡️ Hatua: Ingia Meta → Ongeza nambari → Weka Phone ID\n"
            f"🔗 /manage/chatbot/bots/{bot.id}/whatsapp/"
        )

        url = f"https://graph.facebook.com/v19.0/{william_phone_id}/messages"
        payload = {
            "messaging_product": "whatsapp",
            "to": william_phone,
            "type": "text",
            "text": {"body": msg}
        }
        headers = {
            "Authorization": f"Bearer {master_token}",
            "Content-Type": "application/json"
        }
        requests.post(url, json=payload, headers=headers, timeout=10)
        logger.info(f"William notified about new bot: {bot.bot_name}")
    except Exception as e:
        logger.error(f"Failed to notify William: {e}")




# ════════════════════════════════════════════════════════
# SALAMU TUPU / OMBI LA ORODHA / TAARIFA YA BOT KUSIMAMA
# ════════════════════════════════════════════════════════

_GREET_WORDS = {
    'habari', 'hujambo', 'jambo', 'mambo', 'salama', 'shikamoo', 'niaje', 'vipi', 'poa',
    'za', 'yako', 'zako', 'gani', 'asubuhi', 'mchana', 'jioni', 'usiku', 'leo', 'ya',
    'kaka', 'dada', 'bro', 'boss', 'mkuu', 'ndugu', 'rafiki', 'sir', 'madam', 'mama', 'baba',
    'hello', 'hi', 'hey', 'hallo', 'hellow', 'good', 'morning', 'afternoon', 'evening', 'there',
    'salaam', 'salam', 'assalaam', 'assalamu', 'asalaam', 'alaikum', 'aleikum', 'aleykum',
    'karibu', 'sasa', 'mzima', 'mzuri', 'uko', 'upo', 'hapo',
}


def _is_bare_greeting(text):
    """Kweli kama ujumbe ni salamu tu, bila swali wala ombi."""
    words = re.sub(r'[^\w\s]', ' ', (text or '').lower()).split()
    if not words:
        return True          # emoji au alama tu — tuichukulie kama salamu
    if len(words) > 6:
        return False
    return all(w in _GREET_WORDS for w in words)


_MENU_EXACT = {
    'menu', 'huduma', 'huduma zenu', 'huduma zako', 'huduma gani', 'huduma zenu ni zipi',
    'mna huduma gani', 'mnatoa huduma gani', 'orodha', 'orodha ya huduma', 'chaguo',
    'services', 'your services', 'options', 'list', 'mnafanya nini', 'unafanya nini',
    'nini mnafanya', 'mnauza nini', 'bidhaa', 'bidhaa zenu', 'bidhaa gani',
    'what do you offer', 'what can you do', 'what services', 'what services do you offer',
}
_MENU_ASK = re.compile(
    r'^(?:nionyeshe|naomba|nipe|nitumie|tuma|show me|send)\s+(?:the\s+)?'
    r'(?:orodha|huduma|menu|bidhaa|services|list)(?:\s+(?:zenu|zako|ya huduma|your))?$')


def _is_menu_request(text_lower):
    norm = ' '.join(re.sub(r'[^\w\s]', ' ', text_lower).split())
    return norm in _MENU_EXACT or bool(_MENU_ASK.match(norm))


_PAUSE_TEXT = {
    'trial_ended': 'siku 7 za majaribio zimeisha',
    'plan_ended':  'kifurushi chako kimeisha muda wake',
    'suspended':   'huduma imesimamishwa',
    'limit':       'jumbe za kifurushi chako za mwezi huu zimekwisha',
}


def _notify_owner_paused(bot, wa, reason):
    """Taarifa MOJA kwa siku kwa mmiliki kwamba bot imeacha kujibu.

    `cache.add` ni atomic — ikiwa key ipo tayari, haitumi tena. Hivyo
    wateja 50 wakiandika leo, mmiliki anapata ujumbe mmoja, si 50.
    """
    from django.core.cache import cache
    owner = getattr(bot, 'owner_digits', '')
    if not owner:
        return
    key = f'bot_paused_notice:{bot.pk}:{timezone.now().date()}'
    if not cache.add(key, 1, timeout=60 * 60 * 26):
        return
    from django.urls import reverse
    base = getattr(settings, 'SITE_URL', 'https://www.jamiitek.com').rstrip('/')
    try:
        link = base + reverse('chatbot_billing')
    except Exception:
        link = base + '/chatbot/billing/'
    msg = (f"⚠️ *{bot.bot_name}* imeacha kujibu wateja kwa sababu "
           f"{_PAUSE_TEXT.get(reason, 'huduma imesimama')}.\n\n"
           f"Wateja wako wanaendelea kukuandikia — wajibu mwenyewe, au "
           f"iwashe tena bot hapa:\n{link}")
    try:
        wa.send_text(owner, msg)
    except Exception:
        logger.exception('[%s] taarifa ya bot kusimama haikutumwa', bot.session_name)

# ════════════════════════════════════════════════════════
# JE, HILI NI JINA?
# ════════════════════════════════════════════════════════
# Awali hatua ya `collect_name` ilikubali CHOCHOTE kama jina. Mteja
# aliyeuliza "Unafanyaje kazi" alijibiwa "Karibu sana, Unafanyaje kazi!"
# — swali lake likahifadhiwa kama jina lake, na hakujibiwa.
#
# Sasa: kama ujumbe hauonekani kama jina, hatukusanyi jina — tunajibu
# swali lake. Jina si muhimu kiasi cha kumzuia mteja anayetaka kununua.

_NAME_PREFIXES = re.compile(
    r"^\s*(?:naitwa|jina\s+langu\s+ni|jina\s+langu|mimi\s+ni|mimi\s+naitwa|ni\s+mimi|"
    r"my\s+name\s+is|my\s+name'?s|i\s+am|i'?m|call\s+me|it'?s|this\s+is)\s+",
    re.IGNORECASE)

# Maneno yanayoonyesha swali au ombi, si jina
_NOT_NAME_WORDS = {
    # maswali — Kiswahili
    'nini', 'vipi', 'gani', 'je', 'wapi', 'lini', 'nani', 'kwanini', 'ngapi', 'bei',
    'unaitwa', 'unafanya', 'unafanyaje', 'inafanyaje', 'inakuwaje', 'unaweza', 'mnaweza',
    'mnauza', 'unauza', 'mnapatikana', 'mpo', 'upo', 'naweza', 'nawezaje', 'kiasi',
    # maombi
    'nataka', 'naomba', 'nahitaji', 'tafadhali', 'msaada', 'nisaidie', 'huduma', 'oda', 'order',
    # maswali — Kiingereza
    'what', 'how', 'why', 'where', 'when', 'who', 'which', 'can', 'could', 'do', 'does',
    'is', 'are', 'price', 'cost', 'much', 'help', 'want', 'need', 'please',
}

# Salamu na maneno mafupi ya kawaida — si majina
_GREETINGS = {
    'habari', 'hujambo', 'jambo', 'mambo', 'salama', 'shikamoo', 'niaje', 'poa', 'sawa',
    'asante', 'ahsante', 'ndiyo', 'ndio', 'hapana', 'karibu', 'hello', 'hi', 'hey', 'hallo',
    'ok', 'okay', 'yes', 'no', 'thanks', 'good', 'morning', 'afternoon', 'evening',
    'habari za asubuhi', 'habari za mchana', 'habari za jioni', 'good morning',
}


def _lang_ctx(request):
    """Lugha ya kurasa za usajili/kuingia (wageni hawapiti context processor)."""
    from .i18n import lang_of
    return {'jb_lang': lang_of(request)}


def _extract_name(text):
    """Rudisha jina kama ujumbe unaonekana kuwa jina, vinginevyo None.

    Inakubali: "Salum", "Salum Magere", "Naitwa Salum", "Jina langu ni Salum",
    "I'm Salum". Inakataa maswali, maombi, salamu, namba, na sentensi ndefu.
    """
    raw = (text or '').strip()
    if not raw or '?' in raw or len(raw) > 60:
        return None
    if raw.lower().strip(' .!,') in _GREETINGS:
        return None

    cand = _NAME_PREFIXES.sub('', raw).strip(' .!,;:')
    if not cand or re.search(r'\d', cand) or len(cand) > 40:
        return None

    words = cand.split()
    if not (1 <= len(words) <= 4):
        return None

    for w in words:
        lw = w.lower().strip(" .,!'-")
        if lw in _NOT_NAME_WORDS or lw in _GREETINGS:
            return None
        # Kiswahili: "-je" mwishoni ni swali la "vipi" (unafanyaje, inakuwaje)
        if len(lw) > 5 and lw.endswith('je'):
            return None
        # Herufi pekee (pamoja na herufi za lugha nyingine), ' na -
        if not re.fullmatch(r"[^\W\d_]+(?:['-][^\W\d_]+)*", w):
            return None

    return ' '.join(w[:1].upper() + w[1:] for w in words)

# ════════════════════════════════════════════════════════
# AUTHENTICATION
# ════════════════════════════════════════════════════════

def chatbot_register(request):
    # Vifurushi HAVIONYESHWI hapa kwa makusudi. Watu wengi walifika kwenye
    # fomu na kuacha wakidhani watakatwa pesa mara moja. Mteja anaanza
    # kwenye kifurushi cha Bure (angalia action 'deploy' kwenye setup
    # wizard), na anaboresha pale anapohitaji zaidi.
    from . import referrals
    from .i18n import COUNTRIES, currency_for_country, detect_country, lang_of, t as _t
    if request.method != 'POST':
        # ?ref=MSIMBO — link ya rufaa ya mteja mwingine
        referrals.remember(request)
    # Nchi: Tanzania -> bei kwa TZS; nyingine -> dola (JamiiBot inauzwa nje pia)
    country = (request.POST.get('country') or '').strip() if request.method == 'POST' else ''
    if country not in COUNTRIES:
        country = detect_country(request) or 'Tanzania'
    form_ctx = {'countries': COUNTRIES, 'country': country, **_lang_ctx(request)}
    if request.method == 'POST':
        data = request.POST
        errors = []

        username  = data.get('username', '').strip().lower()
        password  = data.get('password', '')
        # Fomu mpya haina "rudia nenosiri" — ina kitufe cha kuonyesha
        # nenosiri badala yake (sehemu moja pungufu). Ikitumwa, bado
        # inakaguliwa, ili fomu za zamani zilizo kwenye cache zisivunjike.
        password2 = data.get('password2')
        email     = data.get('email', '').strip()
        full_name = data.get('full_name', '').strip()
        business  = data.get('business_name', '').strip()
        phone     = data.get('phone', '').strip()

        # Cloudflare Turnstile — anti-bot. Inapita kimyakimya kama
        # TURNSTILE_ENABLED = False (keys hazijawekwa), kwa hiyo fomu
        # inaendelea kufanya kazi kabla ya kuweka keys.
        from apps.turnstile import verify_token, get_client_ip
        ok, _codes = verify_token(request.POST.get('cf-turnstile-response'),
                                  get_client_ip(request))
        if not ok:
            errors.append(_t(request, "Please complete the security check and try again."))

        if not all([username, password, email, full_name, business]):
            errors.append(_t(request, "Please fill in all required fields."))
        if User.objects.filter(username__iexact=username).exists():
            errors.append(_t(request, "That username is already taken."))
        if email and User.objects.filter(email__iexact=email).exists():
            errors.append(_t(request, "That email is already registered."))
        if password2 is not None and password != password2:
            errors.append("Passwords do not match.")
        from apps.security import password_problems
        errors += password_problems(password, username, email, full_name)

        if errors:
            for e in errors:
                messages.error(request, e)
            return render(request, 'chatbot/portal/register.html', form_ctx)

        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=username, password=password, email=email,
                    first_name=full_name.split()[0] if full_name else ''
                )
                cb_client = ChatbotClient.objects.create(
                    user=user, full_name=full_name, business_name=business,
                    email=email, phone=phone, country=country,
                    currency=currency_for_country(country),
                    # William (Des 21 2026): dashibodi ni Kiingereza kwanza; Kiswahili
                    # kama mtu amekichagua mwenyewe kwenye ukurasa wa usajili.
                    ui_language=request.session.get('jb_lang') if request.session.get('jb_lang') in ('en', 'sw') else 'en',
                )
                referrals.attach(cb_client, request)
                login(request, user)
                # Wizard inayofuata ifunguke bila swali la database
                from . import wizard_state
                transaction.on_commit(lambda: wizard_state.prime(user, cb_client.pk, cb_client.ui_language))
                messages.success(request, _t(request, "Welcome! Now create your first bot."))
                return redirect('chatbot_setup_wizard')
        except Exception as e:
            logger.exception(f"Registration error: {e}")
            messages.error(request, _t(request, "A technical error occurred. Please try again."))

    return render(request, 'chatbot/portal/register.html', form_ctx)


@never_cache   # ukurasa wa login usikae kwenye cache ya browser (token ya zamani)
def chatbot_login(request):
    # Ameshaingia (JamiiBot, Client Portal au Web Builder) → dashboard moja kwa moja.
    # Akaunti ni moja kwa sehemu zote tatu (apps/accounts_link.py).
    if request.user.is_authenticated:
        if not request.user.is_staff:
            _get_or_create_client(request.user)
        return redirect('chatbot_dashboard')

    if request.method == 'POST':
        # Cloudflare Turnstile — anti-bot (pass-through kama keys hazijawekwa)
        from apps.turnstile import verify_token, get_client_ip
        ok, _codes = verify_token(request.POST.get('cf-turnstile-response'),
                                  get_client_ip(request))
        if not ok:
            messages.error(request, "Please complete the security check and try again.")
            return render(request, 'chatbot/portal/login.html', _lang_ctx(request))

        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        if '@' in username:   # email badala ya username (kama Web Builder)
            from django.contrib.auth.models import User as _U
            u = _U.objects.filter(email__iexact=username).first()
            if u:
                username = u.username
        user = authenticate(request, username=username, password=password)

        if user and not user.is_staff:
            # Akaunti ya Portal au Web Builder inaingia pia — profile ya bot inatengenezwa
            _get_or_create_client(user)
            login(request, user)
            return redirect('chatbot_dashboard')

        elif user and user.is_staff:
            # Staff/admin — just log in and go to dashboard
            login(request, user)
            return redirect('chatbot_dashboard')

        if getattr(request, 'login_locked', False):
            from apps.security import lockout_message
            messages.error(request, lockout_message(request))
        else:
            messages.error(request, "Invalid username or password.")

    return render(request, 'chatbot/portal/login.html', _lang_ctx(request))


@same_site_logout
def chatbot_logout(request):
    logout(request)
    return redirect('chatbot_login')


# ════════════════════════════════════════════════════════
# SETUP WIZARD
# ════════════════════════════════════════════════════════

def _wizard_selected(request, state):
    """Hali ya wizard kwa bot iliyochaguliwa kwenye "My Bots".

    `wizard_state` (RAM) inashika bot mpya zaidi ya mteja. Mteja wa Pro
    akichagua bot nyingine, tunaisoma kutoka database (swali moja la ziada,
    kwa wenye bot zaidi ya moja pekee).
    """
    from . import account, wizard_state
    chosen = request.session.get(account.SESSION_BOT)
    if not chosen or (state['bot'] and str(state['bot']['id']) == str(chosen)):
        return state
    row = (BotConfig.objects.filter(pk=chosen, client_id=state['client_id'])
           .values(*wizard_state.BOT_FIELDS).first())
    if not row:
        return state
    return dict(state, bot=row, services=wizard_state._services(row['id']))


@login_required(login_url='chatbot_login')
@never_cache   # HTML ina CSRF token ya mtumiaji — isikae kwenye cache ya browser
def chatbot_setup_wizard(request):
    # ══════════════════════════════════════════════════════
    # WIZARD: HATUA 3 — Biashara, Huduma, Kuanza
    # ══════════════════════════════════════════════════════
    # Zamani zilikuwa 6 (biashara, jumbe, huduma, FAQs, namba, mpango).
    # Jumbe na FAQs zilimtaka mmiliki ABASHIRI kabla hajaona bot ikifanya kazi;
    # zimehamia /chatbot/config/ na /chatbot/knowledge/ baada ya kuanza.
    #
    # KASI (Des 16 2026, lengo la mmiliki: fomu ionekane < 0.4s):
    #   GET  — hakuna swali la database: hali ya mteja inatoka RAM
    #          (wizard_state). CSS yote iko ndani ya ukurasa.
    #   POST — JavaScript inatuma kwa fetch (kichwa X-JT-Wizard) na kubadilisha
    #          hatua papo hapo bila kupakia ukurasa; jibu ni JSON. Bila JS
    #          fomu zinafanya kazi kama zamani (redirect).
    from . import wizard_state

    try:
        step = int(request.GET.get('step', 1))
    except (TypeError, ValueError):
        step = 1
    step = min(max(step, 1), 3)
    editing = bool(request.GET.get('edit'))
    is_fetch = request.headers.get('X-JT-Wizard') == '1'

    if request.method != 'POST':
        state = wizard_state.get(request.user, with_services=True)
        if state.get('member'):     # wahudumu hawagusi mipangilio ya bot
            return redirect('chatbot_conversations')
        state = _wizard_selected(request, state)
        # Lugha (EN/SW) kutoka kwenye hali ya RAM: {% t %} haisomi database tena
        from .i18n import LANGS, SESSION_KEY
        if request.session.get(SESSION_KEY) not in LANGS and state.get('ui_language') in LANGS:
            request._jb_lang = state['ui_language']
        bot = state['bot']
        # Bot iliyokwisha anza (active/pending) — dashboard, isipokuwa anahariri
        if bot and bot['status'] in ('active', 'pending') and not editing and step == 1:
            return redirect('chatbot_dashboard')
        if not bot and step > 1:
            step = 1
        return render(request, 'chatbot/portal/wizard.html', {
            'step': step, 'bot': bot or {}, 'services': state.get('services', []),
            'editing': editing, 'errors': {},
        })

    from .account import is_member
    if is_member(request):
        return redirect('chatbot_conversations')
    # Bot iliyochaguliwa (Pro ina bot 3) — awali ilikuwa `client.bots.first()`
    client, bot = _client_and_bot(request)
    action = request.POST.get('action')

    def done(next_url, **data):
        if is_fetch:
            return JsonResponse({'ok': True, **data})
        return redirect(next_url)

    def failed(errors, back_step, form_bot=None):
        from .i18n import lang_of, tr
        lang = lang_of(request)
        errors = {k: tr(lang, v) for k, v in errors.items()}
        if is_fetch:
            return JsonResponse({'ok': False, 'errors': errors}, status=400)
        for msg in errors.values():
            messages.error(request, msg)
        state = wizard_state.get(request.user, with_services=True)
        return render(request, 'chatbot/portal/wizard.html', {
            'step': back_step, 'bot': form_bot or state['bot'] or {},
            'services': state.get('services', []), 'editing': editing, 'errors': errors,
        }, status=400)

    # ── HATUA 1: Biashara ──
    if action == 'save_step1':
        data = {
            'bot_name':        request.POST.get('bot_name', '').strip()[:100],
            'business_name':   request.POST.get('business_name', '').strip()[:200],
            'description':     request.POST.get('description', '').strip()[:4000],
            'whatsapp_number': request.POST.get('whatsapp_number', '').strip()[:20],
            'language':        request.POST.get('language', 'sw+en'),
            'tone':            request.POST.get('tone', 'friendly'),
        }
        if data['language'] not in dict(BotConfig.LANGUAGE_CHOICES):
            data['language'] = 'sw+en'
        if data['tone'] not in dict(BotConfig.TONE_CHOICES):
            data['tone'] = 'friendly'

        errors = {}
        if not data['bot_name']:
            errors['bot_name'] = "Give your bot a name."
        if not data['business_name']:
            errors['business_name'] = "Enter your business name."
        if not data['description']:
            errors['description'] = "Tell the bot what your business does."
        digits = re.sub(r'\D', '', data['whatsapp_number'])
        if data['whatsapp_number'] and not (7 <= len(digits) <= 15):
            errors['whatsapp_number'] = "This WhatsApp number doesn't look right. Example: +255 712 345 678"
        if errors:
            return failed(errors, 1, form_bot=data)

        if bot:
            for k, v in data.items():
                if k == 'whatsapp_number' and not v:
                    continue
                setattr(bot, k, v)
            bot.save()
        else:
            bot = BotConfig.objects.create(
                client=client,
                greeting_msg=f"Karibu {{name}}! Mimi ni {data['bot_name']} wa {data['business_name']}. Nitakusaidiaje?",
                **data,
            )
        return done('/chatbot/setup/?step=2' + ('&edit=1' if editing else ''), bot_id=bot.id)

    # ── Jumbe: sasa ziko /chatbot/config/, si kwenye wizard ──
    elif action == 'save_step2':
        if not bot: return redirect('/chatbot/setup/?step=1')
        bot.greeting_msg      = request.POST.get('greeting_msg', bot.greeting_msg)
        bot.fallback_msg      = request.POST.get('fallback_msg', bot.fallback_msg)
        bot.human_handoff_msg = request.POST.get('human_handoff_msg', bot.human_handoff_msg)
        bot.collect_name      = request.POST.get('collect_name') == 'on'
        bot.collect_phone     = request.POST.get('collect_phone') == 'on'
        bot.save()
        return redirect('/chatbot/config/')

    # ── HATUA 2: Huduma ──
    elif action == 'add_service':
        if not bot:
            return failed({'service_name': "Save your business details first."}, 1)
        name  = request.POST.get('service_name', '').strip()[:150]
        desc  = request.POST.get('service_desc', '').strip()
        price = request.POST.get('service_price', '').strip()[:100]
        errors = {}
        if not name:
            errors['service_name'] = "Enter the product or service name."
        if not desc:
            errors['service_desc'] = "Add a short detail, for example the size or what's included."
        if errors:
            return failed(errors, 2)
        s = BotService.objects.create(bot=bot, name=name, description=desc, price=price)
        return done('/chatbot/setup/?step=2' + ('&edit=1' if editing else ''),
                    service={'id': s.id, 'name': s.name, 'description': s.description, 'price': s.price})

    elif action == 'delete_service':
        if bot:
            sid = request.POST.get('service_id', '')
            if sid.isdigit():
                for s in BotService.objects.filter(id=int(sid), bot=bot):
                    s.delete()   # moja moja ili signal ifute hali ya wizard
        return done('/chatbot/setup/?step=2' + ('&edit=1' if editing else ''))

    elif action == 'next_step2':
        if not bot:
            return failed({'bot_name': "Save your business details first."}, 1)
        _notify_william(bot)
        return done('/chatbot/setup/?step=3' + ('&edit=1' if editing else ''))

    # ── FAQs: sasa ziko /chatbot/config/ na /chatbot/knowledge/ ──
    # Kuuliza FAQs kabla mteja hajaanza ni kumtaka abashiri maswali
    # ambayo wateja HAWAJAULIZA. Mfumo wa maarifa sasa unayajifunza
    # kutoka maswali halisi — bot ikishindwa, swali linaingia kwenye
    # orodha na mmiliki analijibu mara moja.
    elif action == 'add_faq':
        if bot:
            q = request.POST.get('faq_question', '').strip()
            a = request.POST.get('faq_answer', '').strip()
            if q and a:
                BotFAQ.objects.create(bot=bot, question=q, answer=a)
        return redirect(_local_next(request, '/chatbot/config/'))

    elif action == 'delete_faq':
        if bot:
            BotFAQ.objects.filter(id=request.POST.get('faq_id'), bot=bot).delete()
        return redirect(_local_next(request, '/chatbot/config/'))

    # ── HATUA 3: Mpango + kuanza ──
    elif action == 'deploy':
        if not bot:
            messages.error(request, "Please start from step 1.")
            return redirect('/chatbot/setup/?step=1')

        # Hakuna majaribio (mmiliki, Des 17 2026): kila mteja mpya anaanza
        # kwenye kifurushi cha Bure, na anaboresha kwa malipo yaliyothibitishwa
        # (billing.verify_payment / Pesapal) akihitaji zaidi. plan_id ya fomu
        # inapuuzwa — vinginevyo mteja angejipa kifurushi cha kulipia bure.
        plan = plans.free_plan()
        if not plan:
            messages.error(request, "No plan is set up yet. Please contact our team.")
            # Ilikuwa step 6 — hatua isiyokuwepo; template ilionyesha ukurasa mtupu.
            return redirect('/chatbot/setup/?step=3')

        # Bot iliyosimamishwa na admin inarudishwa na staff tu — awali
        # kubonyeza "Deploy" tena kuliirudisha hewani.
        if bot.status == 'suspended' or bot.admin_suspended_reason:
            messages.error(request, "Your bot has been paused by JamiiTek. Please contact our team.")
            return redirect('chatbot_dashboard')

        # Bot ya pili/ya tatu (Pro): inafuata kifurushi cha bot ya kwanza.
        first = plans.primary_bot(client)
        if first is not None and first.pk != bot.pk:
            main = first.subscription
            sub, created = BotSubscription.objects.get_or_create(
                bot=bot, defaults={'plan': main.plan, 'status': main.status,
                                   'end_date': main.end_date, 'trial_ends': main.trial_ends})
        else:
            sub, created = BotSubscription.objects.get_or_create(
                bot=bot, defaults={'plan': plan, 'status': 'active'})
        if created and sub.usage_period_start is None:
            sub.usage_period_start = sub._period_start()
            sub.save(update_fields=['usage_period_start'])
        if getattr(bot, '_jb_memo', None) is not None:
            bot._jb_memo = {}       # kifurushi kipya — usitumie jibu la zamani la account_sub
        has_wa = plans.has(bot, 'whatsapp')

        # Zamani bot ilikaa 'pending' hadi William aweke Meta phone ID
        # kwa mkono — mteja alisubiri saa 24. Kwa Baileys hakuna cha
        # kusubiri: bot inaanza mara moja kwenye kifurushi chake (Bure: chat
        # ya tovuti; 5,000/= na kuendelea: WhatsApp, QR inafunguka).
        bot.status      = 'active'
        bot.is_active   = True
        bot.deployed_at = timezone.now()
        bot.save()

        # Anzisha session ili QR iwe tayari mteja anapofika ukurasa
        # (Bure haina WhatsApp — hakuna session ya kuanzisha)
        try:
            from apps.chatbot import bridge
            if has_wa and bridge.is_configured():
                bridge.start_session(bot.session_name)
        except Exception:
            logger.warning('Haikuweza kuanzisha session %s', bot.session_name)

        # Rufaa: rafiki aliyealikwa ameanza — wote wawili wanapata jumbe za ziada
        try:
            from . import referrals
            if referrals.reward(client):
                messages.success(request, f"🎁 Wewe na aliyekualika mmepata jumbe {plans.REFERRAL_BONUS} za ziada.")
        except Exception:
            logger.exception('zawadi ya rufaa imeshindwa')

        if not has_wa:
            from .i18n import t as _t
            messages.success(request, _t(request, "Your bot is ready on the Free plan. Add it to your website now. Upgrade any time for WhatsApp and more messages."))
            return redirect('chatbot_website')
        messages.success(request, f"🎉 Bot yako '{bot.bot_name}' iko tayari! Iunganishe na WhatsApp sasa.")
        return redirect('chatbot_connect')

    return redirect('/chatbot/setup/?step=%d' % step)


# ════════════════════════════════════════════════════════
# CLIENT PORTAL
# ════════════════════════════════════════════════════════

@login_required(login_url='chatbot_login')
def chatbot_dashboard(request):
    # Mteja asiye na bot anaenda kwenye wizard bila kuuliza database (RAM, wizard_state)
    from . import wizard_state
    if not wizard_state.get(request.user)['bot']:
        return redirect('chatbot_setup_wizard')
    client, bot = _client_and_bot(request)
    if not bot:
        return redirect('chatbot_setup_wizard')

    # Kila namba ya ukurasa huu (hesabu, mauzo, oda ya karibuni, swali la
    # maarifa, chati ya siku 7) inakuja kwa swali MOJA la database (onetrip).
    # Mazungumzo (yanayokusubiri kwanza) ni swali la pili. Kifurushi (`sub`)
    # kilikuja pamoja na bot kwenye account.resolve.
    from datetime import datetime, time as _time
    from django.db.models import Subquery
    from . import onetrip
    from . import inbox as _inbox
    from .models import KnowledgeGap, Order
    msgs = Message.objects.filter(conversation__bot=bot)
    user_msgs = msgs.filter(role='user')
    convs = Conversation.objects.filter(bot=bot)
    open_orders = Order.objects.filter(bot=bot, status__in=Order.OPEN_STATUSES).order_by('-created_at')
    gaps = KnowledgeGap.objects.filter(bot=bot, status__in=('open', 'drafted')).order_by('-times_asked', '-last_asked_at')

    def _start(d):
        return timezone.make_aware(datetime.combine(d, _time.min))

    def _day(d, field='created_at'):
        return {f'{field}__gte': _start(d), f'{field}__lt': _start(d) + timedelta(days=1)}

    today = date.today()
    yday = today - timedelta(days=1)
    week = [today - timedelta(days=6 - i) for i in range(7)]
    week_from = _start(week[0])
    sold = Order.objects.filter(bot=bot).exclude(status='cancelled')
    parts = {'convs': onetrip.count(convs),
             'users': onetrip.count(convs, distinct='customer_phone'),
             'msgs': onetrip.count(msgs),
             'today': onetrip.count(msgs.filter(**_day(today))),
             'chats': onetrip.count(user_msgs.filter(**_day(today)), distinct='conversation'),
             'chats_y': onetrip.count(user_msgs.filter(**_day(yday)), distinct='conversation'),
             'new': onetrip.count(convs.filter(**_day(today, 'started_at'))),
             'new_y': onetrip.count(convs.filter(**_day(yday, 'started_at'))),
             'sales': onetrip.total(sold.filter(**_day(today)), 'total'),
             'sales_y': onetrip.total(sold.filter(**_day(yday)), 'total'),
             'wk_chats': onetrip.count(user_msgs.filter(created_at__gte=week_from), distinct='conversation'),
             'wk_hand': onetrip.count(convs.filter(handoff_at__gte=week_from).exclude(handoff_by='owner')),
             'waiting': onetrip.count(convs.filter(is_human_handoff=True)),
             'o_n': onetrip.count(open_orders),
             'o_code': Subquery(open_orders.values('code')[:1]),
             'o_total': Subquery(open_orders.values('total')[:1]),
             'o_name': Subquery(open_orders.values('customer_name')[:1]),
             'g_n': onetrip.count(gaps),
             'g_id': Subquery(gaps.values('id')[:1]),
             'g_q': Subquery(gaps.values('question')[:1]),
             'g_x': Subquery(gaps.values('times_asked')[:1])}
    for i, d in enumerate(week):
        parts[f'd{i}'] = onetrip.count(user_msgs.filter(**_day(d)))
    n = onetrip.fetch(bot, **parts)
    total_convs, unique_users = n['convs'] or 0, n['users'] or 0
    total_msgs, today_msgs = n['msgs'] or 0, n['today'] or 0
    analytics_7d = [{'date': d.strftime('%d %b'), 'count': n[f'd{i}'] or 0}
                    for i, d in enumerate(week)]
    # Chati inachorwa na HTML/CSS (awali Chart.js ~200KB kutoka CDN kila ziara)
    peak = max([d['count'] for d in analytics_7d] + [1])
    chart = [{**d, 'day': week[i].strftime('%a'), 'today': i == 6,
              'pct': max(4, round(d['count'] * 100 / peak)) if d['count'] else 0}
             for i, d in enumerate(analytics_7d)]

    def _delta(now, before):
        now, before = now or 0, before or 0
        if not before:
            return {'up': now > 0, 'pct': None, 'diff': now}
        return {'up': now >= before, 'pct': round(abs(now - before) * 100 / before), 'diff': now - before}

    wk_chats, wk_hand = n['wk_chats'] or 0, n['wk_hand'] or 0
    auto = round((wk_chats - min(wk_hand, wk_chats)) * 100 / wk_chats) if wk_chats else None
    pts = [d['count'] for d in analytics_7d]
    lo, hi = min(pts), max(pts) or 1
    spark = ' '.join(f"{'M' if i == 0 else 'L'}{i * 100 / 6:.1f} {28 - (v - lo) * 24 / ((hi - lo) or 1):.1f}"
                     for i, v in enumerate(pts))
    kpis = [
        {'key': 'chats', 'label': 'Chats today', 'value': n['chats'] or 0, 'fmt': '', 'url': 'chatbot_conversations',
         'delta': _delta(n['chats'], n['chats_y']), 'spark': spark},
        {'key': 'new', 'label': 'New customers', 'value': n['new'] or 0, 'fmt': '', 'url': 'chatbot_contacts',
         'delta': _delta(n['new'], n['new_y'])},
        {'key': 'sales', 'label': 'Sales today', 'value': n['sales'] or 0, 'fmt': 'money', 'url': 'chatbot_orders',
         'delta': _delta(n['sales'], n['sales_y'])},
        {'key': 'auto', 'label': 'Answered by bot', 'value': auto if auto is not None else 0, 'fmt': 'pct',
         'url': 'chatbot_reports', 'week': True, 'empty': auto is None},
    ]

    # Mazungumzo: yanayokusubiri kwanza (mrefu zaidi juu), kisha ya karibuni
    from django.db.models import F
    rows = _inbox.decorate(_inbox.with_last_message(
        bot.conversations.order_by(F('is_human_handoff').desc(), F('handoff_at').asc(nulls_last=True),
                                   '-last_message_at'))[:8])
    now = timezone.now()
    waiting_convs = []
    for c in rows:
        if c.is_human_handoff:
            c.wait_min = max(1, int((now - (c.handoff_at or c.last_message_at)).total_seconds() // 60))
            waiting_convs.append(c)
    recent_convs = [c for c in rows if not c.is_human_handoff][:6] or rows[:6]
    waiting = n['waiting'] or 0
    longest = waiting_convs[0].wait_min if waiting_convs else 0

    context = {
        'client': client, 'bot': bot,
        'sub': getattr(bot, 'subscription', None),
        'total_convs': total_convs, 'total_msgs': total_msgs,
        'today_msgs': today_msgs, 'unique_users': unique_users,
        'analytics_7d': json.dumps(analytics_7d),
        'chart': chart, 'chart_peak': peak, 'week_msgs': sum(d['count'] for d in analytics_7d),
        'kpis': kpis, 'auto': auto, 'waiting': waiting, 'longest': longest,
        'waiting_convs': waiting_convs, 'recent_convs': recent_convs,
        'order_n': n['o_n'] or 0, 'order_code': n['o_code'], 'order_total': n['o_total'] or 0,
        'order_name': n['o_name'] or '',
        'gap_n': n['g_n'] or 0, 'gap_q': n['g_q'] or '', 'gap_x': n['g_x'] or 0,
        'needs_n': waiting + (n['o_n'] or 0) + (1 if n['g_n'] else 0),
        'hour': timezone.localtime().hour,
    }
    return render(request, 'chatbot/portal/dashboard.html', context)


def chatbot_live(request):
    """
    GET ?k=<tiketi>&since=<seq> — dashibodi inauliza kila sekunde: wageni walio
    online sasa na matukio mapya (ujumbe, mteja anakuhitaji, oda). Inasoma RAM
    tu (pulse.py): hakuna session, mtumiaji wala database, kwa hiyo ni ~1ms.
    """
    from . import pulse
    bid = pulse.check(request.GET.get('k', ''))
    if not bid:
        return JsonResponse({'error': 'tiketi'}, status=403)
    try:
        since = int(request.GET.get('since') or 0)
    except ValueError:
        since = 0
    resp = JsonResponse(pulse.snapshot(bid, since))
    resp['Cache-Control'] = 'no-store'
    return resp


@login_required(login_url='chatbot_login')
def chatbot_config(request):
    client, bot = _client_and_bot(request)
    if not bot:
        messages.warning(request, "Please complete your bot setup first.")
        return redirect('chatbot_setup_wizard')

    if request.method == 'POST':
        section = request.POST.get('section')

        if section == 'basic':
            bot.bot_name    = request.POST.get('bot_name', bot.bot_name)
            bot.description = request.POST.get('description', bot.description)
            bot.language    = request.POST.get('language', bot.language)
            bot.tone        = request.POST.get('tone', bot.tone)
            bot.save(); messages.success(request, "Taarifa za msingi zimehifadhiwa.")

        elif section == 'messages':
            bot.greeting_msg      = request.POST.get('greeting_msg', bot.greeting_msg)
            bot.fallback_msg      = request.POST.get('fallback_msg', bot.fallback_msg)
            bot.human_handoff_msg = request.POST.get('human_handoff_msg', bot.human_handoff_msg)
            bot.save(); messages.success(request, "Ujumbe wa bot umehifadhiwa.")

        elif section == 'add_service':
            name = request.POST.get('service_name', '').strip()
            desc = request.POST.get('service_desc', '').strip()
            if name and desc:
                BotService.objects.create(bot=bot, name=name, description=desc,
                    price=request.POST.get('service_price', '').strip())
                messages.success(request, f"Huduma '{name}' imeongezwa.")

        elif section == 'delete_service':
            BotService.objects.filter(id=request.POST.get('service_id'), bot=bot).delete()
            messages.success(request, "Huduma imefutwa.")

        elif section == 'add_faq':
            q = request.POST.get('faq_question', '').strip()
            a = request.POST.get('faq_answer', '').strip()
            if q and a:
                BotFAQ.objects.create(bot=bot, question=q, answer=a)
                messages.success(request, "FAQ imeongezwa.")

        elif section == 'delete_faq':
            BotFAQ.objects.filter(id=request.POST.get('faq_id'), bot=bot).delete()
            messages.success(request, "FAQ imefutwa.")

        elif section == 'ai':
            from .ai_engine import PROVIDERS
            failed = set()
            for provider, info in PROVIDERS.items():
                key = request.POST.get(f'{provider}_api_key', '').strip()
                if request.POST.get(f'delete_{provider}') or (provider == 'gemini' and request.POST.get('delete_key')):
                    _, msg = bot.set_ai_key(provider, '')
                    messages.info(request, msg)
                elif key:
                    ok, msg = bot.set_ai_key(provider, key)
                    (messages.success if ok else messages.error)(request, msg)
                    if not ok:
                        failed.add(provider)
            engine = request.POST.get('ai_engine', 'groq')
            if engine in PROVIDERS:
                if engine not in failed:
                    bot.ai_model = engine
                    bot.save(update_fields=['ai_model'])
                    label = PROVIDERS[engine]['label']
                    if bot.ai_key(engine):
                        messages.success(request, f"Your bot now replies with {label}.")
                    else:
                        messages.warning(request, f"Add your {label} API key — until then the bot replies with Groq.")
            elif bot.ai_model in PROVIDERS:
                bot.ai_model = ''
                bot.save(update_fields=['ai_model'])
                messages.success(request, "Your bot now replies with Groq.")
            from django.urls import reverse
            return redirect(reverse('chatbot_config') + '#ai')

        return redirect('chatbot_config')

    from .ai_engine import PROVIDERS
    engine = bot.ai_model if bot.ai_model in PROVIDERS else 'groq'
    ai_engines = [
        {'id': p, 'label': info['label'], 'prefix': info['prefix'],
         'key': bool(bot.ai_key(p)), 'masked': bot.ai_key_masked(p)}
        for p, info in PROVIDERS.items()
    ]
    return render(request, 'chatbot/portal/config.html', {
        'client': client, 'bot': bot,
        'services': bot.services.all(), 'faqs': bot.faqs.all(),
        'ai_engine': engine, 'ai_engines': ai_engines,
    })


@login_required(login_url='chatbot_login')
def chatbot_conversations(request):
    client, bot = _client_and_bot(request)
    if not bot:
        messages.warning(request, "Complete your bot setup to view conversations.")
        return redirect('chatbot_setup_wizard')
    from . import inbox
    convs  = bot.conversations.order_by('-last_message_at')

    # Hesabu tano kwa swali MOJA la database (onetrip)
    from . import onetrip
    c = onetrip.fetch(
        bot, total=onetrip.count(convs),
        users=onetrip.count(convs, distinct='customer_phone'),
        today=onetrip.count(convs.filter(started_at__date=date.today())),
        waiting=onetrip.count(convs.filter(is_human_handoff=True)),
        msgs=onetrip.count(Message.objects.filter(conversation__bot=bot)))
    c = {k: v or 0 for k, v in c.items()}
    total_convs, unique_customers, today_convs = c['total'], c['users'], c['today']
    total_msgs    = c['msgs']

    # Wanaosubiri binadamu wanatangulia — hao ndio wanaoweza kuondoka.
    # Orodha na wanaosubiri vinatoka kwenye swali MOJA: wanaosubiri wote
    # kwanza, kisha wa karibuni. Safu LIST_LIMIT za karibuni zaidi kati ya
    # wote lazima ziwe ndani ya seti hii, kwa hiyo zinapangwa upya hapa.
    from django.db.models import F
    both = inbox.decorate(inbox.with_last_message(convs).order_by(
        F('is_human_handoff').desc(), '-last_message_at')[:inbox.LIST_LIMIT + c['waiting']])
    waiting = sorted((r for r in both if r.is_human_handoff),
                     key=lambda r: r.handoff_at or r.last_message_at)
    rows = sorted(both, key=lambda r: r.last_message_at, reverse=True)[:inbox.LIST_LIMIT]
    all_tags = sorted({t for r in rows for t in (r.tags or [])})

    return render(request, 'chatbot/portal/conversations.html', {
        'client': client, 'bot': bot, 'conversations': rows,
        'total_convs': total_convs, 'total_msgs': total_msgs,
        'unique_customers': unique_customers, 'today_convs': today_convs,
        'waiting': waiting, 'waiting_count': c['waiting'],
        'list_limit': inbox.LIST_LIMIT, 'is_truncated': total_convs > inbox.LIST_LIMIT,
        'all_tags': all_tags,
        'counts': {
            'web': sum(1 for r in rows if r.channel == 'web'),
            'whatsapp': sum(1 for r in rows if r.channel == 'whatsapp'),
            'banned': sum(1 for r in rows if r.is_banned),
        },
        'quick_replies': inbox.quick_replies(bot),
    })


@login_required(login_url='chatbot_login')
def chatbot_tickets(request):
    """Ticket za wateja walioacha namba/email (hatua 4 ya tawk.to)."""
    client, bot = _client_and_bot(request)
    if not bot:
        return redirect('chatbot_setup_wizard')
    from django.db.models import Count, Q
    from . import tickets, widget_settings as ws
    from .models import Ticket
    show = request.GET.get('show', 'open')
    if show not in ('open', 'closed', 'all'):
        show = 'open'
    qs = Ticket.objects.filter(bot=bot).select_related('conversation')
    counts = qs.aggregate(open=Count('id', filter=Q(status='open')),
                          closed=Count('id', filter=Q(status='closed')))
    if show != 'all':
        qs = qs.filter(status=show)
    rows = tickets.decorate(list(qs.order_by('-created_at')[:tickets.LIST_LIMIT]))
    return render(request, 'chatbot/portal/tickets.html', {
        'client': client, 'bot': bot, 'tickets': rows, 'show': show,
        'counts': counts, 'hours_on': ws.hours(bot)['on'],
    })


@login_required(login_url='chatbot_login')
def chatbot_ticket_action(request, number):
    """POST action=close|reopen. Majibu ni JSON."""
    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'POST only'}, status=405)
    bot = _own_bot(request)
    if not bot:
        return JsonResponse({'ok': False, 'error': 'No bot'}, status=404)
    from . import tickets
    from .models import Ticket
    t = get_object_or_404(Ticket, bot=bot, number=number)
    action = request.POST.get('action')
    if action == 'close':
        tickets.close(t)
    elif action == 'reopen':
        tickets.reopen(t)
    else:
        return JsonResponse({'ok': False, 'error': 'Unknown action'}, status=400)
    return JsonResponse({'ok': True, 'status': t.status})


@login_required(login_url='chatbot_login')
def chatbot_visitors(request):
    """
    Wageni walio kwenye tovuti ya mmiliki sasa hivi (hatua 5 ya tawk.to).
    Ukurasa unajisasisha kila sek 15 (`?partial=1` inarudisha orodha tu).
    """
    client, bot = _client_and_bot(request)
    if not bot:
        return redirect('chatbot_setup_wizard')
    from . import pulse, visitors
    ids = pulse.account_bots(client) or [str(bot.pk)]
    if str(bot.pk) not in ids:
        ids.append(str(bot.pk))
    ctx = {'client': client, 'bot': bot, 'visitors': visitors.online(ids),
           'counts': visitors.counts(ids), 'online_seconds': visitors.ONLINE_SECONDS,
           'many_bots': len(ids) > 1}
    if request.GET.get('partial') == '1':
        resp = render(request, 'chatbot/portal/_visitors_list.html', ctx)
        resp['Cache-Control'] = 'no-store'
        return resp
    from . import triggers, widget_settings as ws
    ctx['has_triggers'] = bool(triggers.active(bot))
    ctx['say_hi'] = visitors.SAY_HI[ws.lang(bot)]
    return render(request, 'chatbot/portal/visitors.html', ctx)


@login_required(login_url='chatbot_login')
def chatbot_visitor_invite(request, key):
    """POST text=… — mmiliki anamsalimia mgeni aliye mtandaoni. JSON."""
    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'POST only'}, status=405)
    client, bot = _client_and_bot(request)
    if not bot:
        return JsonResponse({'ok': False, 'error': 'No bot'}, status=404)
    other = request.POST.get('bot') or request.GET.get('bot') or ''
    if other and other != str(bot.pk):
        # Mgeni wa bot nyingine ya akaunti hii hii (ukurasa wa Visitors unaonyesha zote)
        bot = BotConfig.objects.filter(pk=other, client=client).first() if re.fullmatch(r'[0-9a-f-]{36}', other) else None
        if bot is None:
            return JsonResponse({'ok': False, 'error': 'No bot'}, status=404)
    from . import visitors
    conv, err = visitors.invite(bot, key, request.POST.get('text', ''))
    if err:
        return JsonResponse({'ok': False, 'error': err}, status=400)
    from django.urls import reverse
    return JsonResponse({'ok': True, 'chat_url': reverse('chatbot_conversation_detail', args=[conv.id])})


@login_required(login_url='chatbot_login')
def chatbot_contacts(request):
    """
    Daftari la wateja (hatua 6 ya tawk.to): kila mteja na namba, email, tag,
    ticket, oda na deals zake. `?export=csv` inapakua orodha kwa Excel.
    """
    client, bot = _client_and_bot(request)
    if not bot:
        return redirect('chatbot_setup_wizard')
    from . import crm
    q = request.GET.get('q', '').strip()
    tag = request.GET.get('tag', '').strip().lower()
    channel = request.GET.get('channel', '')
    if channel not in ('web', 'whatsapp', 'banned'):
        channel = ''
    if request.GET.get('export') == 'csv':
        rows = crm.contacts(bot, q=q, tag=tag, channel=channel, limit=crm.EXPORT_LIMIT)
        import csv
        from django.http import HttpResponse
        resp = HttpResponse(content_type='text/csv; charset=utf-8')
        resp['Content-Disposition'] = f'attachment; filename="contacts-{timezone.localdate():%Y-%m-%d}.csv"'
        resp.write('\ufeff')      # Excel isome herufi sawasawa
        w = csv.writer(resp)
        w.writerow(crm.CSV_HEADER)
        w.writerows(crm.csv_rows(rows))
        return resp

    # Safu, hesabu za vichujio na tag: swali MOJA (awali 5). Tag za kichujio
    # zinatoka kwenye safu zilizopo; orodha ikiwa imechujwa au ni tupu tu
    # ndipo database inaulizwa tena.
    rows = crm.contacts(bot, q=q, tag=tag, channel=channel, totals=True)
    if rows:
        r0 = rows[0]
        totals = {'total': r0._t_total or 0, 'web': r0._t_web or 0, 'banned': r0._t_banned or 0}
    else:
        from django.db.models import Count, Q
        totals = bot.conversations.aggregate(
            total=Count('id'), web=Count('id', filter=Q(customer_phone__startswith='w')),
            banned=Count('id', filter=Q(is_banned=True)))
    totals['whatsapp'] = totals['total'] - totals['web']
    if q or tag or channel or len(rows) >= crm.LIST_LIMIT:
        tag_choices = crm.tag_options(bot)
    else:
        tag_choices = sorted({t for r in rows for t in (r.tags or [])})
    return render(request, 'chatbot/portal/contacts.html', {
        'client': client, 'bot': bot, 'contacts': rows, 'q': q, 'tag': tag,
        'channel': channel, 'tags': tag_choices, 'totals': totals,
        'list_limit': crm.LIST_LIMIT, 'is_truncated': len(rows) >= crm.LIST_LIMIT,
        'filtered': bool(q or tag or channel),
    })


@login_required(login_url='chatbot_login')
def chatbot_deals(request):
    """
    Deals (hatua 6): ubao wa safu nne. POST inaunda au kuhariri deal
    (`deal_id` ikiwepo); kosa linarudi kama ujumbe juu ya ukurasa.
    `?conv=<uuid>` inafungua fomu ya deal mpya ikiwa na mteja huyo.
    """
    client, bot = _client_and_bot(request)
    if not bot:
        return redirect('chatbot_setup_wizard')
    from . import crm
    from .models import Deal
    if request.method == 'POST':
        deal = None
        raw_id = request.POST.get('deal_id', '')
        if raw_id:
            if not raw_id.isdigit():
                return redirect('chatbot_deals')
            deal = get_object_or_404(Deal, id=int(raw_id), bot=bot)
        saved, err = crm.save_deal(bot, request.POST, deal)
        if err:
            messages.error(request, err)
        else:
            messages.success(request, f"Deal saved: {saved.title}.")
        return redirect('chatbot_deals')

    pre = None
    conv_id = request.GET.get('conv', '')
    if conv_id:
        try:
            pre = bot.conversations.filter(id=conv_id).first()
        except Exception:
            pre = None
    if pre:
        pre.display = pre.customer_name or pre.wa_contact_name or (
            'Website visitor' if pre.customer_phone.startswith('w') else pre.customer_phone)
    cols = crm.board(bot)
    return render(request, 'chatbot/portal/deals.html', {
        'client': client, 'bot': bot, 'columns': cols, 'stages': Deal.STAGES,
        'prefill': pre,
        'open_value': sum(c['total'] for c in cols if c['key'] in crm.OPEN_STAGES),
    })


@login_required(login_url='chatbot_login')
def chatbot_deal_action(request, deal_id):
    """POST action=move (stage=…) | delete. JSON."""
    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'POST only'}, status=405)
    bot = _own_bot(request)
    if not bot:
        return JsonResponse({'ok': False, 'error': 'No bot'}, status=404)
    from . import crm
    from .models import Deal
    deal = get_object_or_404(Deal, id=deal_id, bot=bot)
    action = request.POST.get('action')
    if action == 'move':
        if not crm.move(deal, request.POST.get('stage', '')):
            return JsonResponse({'ok': False, 'error': 'Unknown stage'}, status=400)
        return JsonResponse({'ok': True, 'stage': deal.stage})
    if action == 'delete':
        deal.delete()
        return JsonResponse({'ok': True})
    return JsonResponse({'ok': False, 'error': 'Unknown action'}, status=400)


@login_required(login_url='chatbot_login')
def chatbot_reports(request):
    """Ripoti za siku 7 au 30 (hatua 6): mazungumzo, timu, ticket, mauzo na deals."""
    client, bot = _client_and_bot(request)
    if not bot:
        return redirect('chatbot_setup_wizard')
    from . import crm
    try:
        days = int(request.GET.get('days', 7))
    except ValueError:
        days = 7
    rep = crm.report(bot, days)
    return render(request, 'chatbot/portal/reports.html', {
        'client': client, 'bot': bot, 'r': rep, 'periods': crm.PERIODS,
        'daily_json': json.dumps(rep['daily']), 'hours_json': json.dumps(rep['hours']),
    })


@login_required(login_url='chatbot_login')
def chatbot_conversation_detail(request, conv_id):
    client, bot = _client_and_bot(request)
    if not bot:
        return redirect('chatbot_setup_wizard')
    # Ticket iliyo wazi inakuja pamoja na mazungumzo (badala ya swali la
    # ziada kutoka kwenye template)
    from django.db.models import OuterRef, Subquery
    from .models import Ticket
    open_ticket = (Ticket.objects.filter(conversation=OuterRef('pk'), status='open')
                   .order_by('-created_at').values('number')[:1])
    base = Conversation.objects.annotate(open_ticket=Subquery(open_ticket))
    conv = base.filter(id=conv_id, bot=bot).first()
    if conv is None:
        # Mazungumzo ya bot nyingine ya akaunti hii (k.m. tangazo la ujumbe mpya):
        # dashibodi inahamia bot hiyo badala ya kusema "haipo".
        conv = get_object_or_404(base.select_related('bot'), id=conv_id, bot__client=client)
        from . import account
        account.select(request, conv.bot)
        client, bot = _client_and_bot(request)

    # ── Namba ya kufungua WhatsApp ─────────────────────────────────
    # WhatsApp sasa inatumia LID (tarakimu 15) badala ya namba kwa
    # wateja wengi. LID SI namba ya simu — `wa.me/158351803576497`
    # inatoa "not a valid phone number". Baileys 6.7.18 haiwezi
    # kuibadilisha kurudi namba halisi.
    #
    # Kwa hiyo: kama customer_phone ni namba halisi, tunaitumia. Kama
    # ni LID, tunatafuta namba mteja aliyoitoa mwenyewe (collect_phone).
    # Ikikosekana, hakuna link — tunaonyesha maelezo badala ya kitufe
    # kibovu.
    _digits   = re.sub(r'\D', '', conv.customer_phone or '')
    _provided = re.sub(r'\D', '', (conv.metadata or {}).get('provided_phone', '') or '')
    is_lid    = len(_digits) >= 15

    wa_phone = ''
    if not is_lid and 7 <= len(_digits) <= 14:
        wa_phone = _digits
    elif 7 <= len(_provided) <= 14:
        wa_phone = _provided

    from . import inbox, livechat
    is_web = livechat.is_web(conv)
    if is_web:
        is_lid = False

    contact_display = (conv.customer_name
                       or (_provided if 7 <= len(_provided) <= 14 else '')
                       or ('Website visitor' if is_web else '')
                       or ('WhatsApp customer' if is_lid else conv.customer_phone))

    msgs = list(conv.messages.order_by('created_at'))
    return render(request, 'chatbot/portal/conversation_detail.html', {
        'client': client, 'bot': bot, 'conv': conv,
        # Si 'messages': jina hilo ni la taarifa za Django (base.html inazionyesha
        # juu ya ukurasa), kwa hiyo kila ujumbe wa chat ulionekana kama kibao cha njano.
        'chat_messages': msgs,
        'wa_phone': wa_phone,
        'is_lid': is_lid,
        'is_web': is_web,
        'web_ref': livechat.short_ref(conv) if is_web else '',
        'contact_display': contact_display,
        'cursor': (msgs[-1].created_at if msgs else timezone.now()).isoformat(),
        'human_marker': livechat.HUMAN,
        'tags_text': ', '.join(conv.tags or []),
        'quick_replies': inbox.quick_replies(bot),
    })


def _msg_json(m):
    from . import livechat
    return {'id': str(m.id), 'role': m.role, 'text': m.content,
            'human': m.ai_model == livechat.HUMAN,
            'time': timezone.localtime(m.created_at).strftime('%H:%M')}


@login_required(login_url='chatbot_login')
def chatbot_conversation_reply(request, conv_id):
    """
    Mmiliki anamjibu mteja kutoka dashboard. Tovuti: jibu linafika kwenye
    kidirisha cha mgeni; WhatsApp: linatumwa kupitia WhatsApp ya biashara.
    """
    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'POST only'}, status=405)
    bot = _own_bot(request)
    if not bot:
        return JsonResponse({'ok': False, 'error': 'No bot'}, status=404)
    conv = get_object_or_404(Conversation, id=conv_id, bot=bot)

    from .ratelimit import _hit
    ok, _ = _hit(f'chat:reply:{request.user.pk}', 30, 60)
    if not ok:
        return JsonResponse({'ok': False, 'error': 'Too many messages. Wait a moment.'}, status=429)

    from . import livechat
    msg, err = livechat.human_reply(conv, request.POST.get('text', ''), via='dashboard')
    if err:
        # Ujumbe wa kosa kwa mmiliki (dashboard ni ya Kiingereza)
        en = {'Ujumbe ni mtupu.': 'Write a message first.'}.get(
            err, "WhatsApp couldn't send this message. Check that your bot is connected, then try again.")
        return JsonResponse({'ok': False, 'error': en}, status=400)
    return JsonResponse({'ok': True, 'message': _msg_json(msg), 'handoff': True})


@login_required(login_url='chatbot_login')
def chatbot_conversation_messages(request, conv_id):
    """Jumbe mpya za mazungumzo tangu `after` — ukurasa wa chat unajisasisha wenyewe."""
    bot = _own_bot(request)
    if not bot:
        return JsonResponse({'messages': []}, status=404)
    conv = get_object_or_404(Conversation, id=conv_id, bot=bot)
    from . import livechat
    after = livechat.parse_cursor(request.GET.get('after', ''))
    qs = conv.messages.exclude(role='system')
    if after:
        qs = qs.filter(created_at__gt=after)
    msgs = list(qs.order_by('created_at')[:50])
    cursor = msgs[-1].created_at.isoformat() if msgs else request.GET.get('after', '')
    resp = JsonResponse({'messages': [_msg_json(m) for m in msgs], 'cursor': cursor,
                         'handoff': conv.is_human_handoff})
    resp['Cache-Control'] = 'no-store'
    return resp


@login_required(login_url='chatbot_login')
def chatbot_conversation_contact(request, conv_id):
    """
    Taarifa za mmiliki kuhusu mteja: tag, maelezo, ban.
    `action` = tags | notes | ban | unban. Majibu ni JSON (dashboard ni ya Kiingereza).
    """
    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'POST only'}, status=405)
    bot = _own_bot(request)
    if not bot:
        return JsonResponse({'ok': False, 'error': 'No bot'}, status=404)
    conv = get_object_or_404(Conversation, id=conv_id, bot=bot)

    from . import inbox
    action = request.POST.get('action', '')
    if action == 'tags' and not plans.has(bot, 'tags'):
        from .gates import locked
        return locked(request, bot, 'tags')
    if action == 'tags':
        inbox.set_tags(conv, request.POST.get('tags', ''))
    elif action == 'notes':
        inbox.set_notes(conv, request.POST.get('notes', ''))
    elif action == 'ban':
        inbox.ban(conv)
    elif action == 'unban':
        inbox.unban(conv)
    else:
        return JsonResponse({'ok': False, 'error': 'Unknown action'}, status=400)
    return JsonResponse({'ok': True, 'tags': conv.tags, 'notes': conv.notes,
                         'banned': conv.is_banned, 'handoff': conv.is_human_handoff})


@login_required(login_url='chatbot_login')
def chatbot_quick_replies(request):
    """Majibu ya haraka: GET orodha, POST action=save|delete."""
    bot = _own_bot(request)
    if not bot:
        return JsonResponse({'ok': False, 'error': 'No bot'}, status=404)
    from . import inbox
    if request.method == 'GET':
        return JsonResponse({'ok': True, 'items': inbox.quick_replies(bot)})
    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'POST only'}, status=405)

    action = request.POST.get('action', '')
    if action == 'save':
        items, err = inbox.save_quick_reply(bot, request.POST.get('key', ''),
                                            request.POST.get('text', ''))
        if err:
            return JsonResponse({'ok': False, 'error': err}, status=400)
    elif action == 'delete':
        items = inbox.delete_quick_reply(bot, request.POST.get('key', ''))
    else:
        return JsonResponse({'ok': False, 'error': 'Unknown action'}, status=400)
    return JsonResponse({'ok': True, 'items': items})


@login_required(login_url='chatbot_login')
def chatbot_billing(request):
    client, bot = _client_and_bot(request)

    if not bot:
        messages.warning(request, "Please complete your bot setup first.")
        return redirect('chatbot_setup_wizard')

    # Allow billing even if bot is pending/draft — client needs to pay.
    # Bot zote za mteja zinalipiwa kwa kifurushi kimoja (bot ya kwanza).
    sub      = plans.account_sub(bot)
    plans.ensure_current(sub)
    plan_qs  = SubscriptionPlan.objects.filter(is_active=True).order_by('price_tzs')
    payments = sub.payments.order_by('-payment_date') if sub else []
    from . import billing as _billing
    from .i18n import t as _t
    currency = _billing.currency_of(client)
    usd = currency == 'USD'

    if request.method == 'POST':
        from .billing import clean_months, parse_amount, topup_price
        ref    = request.POST.get('transaction_ref', '').strip()[:100]
        months = clean_months(request.POST.get('months', 1))
        method = request.POST.get('payment_method', 'NMB Bank')[:60]
        kind   = 'topup' if request.POST.get('kind') == 'topup' else 'plan'
        plan_id = request.POST.get('plan_id')
        plan = plan_qs.filter(pk=plan_id).first() if str(plan_id or '').isdigit() else None
        plan = plan or (sub.plan if sub else None)
        try:
            pack = int(request.POST.get('pack') or 0)
        except ValueError:
            pack = 0
        # "15,000" ilileta Server Error — Watanzania wengi huandika kwa koma.
        # Kiasi lazima kiwe kile mteja alicholipa kweli: awali kiasi
        # kisichosomeka kilijazwa bei ya mpango, kwa hiyo malipo madogo
        # yalionekana kwa staff kama malipo kamili ya mpango mkubwa.
        amount = parse_amount(request.POST.get('amount'))

        if usd:
            # Wateja wa nje hulipa kwa kadi kupitia Pesapal tu; uthibitisho
            # wa M-Pesa/benki ni wa shilingi.
            messages.error(request, _t(request, "Please pay by card using the Pay button."))
        elif not ref:
            messages.error(request, "Tafadhali weka namba ya transaction.")
        elif not amount:
            messages.error(request, "Tafadhali weka kiasi ulicholipa (mfano 15,000).")
        elif not sub:
            messages.error(request, "Hakuna subscription. Wasiliana na usaidizi.")
        elif kind == 'topup' and topup_price(pack) is None:
            messages.error(request, "Chagua idadi ya jumbe unazotaka kuongeza.")
        elif kind == 'plan' and (plan is None or not plan.price_tzs):
            # Kifurushi cha Bure hakilipiwi
            messages.error(request, "Chagua kifurushi cha kulipia.")
        elif SubscriptionPayment.objects.filter(subscription=sub, transaction_ref__iexact=ref).exists():
            # Awali namba ile ile ilikubaliwa mara mbili -> malipo mawili ya
            # kuthibitisha -> miezi miwili kwa malipo moja.
            messages.info(request, f"Malipo yenye namba {ref} tayari yametumwa. Tunayashughulikia.")
        elif kind == 'topup':
            SubscriptionPayment.objects.create(
                subscription=sub, kind='topup', messages=pack, amount=amount, months_covered=1,
                payment_method=method, transaction_ref=ref, currency='TZS',
            )
            messages.success(request, f"✅ Ombi la jumbe {pack:,} limetumwa! Zitaongezwa tukithibitisha malipo.")
        else:
            SubscriptionPayment.objects.create(
                subscription=sub, plan=plan, amount=amount, months_covered=months,
                payment_method=method, transaction_ref=ref, currency='TZS',
            )
            messages.success(request, "✅ Malipo yametumwa! Tutahakikisha ndani ya masaa 24.")
        # Redirect baada ya POST: ku-refresh ukurasa kulituma fomu tena
        return redirect('chatbot_billing')

    from . import referrals
    plan_list = list(plan_qs)
    for p in plan_list:
        # Bei ya kuonyesha kwa sarafu ya mteja (TZS au USD)
        price = _billing.monthly_price(p, currency)
        p.shown_price = price
        p.shown_label = f"{price:,}"

    # Mteja aligusa kitu cha kulipia (?need=hide_branding, colors, team, ...):
    # kifurushi kinachokifungua kinachaguliwa na fomu ya malipo inafunguka
    # papo hapo (William, Des 22: "kwa vitu vyote vinavyoitaji kulipia").
    need = request.GET.get('need', '')
    need_label, preselect = '', None
    if need in plans.FEATURE_TIER:
        need_label = _t(request, plans.FEATURE_LABELS.get(need, need))
        tier = plans.FEATURE_TIER[need]
        cur = sub.plan if sub else None
        if cur is not None and cur.price_tzs and plans.tier_of(cur) >= tier:
            preselect = cur          # kifurushi kinatosha, ila hakijalipiwa (majaribio)
        else:
            preselect = next((p for p in plan_list if p.shown_price and plans.tier_of(p) >= tier), None)
        preselect = next((p for p in plan_list if preselect and p.pk == preselect.pk), None)
    return render(request, 'chatbot/portal/billing.html', {
        'need': need if need_label else '', 'need_label': need_label, 'preselect': preselect,
        'client': client, 'bot': bot, 'sub': sub,
        'plans': plan_list, 'payments': payments,
        'currency': currency, 'usd': usd,
        'topup_packs': plans.topup_packs(currency),
        'current_tier': plans.tier_of(sub.plan) if sub else 0,
        'referral': referrals.summary(client, request, bot),
        'mpesa_number': _contact()['mpesa'],
    })


# ════════════════════════════════════════════════════════
# WHATSAPP WEBHOOK — GLOBAL (routes by phone_number_id)
# ════════════════════════════════════════════════════════

def _local_next(request, default):
    """`next` ya ndani ya tovuti tu (si open redirect)."""
    from django.utils.http import url_has_allowed_host_and_scheme
    nxt = request.POST.get('next') or ''
    if nxt.startswith('/') and url_has_allowed_host_and_scheme(
            nxt, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return nxt
    return default


def _meta_signature_ok(request):
    """
    Meta inasaini kila POST kwa `X-Hub-Signature-256` (HMAC-SHA256 ya body
    kwa App Secret). Bila ukaguzi huu, yeyote angeweza kutuma JSON bandia
    na kuifanya namba ya WhatsApp ya mteja iwatumie watu jumbe. Hakuna
    WHATSAPP_APP_SECRET -> tunakataa (fail closed).
    """
    import hashlib, hmac
    secret = getattr(settings, 'WHATSAPP_APP_SECRET', '')
    sig = request.headers.get('X-Hub-Signature-256', '')
    if not secret or not sig.startswith('sha256='):
        return False
    expected = hmac.new(secret.encode(), request.body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig[7:], expected)


def _verify_token_ok(given, expected):
    import secrets as _s
    return bool(expected) and _s.compare_digest(str(given or ''), str(expected))


@csrf_exempt
def whatsapp_webhook_global(request):
    """
    SINGLE global webhook for ALL bots.
    Meta sends all messages here — we route to the correct bot
    by matching phone_number_id in the payload.

    Setup in Meta: Webhook URL = https://jamiitek.com/chatbot/webhook/
    """

    # ── GET: Verification ──
    if request.method == 'GET':
        mode      = request.GET.get('hub.mode')
        token     = request.GET.get('hub.verify_token')
        challenge = request.GET.get('hub.challenge')

        master_verify = getattr(settings, 'WHATSAPP_WEBHOOK_VERIFY_TOKEN', '')
        if mode == 'subscribe' and _verify_token_ok(token, master_verify):
            logger.info("Global webhook verified")
            return HttpResponse(challenge, content_type='text/plain')
        return HttpResponse('Forbidden', status=403)

    # ── POST: Messages ──
    if request.method == 'POST':
        if not _meta_signature_ok(request):
            logger.warning('WhatsApp webhook: sahihi ya Meta si sahihi — imekataliwa')
            return HttpResponse('Forbidden', status=403)
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            return HttpResponse('Bad Request', status=400)

        try:
            entries = data.get('entry', [])
            for entry in entries:
                for change in entry.get('changes', []):
                    value = change.get('value', {})
                    phone_number_id = value.get('metadata', {}).get('phone_number_id', '')

                    if not phone_number_id:
                        continue

                    # Find which bot owns this phone number
                    try:
                        bot = BotConfig.objects.get(
                            whatsapp_phone_id=phone_number_id,
                            is_active=True,
                            status='active'
                        )
                    except BotConfig.DoesNotExist:
                        logger.warning(f"No active bot for phone_id: {phone_number_id}")
                        continue

                    # Process all messages in this change
                    for msg_raw in value.get('messages', []):
                        try:
                            msg_data = _parse_message(msg_raw, value)
                            if msg_data:
                                _process_message(bot, msg_data)
                        except Exception as e:
                            logger.exception(f"Error processing message for bot {bot.id}: {e}")

        except Exception as e:
            logger.exception(f"Webhook processing error: {e}")

        # Always return 200 to Meta (otherwise Meta will retry)
        return HttpResponse('OK', status=200)

    return HttpResponse('Method not allowed', status=405)


# Keep per-bot webhook for backwards compatibility
@csrf_exempt
def whatsapp_webhook(request, bot_id):
    """Legacy per-bot webhook — kept for existing bots."""
    try:
        bot = BotConfig.objects.get(id=bot_id, is_active=True, status='active')
    except BotConfig.DoesNotExist:
        return HttpResponse("Bot not found", status=404)

    if request.method == 'GET':
        mode      = request.GET.get('hub.mode')
        token     = request.GET.get('hub.verify_token')
        challenge = request.GET.get('hub.challenge')
        if mode == 'subscribe' and _verify_token_ok(token, bot.webhook_verify_token):
            return HttpResponse(challenge, content_type='text/plain')
        return HttpResponse('Forbidden', status=403)

    if request.method == 'POST':
        if not _meta_signature_ok(request):
            logger.warning('[%s] webhook ya zamani: sahihi ya Meta si sahihi', bot_id)
            return HttpResponse('Forbidden', status=403)
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            return HttpResponse('Bad Request', status=400)

        for entry in data.get('entry', []):
            for change in entry.get('changes', []):
                value = change.get('value', {})
                for msg_raw in value.get('messages', []):
                    msg_data = _parse_message(msg_raw, value)
                    if msg_data:
                        try:
                            _process_message(bot, msg_data)
                        except Exception as e:
                            logger.exception(f"Error: {e}")

        return HttpResponse('OK', status=200)

    return HttpResponse('Method not allowed', status=405)


def _parse_message(msg_raw: dict, value: dict) -> dict | None:
    """
    Parse raw WhatsApp webhook payload into a clean dict.

    Supported message types:
      text        — plain text
      image       — photo with optional caption
      document    — file attachment (PDF, DOCX, …)
      audio       — voice note or audio clip
      video       — video clip
      sticker     — WhatsApp sticker
      location    — GPS coordinates
      interactive — list_reply or button_reply (user tapped a button)
      unsupported — anything else (reaction, poll, etc.)
    """
    contacts     = value.get('contacts', [{}])
    contact_name = contacts[0].get('profile', {}).get('name', '') if contacts else ''
    msg_type     = msg_raw.get('type', 'text')

    base = {
        'from':         msg_raw.get('from', ''),
        'message_id':   msg_raw.get('id', ''),
        'timestamp':    msg_raw.get('timestamp', ''),
        'contact_name': contact_name,
        'msg_type':     msg_type,
        'text':         '',          # filled below per type
        'media_id':     None,        # set for image/audio/video/document
        'media_caption': '',
        'filename':     '',
        'mime_type':    '',
        'location':     None,        # set for location
    }

    if msg_type == 'text':
        base['text'] = msg_raw.get('text', {}).get('body', '')

    elif msg_type == 'image':
        img = msg_raw.get('image', {})
        base['media_id']      = img.get('id', '')
        base['mime_type']     = img.get('mime_type', 'image/jpeg')
        base['media_caption'] = img.get('caption', '')
        base['text']          = f"[Picha]{': ' + img['caption'] if img.get('caption') else ''}"

    elif msg_type == 'document':
        doc = msg_raw.get('document', {})
        base['media_id']      = doc.get('id', '')
        base['mime_type']     = doc.get('mime_type', 'application/octet-stream')
        base['filename']      = doc.get('filename', 'document')
        base['media_caption'] = doc.get('caption', '')
        base['text']          = f"[Faili: {base['filename']}]{': ' + doc['caption'] if doc.get('caption') else ''}"

    elif msg_type == 'audio':
        audio = msg_raw.get('audio', {})
        base['media_id']  = audio.get('id', '')
        base['mime_type'] = audio.get('mime_type', 'audio/ogg')
        base['text']      = "[Ujumbe wa sauti]"

    elif msg_type == 'video':
        vid = msg_raw.get('video', {})
        base['media_id']      = vid.get('id', '')
        base['mime_type']     = vid.get('mime_type', 'video/mp4')
        base['media_caption'] = vid.get('caption', '')
        base['text']          = f"[Video]{': ' + vid['caption'] if vid.get('caption') else ''}"

    elif msg_type == 'sticker':
        base['text'] = "[Sticker]"

    elif msg_type == 'location':
        loc = msg_raw.get('location', {})
        lat  = loc.get('latitude', '')
        lng  = loc.get('longitude', '')
        name = loc.get('name', '')
        addr = loc.get('address', '')
        label = name or addr or f"{lat},{lng}"
        base['location'] = {'latitude': lat, 'longitude': lng, 'name': name, 'address': addr}
        base['text']     = f"[Mahali: {label}]"

    elif msg_type == 'interactive':
        # User tapped a list item or quick-reply button
        inter = msg_raw.get('interactive', {})
        itype = inter.get('type', '')  # 'list_reply' or 'button_reply'
        if itype == 'list_reply':
            reply      = inter.get('list_reply', {})
            base['text'] = reply.get('title', reply.get('id', '[List reply]'))
            base['interactive_id']    = reply.get('id', '')
            base['interactive_title'] = reply.get('title', '')
        elif itype == 'button_reply':
            reply      = inter.get('button_reply', {})
            base['text'] = reply.get('title', reply.get('id', '[Button reply]'))
            base['interactive_id']    = reply.get('id', '')
            base['interactive_title'] = reply.get('title', '')
        else:
            base['text'] = '[Interactive message]'

    else:
        # reactions, polls, contacts, etc.
        base['text'] = f"[{msg_type.capitalize()} message]"

    return base


def _get_conv_state(conv) -> str:
    """
    Return the current conversation state from metadata.

    States:
      'greeting'      — just started, greeting sent, waiting for any reply
      'collect_name'  — waiting for customer to send their name
      'collect_phone' — waiting for customer to send their phone number
      'chat'          — normal AI-powered conversation
    """
    return conv.metadata.get('state', 'greeting')


def _set_conv_state(conv, state: str):
    """Persist conversation state."""
    conv.metadata['state'] = state
    conv.save(update_fields=['metadata'])


def _send_and_save(wa, conv, phone: str, text: str, role='assistant', jid=None):
    """
    Send a WhatsApp message and save it to Message table.

    `jid` ni ya mazungumzo haya. WhatsApp inatumia LID kwa wateja
    wengi, na LID haiwezi kujengwa upya kutoka tarakimu — inaishia
    `@lid`, si `@s.whatsapp.net`. Kwa hiyo tunapitisha jid halisi.
    """
    res = wa.send_text(phone, text, jid=jid or getattr(wa, 'jid', None))
    if not res.get('success'):
        logger.error('[%s] ujumbe haukufika kwa %s: %s',
                     conv.bot.session_name, phone, res.get('error'))
    Message.objects.create(conversation=conv, role=role, content=text)


def _process_message(bot: BotConfig, msg_data: dict, handler=None):
    """
    Core message processing pipeline with greeting flow state machine.

    `handler` ni ya hiari. Ikiachwa, tunatumia `BaileysHandler` (WhatsApp).
    Kituo kingine chochote — chat ya website, simulation — kinaweza
    kupitisha handler yake yenye interface ile ile (`send_text`,
    `mark_as_read`, `send_interactive_list`), na injini nzima inabaki
    ile ile. Hii ndiyo sababu chat ya website si mfumo mpya — ni
    mlango mwingine tu wa injini hii.

    Conversation states:
      greeting      → send greeting; if collect_name → move to collect_name
                      else if collect_phone → move to collect_phone
                      else → move to chat
      collect_name  → save name; if collect_phone → move to collect_phone
                      else → move to chat + send welcome
      collect_phone → save phone; move to chat + send welcome
      chat          → AI response
    """
    from_phone   = msg_data['from']
    text         = msg_data['text'].strip()
    contact      = msg_data.get('contact_name', '')   # WhatsApp profile name
    msg_id       = msg_data.get('message_id', '')
    msg_type     = msg_data.get('msg_type', 'text')
    media_id     = msg_data.get('media_id')
    media_caption = msg_data.get('media_caption', '')

    # For media messages: use caption as text if available,
    # otherwise use the auto-generated label e.g. "[Picha]"
    if msg_type != 'text' and not text:
        return   # empty message — nothing to process

    # If media has a caption, prefer caption as the conversational text
    if media_caption and msg_type in ('image', 'document', 'video'):
        text = media_caption

    # Skip duplicates
    if msg_id and Message.objects.filter(wa_message_id=msg_id).exists():
        return

    # Baileys: `jid` inahitajika kwa mark_as_read (Meta ilihitaji id tu)
    wa = handler or BaileysHandler(bot, jid=msg_data.get('jid'))

    # Get or create conversation
    conv, is_new = Conversation.objects.get_or_create(
        bot=bot,
        customer_phone=from_phone,
        defaults={
            'wa_contact_name': contact,
            'customer_name':   contact,
            'metadata':        {'state': 'greeting'},
        }
    )

    # Muda wa ujumbe uliopita — unahitajika kujua kama mteja amerudi
    # baada ya muda mrefu (handoff iliyosahaulika, angalia chini).
    prev_message_at = None if is_new else conv.last_message_at

    # Update timestamps and WA profile name
    conv.last_message_at = timezone.now()
    conv.message_count  += 1
    if contact and not conv.wa_contact_name:
        conv.wa_contact_name = contact
    conv.save(update_fields=['last_message_at', 'message_count', 'wa_contact_name'])

    if msg_id:
        wa.mark_as_read(msg_id)

    # JID ihifadhiwe. Kazi za ratiba (`check_handoffs`) zinatuma jumbe
    # nje ya mazungumzo haya, na LID haiwezi kujengwa upya kutoka
    # tarakimu — inaishia `@lid`, si `@s.whatsapp.net`.
    incoming_jid = msg_data.get('jid') or ''
    if incoming_jid and conv.metadata.get('jid') != incoming_jid:
        conv.metadata['jid'] = incoming_jid
        conv.save(update_fields=['metadata'])

    # Save incoming message
    Message.objects.create(
        conversation=conv, role='user', content=text, wa_message_id=msg_id
    )
    # Dashibodi ya mmiliki inaonyesha tangazo papo hapo (pulse, RAM)
    from . import pulse
    from .inbox import channel as _channel
    pulse.event(bot.id, 'msg', {'conv': str(conv.id), 'ch': _channel(conv),
                                'name': conv.customer_name or conv.wa_contact_name or '',
                                'text': (text or '')[:140]})

    # ── AMRI ZA MMILIKI ────────────────────────────────────────────
    # Mmiliki anazungumza na bot kupitia WhatsApp ya biashara yake.
    # Hii inakaguliwa KABLA ya kila kitu kingine, lakini ujumbe usio
    # amri unapita kama kawaida — mmiliki anaweza kuwa mteja wa bot
    # yake mwenyewe anapoijaribu.
    # `is_owner` inalinganisha namba NA LID. WhatsApp inatumia LID kwa
    # wateja wengi, kwa hiyo kulinganisha namba peke yake kulishindwa
    # kabisa — amri `orodha` na `endelea` hazikufanya kazi.
    if bot.owner_digits and not bot.owner_lid and msg_data.get('is_lid'):
        # Jaribio moja la kutafsiri, mara ya kwanza tunapoona LID
        try:
            from . import bridge as _br
            _br.resolve_owner_lid(bot)
        except Exception:
            logger.warning('[%s] kutafsiri LID ya mmiliki kumeshindwa', bot.session_name)

    # Web chat (tovuti) HAIWEZI kuwa mmiliki: kitambulisho cha mgeni
    # kinatoka kwa browser na kingeweza kutengenezwa kufanana na namba yake.
    if msg_data.get('channel') != 'web' and bot.is_owner(from_phone):
        if handoff.handle_owner_command(bot, wa, from_phone, text):
            return
        # Amri za timu ya AI ya JamiiTek (maamuzi, "Timu, ..." kwa sauti) —
        # bot ya JamiiTek yenyewe tu; bot za wateja zinapita kama kawaida.
        try:
            from apps.wafanyakazi import amri as _team
            if _team.handle(bot, wa, from_phone, text):
                return
        except Exception:
            logger.exception('[%s] amri za timu', bot.session_name)

    # ── MTEJA AMEZUIWA (inbox: Ban) ────────────────────────────────
    # Ujumbe umehifadhiwa juu ili mmiliki auone, lakini bot haijibu,
    # haitumii AI, na mmiliki haarifiwi.
    if conv.is_banned:
        return

    # ── HUDUMA IMESIMAMA (trial imeisha / haijalipiwa / jumbe zimeisha) ──
    # Awali bot ilimwandikia KILA mteja: "Samahani, huduma hii
    # imesimamishwa. Wasiliana na kampuni moja kwa moja." Kwa Baileys,
    # ujumbe huo unatoka kwenye NAMBA YA MMILIKI mwenyewe — wateja wake
    # wanaona biashara yake ikijitangaza kuwa imefungwa. Na ukaguzi
    # ulikuwa ndani ya hali ya 'chat' tu, kwa hiyo bot iliyosimama bado
    # ilisalimia wateja wapya kwanza.
    #
    # Sasa: kimya kwa mteja (mmiliki anaona ujumbe kwenye simu yake na
    # anajibu mwenyewe), na taarifa MOJA kwa siku kwa mmiliki.
    # ── MTEJA AMESIMAMISHA BOT (Pause kwenye dashboard) ────────────
    # Kimya kwa wateja wake, kama huduma ikisimama: ujumbe umeshahifadhiwa
    # hapo juu, mmiliki anauona kwenye simu yake na anajibu mwenyewe. Hakuna
    # taarifa kwa mmiliki — ndiye aliyesimamisha. Chat ya tovuti (`paused`)
    # inampa mgeni namba ya kupiga badala ya ukimya.
    if bot.paused_at:
        if hasattr(wa, 'paused'):
            wa.paused = True
        return

    # ── KIFURUSHI (apps/chatbot/plans.py) ──────────────────────────
    # Bot zote za mteja zinashiriki kifurushi kimoja (bot ya kwanza).
    # Kifurushi/majaribio yakiisha, akaunti inashuka kwenye Bure badala
    # ya kunyamaza. Jumbe zikiisha, AI haijibu — gharama ya Gemini na
    # server inalindwa; mgeni wa tovuti anapata ujumbe wa heshima.
    sub = plans.account_sub(bot)
    if sub:
        plans.ensure_current(sub)
        sub.roll_period_if_due()
        reason = sub.pause_reason
        if reason:
            _notify_owner_paused(bot, wa, reason)
            if hasattr(wa, 'paused'):
                wa.paused = True
            return
        # Bot ya pili/ya tatu kwenye kifurushi kisicho Pro
        if not plans.bot_allowed(bot):
            plans._notify_owner(bot, 'extra_bot')
            if hasattr(wa, 'paused'):
                wa.paused = True
            return
        # WhatsApp ni ya kifurushi cha 5,000/= na kuendelea. Kimya kwa mteja
        # (mmiliki anaona ujumbe kwenye simu yake), taarifa moja kwa siku.
        if msg_data.get('channel') != 'web' and not plans.has(bot, 'whatsapp'):
            plans._notify_owner(bot, 'whatsapp')
            return

    # ── TICKET: mgeni aliyeokolewa ameacha namba/email ─────────────
    # Baada ya "acha namba yako" (uokoaji), ujumbe wenye namba au email
    # unakuwa ticket na mgeni anathibitishiwa kwa namba yake, badala ya
    # AI kujaribu kujibu namba ya simu.
    if msg_data.get('channel') == 'web' and not conv.is_human_handoff:
        try:
            from . import tickets
            confirm = tickets.capture_from_web(conv, text)
        except Exception:
            logger.exception('[%s] ticket ya tovuti imeshindwa', bot.session_name)
            confirm = ''
        if confirm:
            handoff._send(wa, conv, from_phone, confirm)
            return

    # ── HANDOFF ILIYOSAHAULIKA ─────────────────────────────────────
    # Handoff haikuwa na mwisho. Mteja aliyekabidhiwa kwa mtu, kisha
    # mmiliki akasahau kusema `endelea`, alinyamaziwa MILELE — hata
    # akirudi wiki ijayo na swali jipya. Akirudi baada ya saa 24 za
    # ukimya, ni mazungumzo mapya: bot inarudi.
    if (conv.is_human_handoff and prev_message_at
            and timezone.now() - prev_message_at > timedelta(hours=24)):
        conv.resume_bot()

    # ── BOT IMESIMAMA ──────────────────────────────────────────────
    # Mteja ameambiwa "nakuunganisha na mtu halisi". Kuandika chochote
    # baada ya hapo kungefanya ahadi ile kuwa uongo.
    #
    # Ujumbe wake umeshahifadhiwa hapo juu, kwa hiyo mmiliki
    # ataiona kila kitu alichoandika akiwa anasubiri. Bot inanyamaza
    # tu — haisemi "bado unasubiri", haikumbushi, haifanyi kitu.
    if conv.is_human_handoff:
        # Mkumbushe mmiliki kama mteja anaendelea kuandika bila kujibiwa
        handoff.remind_owner_if_stale(bot, wa, conv, text)
        return

    # ── ANAHITAJI BINADAMU? ────────────────────────────────────────
    # Hii iko HAPA, kabla ya state machine, si ndani ya hali ya 'chat'.
    #
    # Ilikuwa chini kwenye 'chat' pekee, kwa hiyo mteja mpya
    # aliyeandika "nataka kuongea na mtu halisi" kama ujumbe wake wa
    # KWANZA alipata salamu tu — ombi lake likapotea kimyakimya. Na
    # huo ndio wakati unaowezekana zaidi kwa mtu kuomba binadamu.
    #
    # Pia inashika mtu anayeomba akiwa katikati ya kuulizwa jina.
    needs_human, why = handoff.detect(text)
    if needs_human:
        handoff.trigger(bot, wa, conv, from_phone, by='customer', reason=why)
        return

    # ── State: GREETING (brand new conversation) ───────────────────
    # Awali ujumbe wa kwanza ulijibiwa kwa salamu PEKEE, kisha `return`.
    # "Habari, bei ya website ni ngapi?" ilijibiwa "Karibu! Unapenda
    # kujua kuhusu nini?" — mteja ameshasema anachotaka, na
    # anaulizwa tena. Kwenye WhatsApp, ujumbe wa kwanza mara nyingi
    # NDIO swali lenyewe.
    #
    # Sasa: salamu tupu ("habari", "mambo") inapata salamu ya bot.
    # Ujumbe wenye swali unajibiwa moja kwa moja na AI (inayosalimia
    # ndani ya jibu lake), bila kukusanya jina kwanza.
    if is_new and not _is_bare_greeting(text):
        _set_conv_state(conv, 'chat')
        is_new = False

    if is_new:
        # Replace {name} placeholder if we already know the WA profile name.
        # Bila jina, "Karibu {name}!" ilikuwa inatoa "Karibu !" — .strip()
        # inaondoa pembeni tu, si nafasi iliyo katikati. Tunaisafisha.
        display_name = contact or ''
        greeting     = bot.greeting_msg.replace('{name}', display_name)
        if not display_name:
            greeting = re.sub(r'\s+([!?.,])', r'\1', greeting)
            greeting = re.sub(r'\s{2,}', ' ', greeting)
        greeting = greeting.strip()
        # Salamu peke yake (swali moja). Jina na namba vinaulizwa na AI baadaye,
        # wakati unaofaa (apps/chatbot/flow.py) — si mara moja kama "lango".
        _send_and_save(wa, conv, from_phone, greeting)
        _set_conv_state(conv, 'chat')
        return

    # ── State: COLLECT_NAME ────────────────────────────────────────
    state = _get_conv_state(conv)

    if state == 'collect_name':
        name = _extract_name(text)
        if name:
            conv.customer_name = name
            conv.save(update_fields=['customer_name'])

            if bot.collect_phone and not conv.metadata.get('phone_collected'):
                ack = f"Asante, {name}! 😊 Sasa nipe namba yako ya simu. 📱"
                _send_and_save(wa, conv, from_phone, ack)
                _set_conv_state(conv, 'collect_phone')
            else:
                welcome = f"Karibu sana, {name}! Ninaweza kukusaidiaje leo? 🙏"
                _send_and_save(wa, conv, from_phone, welcome)
                _set_conv_state(conv, 'chat')
            return

        # Si jina — ni swali au ombi. Tusimlazimishe: tuache kukusanya
        # jina na tujibu alichouliza, kwa AI kama kawaida.
        _set_conv_state(conv, 'chat')
        state = 'chat'

    # ── State: COLLECT_PHONE ───────────────────────────────────────
    if state == 'collect_phone':
        # Basic validation — accept digits, spaces, +, -, ()
        # (`re` sasa imeimportwa juu ya faili — import ya ndani hapa
        #  ilikuwa inafanya `re` kuwa local kwa function NZIMA)
        digits = re.sub(r'[^\d+\-\s()]', '', text).strip()
        n_digits = len(re.sub(r'\D', '', digits))
        n_letters = len(re.findall(r'[^\W\d_]', text))
        if n_digits < 7 and n_letters >= 4:
            # Ni ujumbe wa kawaida (swali), si namba. Awali mteja alikwama
            # hapa — kila swali lilijibiwa "simu hiyo si sahihi". Sasa
            # tunaacha kukusanya namba na tunajibu swali lake.
            _set_conv_state(conv, 'chat')
            state = 'chat'
        elif n_digits < 7:
            # Anajaribu kutoa namba lakini haijakamilika — muulize tena mara moja
            retry_msg = "Samahani, namba hiyo haijakamilika. Tafadhali iandike kamili (mfano: +255712345678). 📱"
            _send_and_save(wa, conv, from_phone, retry_msg)
            return

    # Bado tuko kwenye kukusanya namba (hatukuhamia 'chat' hapo juu)
    if state == 'collect_phone':
        # Save phone in metadata (avoid overwriting the customer's WA from_phone)
        meta = conv.metadata
        meta['provided_phone']  = digits
        meta['phone_collected'] = True
        conv.metadata = meta
        conv.save(update_fields=['metadata'])

        name    = conv.customer_name or 'rafiki'
        welcome = f"Asante, {name}! Tumepokea namba yako. Ninaweza kukusaidiaje leo? 🙏"
        _send_and_save(wa, conv, from_phone, welcome)
        _set_conv_state(conv, 'chat')
        return

    # ── State: CHAT (normal AI flow) ──────────────────────────────

    # ── DUKA: katalogi, oda na malipo (apps/chatbot/shop.py) ───────
    # Kabla ya picha/sauti: picha ya ujumbe wa malipo na `location` ya
    # kupelekea oda ni majibu ya hatua za duka. Hakuna AI, hakuna kikomo.
    if plans.has(bot, 'catalog') and shop.handle(bot, wa, conv, from_phone, text, msg_data):
        return

    # ── MIADI: saluni/kliniki/fundi (apps/chatbot/appointments.py) ──
    # Kifurushi cha 10,000/= na mmiliki ameiwasha. Hakuna AI, hakuna kikomo.
    if plans.has(bot, 'appointments') and appointments.handle(bot, wa, conv, from_phone, text, msg_data):
        return

    # Subscription imeshakaguliwa juu kabisa (lango la "HUDUMA IMESIMAMA").
    sub = plans.account_sub(bot)

    # ── Media-aware pre-processing ─────────────────────────────────
    # For non-text messages without a caption, acknowledge receipt and
    # optionally ask the user to describe what they need.
    # Awali picha/faili bila maelezo zilipata MAJIBU MAWILI: shukrani ya
    # kupokea, kisha AI ikajibu tena "[Mteja alituma picha]". Sasa ni moja.
    # Picha: bot inaiona (vision.py) na maelezo yanaingia kwenye ujumbe wa
    # mteja. Tunasasisha pia ujumbe uliohifadhiwa, ili jibu linalofuata
    # likumbuke picha ilikuwa ya nini (historia ilikuwa na "[Picha]" tu).
    seen = ''
    if msg_type == 'image' and msg_data.get('image_base64'):
        from . import vision
        seen = vision.describe(bot, msg_data['image_base64'], msg_data.get('image_mime'), media_caption)
        if seen:
            saved = conv.messages.filter(role='user').order_by('-id').first()
            if saved:
                saved.content = vision.ai_text(seen, media_caption)
                saved.save(update_fields=['content'])

    if seen:
        ai_text = vision.ai_text(seen, media_caption)
    elif msg_type == 'image' and not media_caption:
        ack = "Nimepokea picha yako 📷 Nieleze kidogo unachohitaji nikusaidie."
        _send_and_save(wa, conv, from_phone, ack)
        return
    elif msg_type == 'document' and not media_caption:
        fname = msg_data.get('filename', 'faili')
        ack   = f"Nimepokea *{fname}* 📄 Ungependa nikusaidie nini kuhusu faili hili?"
        _send_and_save(wa, conv, from_phone, ack)
        return
    elif msg_type == 'audio':
        # Tunafika hapa sauti ikishindwa kutafsiriwa tu — ndefu mno,
        # kubwa mno, au Whisper imeshindwa. Sauti ya kawaida
        # inabadilishwa kuwa maandishi kwenye `_baileys_to_msg_data`.
        ack = ("Nimepokea ujumbe wako wa sauti 🎙️ lakini sikuweza kuusikia vizuri. "
               "Tafadhali uandike kwa maandishi, au tuma sauti fupi zaidi.")
        _send_and_save(wa, conv, from_phone, ack)   # inahifadhi tayari
        return
    elif msg_type == 'location':
        loc   = msg_data.get('location', {})
        label = loc.get('name') or loc.get('address') or f"{loc.get('latitude')},{loc.get('longitude')}"
        ai_text = f"Mteja alituma mahali: {label} (lat={loc.get('latitude')}, lng={loc.get('longitude')})"
        text  = ai_text   # override text for AI
    elif msg_type == 'sticker':
        # Sticker mara nyingi inamaanisha "sawa", "asante" au kucheka —
        # mwisho wa mazungumzo. Kujibu "Asante kwa sticker!" kila mara
        # (stickers tatu = majibu matatu yale yale) ni alama ya mashine.
        return
    else:
        ai_text = text   # normal text or media with caption

    # Use ai_text if set by media handling above, else use original text
    final_text = locals().get('ai_text', text)

    # ── Services menu trigger ──────────────────────────────────────
    # Mteja akiomba orodha ya huduma, tunatuma orodha badala ya jibu
    # la AI.
    #
    # `bei`, `price`, `gharama` na `cost` ZILIONDOLEWA.
    #
    # Zilikuwa zinafanya KILA swali la bei kupata orodha ya huduma
    # badala ya jibu. "bei ya saruji?" — swali mahususi lenye jibu
    # mahususi — lilikuwa linarudisha menyu ya huduma zote. Mteja
    # anauliza kitu kimoja na anapewa kila kitu.
    #
    # AI tayari inajua bei zote (`build_system_prompt` inaziweka
    # pamoja na kila huduma), kwa hiyo inaweza kujibu moja kwa moja.
    #
    # Neno la bei peke yake — "bei?" bila kitu kingine — bado
    # linaleta orodha, kwa sababu hapo mteja hajataja huduma.
    #
    # Neno lilikuwa likitafutwa NDANI ya ujumbe. "huduma" ni neno la
    # kawaida mno kwa Kiswahili, kwa hiyo "Asante kwa huduma nzuri" na
    # "Mnatoa huduma ya delivery?" zote zilijibiwa kwa orodha nzima ya
    # huduma. Sasa ujumbe MZIMA lazima uwe ombi la orodha.
    text_lower = final_text.lower()

    bare_price = text_lower.strip(' ?.!').strip() in (
        'bei', 'bei?', 'bei zenu', 'bei gani', 'price', 'prices', 'gharama', 'cost',
    )

    if bare_price or _is_menu_request(text_lower):
        menu = build_services_menu(bot)
        if menu:
            sent = wa.send_interactive_list(
                to=from_phone,
                header=menu['header'],
                body=menu['body'],
                button_text=menu['button_text'],
                sections=menu['sections'],
            )
            if sent.get('success'):
                Message.objects.create(
                    conversation=conv, role='assistant',
                    content=f"[Orodha ya huduma ilitumwa — {len(menu['sections'][0]['rows'])} huduma]"
                )
                if sub:
                    plans.use_message(bot)
                return
            # If interactive fails (e.g. bot not WhatsApp-connected), fall through to AI

    # ── Kikomo cha matumizi ────────────────────────────────────────
    # Groq ya bure inatoa tokens 6,000/dakika kwa AKAUNTI NZIMA.
    # Mteja mmoja akituma jumbe kumi mfululizo, bot ZOTE zinanyamaza.
    #
    # Hii iko HAPA, si mwanzoni: salamu, majina, na orodha ya huduma
    # hazitumii AI, kwa hiyo hazipaswi kuhesabiwa.
    allowed, why = ratelimit.check(bot, from_phone)
    if not allowed:
        # Onyo linatumwa MARA MOJA kwa dirisha. Mteja anayebonyeza
        # mara ishirini asipate onyo mara ishirini.
        if not ratelimit.already_warned(bot, from_phone, why):
            _send_and_save(wa, conv, from_phone,
                           ratelimit.message_for(why, bot),
                           jid=msg_data.get('jid'))
        return

    # Ujumbe mrefu kupita kiasi (mtu amebandika makala nzima) ungetumia
    # tokens nyingi — na Groq ina kikomo cha AKAUNTI NZIMA kwa dakika,
    # kwa hiyo mteja mmoja angenyamazisha bot za wateja wote. Ujumbe
    # kamili umeshahifadhiwa; AI inapata sehemu ya kwanza tu.
    if len(final_text) > 1500:
        final_text = final_text[:1500] + ' …'

    # Kumbuka jina/namba aliyotoa mgeni sasa hivi (flow.py) kabla AI haijajibu
    from . import flow
    flow.learn(bot, conv, text)

    # AI response
    ai     = BotAIEngine(bot)
    result = ai.get_response(conv, final_text)
    reply  = result['content']
    if not reply:
        return       # hakuna cha kutuma — usimtumie mteja ujumbe mtupu

    Message.objects.create(
        conversation=conv, role='assistant', content=reply,
        tokens_used=result.get('tokens', 0),
        ai_model=result.get('model', ''),
        latency_ms=result.get('latency_ms', 0),
    )
    flow.after_reply(conv, reply)

    if sub and result.get('success'):
        plans.use_message(bot)

    # Jibu la bridge LAZIMA likaguliwe. Zamani `wa.send_text(...)`
    # iliitwa bila kuangalia matokeo: bridge ikisema `success: false`,
    # Django iliendelea kana kwamba imetuma, na dashboard ilionyesha
    # bot imejibu wakati mteja hakupokea kitu.
    sent = wa.send_text(from_phone, reply, jid=msg_data.get('jid'))
    if not sent.get('success'):
        logger.error('[%s] jibu halikufika kwa %s: %s',
                     bot.session_name, from_phone, sent.get('error'))

    if result.get('is_handoff'):
        # Hii ilikuwa inaweka bendera pekee — mmiliki hakuarifiwa, na bot
        # iliendelea kujibu. Sasa inapita njia ile ile ya handoff.trigger.
        handoff.trigger(bot, wa, conv, from_phone, by='ai',
                        reason='Bot iliomba muhudumu')

    elif handoff.promised_handoff(reply):
        # AI imeahidi kumuunganisha mteja kwa maneno yake, bila neno
        # lolote la TRIGGERS kulingana. Bila hii, bot inaahidi kisha
        # inaendelea kuongea — na mteja anasubiri mtu ambaye hajaitwa.
        #
        # Ujumbe wa ahadi tayari umetumwa, kwa hiyo hatutumi mwingine;
        # tunasimamisha bot na kumjulisha mmiliki.
        if conv.start_handoff(by='ai', reason='Bot iliahidi kuunganisha'):
            handoff.notify_owner(bot, wa, conv, 'Bot iliahidi kuunganisha na muhudumu')
            logger.info('[%s] handoff kutoka ahadi ya bot: %s',
                        bot.session_name, from_phone)

    # ── Bot imeshindwa? Hifadhi swali ili mmiliki alijibu ──────────
    knowledge.watch(bot, conv, final_text, reply, result)

    # ── Kumbukumbu ya mteja (kila baada ya jumbe kadhaa) ───────────
    knowledge.maybe_update_memory(bot, conv)

    # ── Mteja mwenye nia ya kununua? Andika lead, mjulishe mmiliki ─
    if not conv.is_human_handoff:
        from . import leads
        leads.maybe_capture(bot, wa, conv, final_text)

    _update_analytics(bot, result)


def _update_analytics(bot, ai_result):
    try:
        analytics, _ = BotAnalytics.objects.get_or_create(bot=bot, date=date.today())
        analytics.messages_in  += 1
        analytics.messages_out += 1
        analytics.tokens_used  += ai_result.get('tokens', 0)
        if not ai_result.get('success'):
            analytics.errors += 1
        if ai_result.get('is_handoff'):
            analytics.handoffs += 1
        analytics.save()
    except Exception as e:
        logger.error(f"Analytics update failed: {e}")

# ════════════════════════════════════════════════════════
# SIMULATE / TEST ENDPOINT (staff only)
# ════════════════════════════════════════════════════════

@login_required
def simulate_message(request, bot_id):
    """
    Simulate a WhatsApp message without actually going through Meta.
    Only accessible to staff (William) for testing and debugging.

    POST JSON: {"phone": "+255700000001", "message": "Habari", "contact_name": "Test User"}
    GET: renders the test UI
    """
    if not request.user.is_staff:
        return JsonResponse({'error': 'Forbidden'}, status=403)

    try:
        bot = BotConfig.objects.get(id=bot_id)
    except BotConfig.DoesNotExist:
        return JsonResponse({'error': 'Bot not found'}, status=404)

    if request.method == 'GET':
        # Render simple test UI
        conversations = bot.conversations.order_by('-last_message_at')[:10]
        return render(request, 'chatbot/admin/simulate.html', {
            'bot':           bot,
            'conversations': conversations,
        })

    # POST — simulate a message
    try:
        data         = json.loads(request.body)
        phone        = data.get('phone', '+255700000001').strip()
        text         = data.get('message', '').strip()
        contact_name = data.get('contact_name', 'Test User').strip()
        reset_conv   = data.get('reset', False)
    except (json.JSONDecodeError, AttributeError):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    if not text:
        return JsonResponse({'error': 'message is required'}, status=400)

    # Optionally reset conversation (start fresh)
    if reset_conv:
        bot.conversations.filter(customer_phone=phone).delete()

    # Build a fake msg_data and run through the pipeline
    # Tunanasa jumbe zinazotoka kwa kubadilisha BaileysHandler.send_text
    # kwa muda. Hakuna kinachotoka kwenda WhatsApp wakati wa simulation.
    sent_messages = []

    from .bridge import BaileysHandler as _BH

    original_send_text = _BH.send_text
    def fake_send_text(self, to, message, jid=None):
        sent_messages.append(message)
        return {'success': True, 'message_id': 'sim_' + str(len(sent_messages))}
    _BH.send_text = fake_send_text

    # Picha za bidhaa za duka nazo zinanaswa (zisiende kwa bridge)
    original_send_image = _BH.send_image
    _BH.send_image = lambda self, to, url, caption='', jid=None: fake_send_text(
        self, to, f"[Picha: {url}]\n{caption}")

    original_mark_read = _BH.mark_as_read
    _BH.mark_as_read = lambda self, msg_id: {'success': True}

    # `send_interactive_list` inaita `send_text` ndani yake, kwa hiyo
    # orodha ya huduma nayo inanaswa bila kubadilisha kitu kingine.

    try:
        msg_data = {
            'from':         phone,
            'text':         text,
            'message_id':   f'sim_{timezone.now().timestamp()}',
            'contact_name': contact_name,
        }
        _process_message(bot, msg_data)

        # Get conversation state after processing
        conv = bot.conversations.filter(customer_phone=phone).first()
        state    = conv.metadata.get('state', 'unknown') if conv else 'unknown'
        cust_name = conv.customer_name if conv else ''
        cust_phone = conv.metadata.get('provided_phone', '') if conv else ''

    except Exception as e:
        logger.exception(f"Simulate error: {e}")
        return JsonResponse({'error': str(e)}, status=500)
    finally:
        _BH.send_text     = original_send_text
        _BH.send_image    = original_send_image
        _BH.mark_as_read  = original_mark_read

    return JsonResponse({
        'success':       True,
        'bot_responses': sent_messages,
        'conv_state':    state,
        'customer_name': cust_name,
        'customer_phone_collected': cust_phone,
        'phone':         phone,
    })

# ════════════════════════════════════════════════════════
# LEGAL PAGES
# ════════════════════════════════════════════════════════

def privacy_policy(request):
    """Public privacy policy page — required by Meta App Review."""
    return render(request, 'chatbot/privacy_policy.html')

# ════════════════════════════════════════════════════════
# BAILEYS BRIDGE
# ════════════════════════════════════════════════════════
# Bridge inatuma ujumbe hapa; tunajibu 200 MARA MOJA kisha
# tunashughulikia nyuma.
#
# Sababu si kasi peke yake. `_process_message` inatuma jumbe MBILI
# mteja anapoanza (salamu, kisha "niambie jina lako"), na inaweza
# kuchukua sekunde 20 kusubiri AI. Kama bridge ingesubiri jibu
# kwenye HTTP response, mkulima wa tano angesubiri wanne wamalize
# — na tungeweza kurudisha ujumbe mmoja tu.

def _bridge_authorized(request):
    given = request.headers.get('X-Bridge-Key', '')
    expected = getattr(settings, 'BRIDGE_API_KEY', '')
    if not expected:
        logger.error('BRIDGE_API_KEY haijawekwa — webhook imezimwa')
        return False
    return secrets.compare_digest(str(given), str(expected))


def _baileys_to_msg_data(payload: dict) -> dict:
    """
    Bridge inatuma payload iliyokwisha chambuliwa. Hapa tunaibadilisha
    iwe na maumbo yale yale ambayo `_process_message` inategemea, ili
    state machine isibadilike hata kidogo.
    """
    msg_type = payload.get('msg_type', 'text')
    text = (payload.get('text') or '').strip()

    data = {
        'from':         payload.get('phone', ''),
        'text':         text,
        'message_id':   payload.get('message_id', ''),
        'contact_name': payload.get('contact_name', ''),
        'msg_type':     msg_type,
        'media_id':     None,
        'media_caption': text if msg_type in ('image', 'video', 'document') else '',
        'filename':     payload.get('filename', ''),
        'jid':          payload.get('jid', ''),
        'is_lid':       bool(payload.get('is_lid')),
    }

    if payload.get('location'):
        data['location'] = payload['location']

    # Picha: bridge inaipakua na kuituma kama base64. Haielezwi hapa —
    # duka linaweza kuihitaji kama uthibitisho wa malipo kwanza, na
    # kuieleza kunatumia kikomo cha Gemini (angalia `_process_message`).
    if msg_type == 'image' and payload.get('image_base64'):
        data['image_base64'] = payload['image_base64']
        data['image_mime'] = payload.get('image_mime', 'image/jpeg')

    # ── Sauti -> maandishi ────────────────────────────────────────
    # Bila hii, voice note ilikuwa inakuwa "[Sauti]" na AI ikijibu
    # kwamba haielewi. Wateja wa Tanzania wanatuma sauti nyingi
    # kuliko maandishi, kwa hiyo bot ilikuwa inashindwa kwa sehemu
    # kubwa ya mazungumzo.
    if msg_type == 'audio' and payload.get('audio_base64'):
        from . import transcribe as _tr
        spoken = _tr.transcribe(
            payload['audio_base64'],
            mime=payload.get('audio_mime', 'audio/ogg'),
            seconds=payload.get('audio_seconds', 0),
        )
        if spoken:
            data['text'] = spoken
            data['from_voice'] = True
            # MUHIMU: msg_type inakuwa 'text'.
            #
            # `_process_message` ina tawi la `msg_type == 'audio'`
            # linalokata mara moja na kutuma "siwezi kusikia sauti",
            # bila kuangalia kama maandishi yapo. Bila mstari huu,
            # kutafsiri kunafanyika kisha kunatupwa.
            data['msg_type'] = 'text'
            return data

    # Jumbe zisizo na maandishi zinahitaji lebo ili `_process_message`
    # isiziruke kama tupu (inakagua `if msg_type != 'text' and not text`)
    if not text and msg_type != 'text':
        data['text'] = {
            'image':    '[Picha]',
            'video':    '[Video]',
            'audio':    '[Ujumbe wa sauti — sikuweza kuusikia]',
            'document': '[Faili]',
            'sticker':  '[Sticker]',
            'location': '[Mahali]',
        }.get(msg_type, f'[{msg_type}]')

    return data


@csrf_exempt
def baileys_webhook(request):
    """Bridge -> Django. Inajibu mara moja, inashughulikia nyuma."""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'POST pekee'}, status=405)

    if not _bridge_authorized(request):
        return JsonResponse({'success': False, 'error': 'Unauthorized'}, status=401)

    try:
        payload = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'JSON si sahihi'}, status=400)

    session = payload.get('session', '')
    if not session:
        return JsonResponse({'success': False, 'error': 'session inahitajika'}, status=400)

    bot = BotConfig.objects.filter(session_name=session).first()
    if not bot:
        logger.warning('Hakuna bot yenye session: %s', session)
        return JsonResponse({'success': False, 'error': 'Session haijulikani'}, status=404)

    # Hali ya bot inagusa mteja — ikiwa imezimwa, bridge haihitaji kujua
    if not bot.is_active or bot.status != 'active':
        return JsonResponse({'success': True, 'skipped': 'bot haijawashwa'})

    msg_data = _baileys_to_msg_data(payload)

    def _work():
        try:
            _process_message(bot, msg_data)
        except Exception:
            logger.exception('Baileys: kushughulikia ujumbe kumeshindwa (session %s)', session)
        finally:
            # Thread hii ina muunganisho wake wa database — lazima ufungwe
            try:
                from django.db import connection as _conn
                _conn.close()
            except Exception:
                pass

    threading.Thread(target=_work, name=f'baileys-{session}', daemon=True).start()

    return JsonResponse({'success': True})


@csrf_exempt
def bridge_session_list(request):
    """
    Bridge inauliza hii ikianza: 'ni sessions zipi ninazopaswa
    kuziinua?' Session zenyewe ziko Supabase, kwa hiyo hakuna
    kuscan QR upya — zinarudi zilipoishia.
    """
    if not _bridge_authorized(request):
        return JsonResponse({'success': False, 'error': 'Unauthorized'}, status=401)

    names = list(
        BotConfig.objects
        .filter(is_active=True, status='active', autostart=True)
        .exclude(session_name='')
        .values_list('session_name', flat=True)
    )
    return JsonResponse({'success': True, 'sessions': names})


# ════════════════════════════════════════════════════════
# PORTAL: MTEJA ANAJIUNGANISHA MWENYEWE
# ════════════════════════════════════════════════════════
# Bot inapatikana kupitia `client.bots` PEKEE — kamwe kwa id
# inayotoka kwenye URL. Mteja hawezi kufikia session ya mwenzake
# hata akijaribu.

def _own_bot(request):
    """Bot ya mtumiaji aliyeingia, au None."""
    return _client_and_bot(request)[1]


def _client_and_bot(request):
    """
    (client, bot) wa mtumiaji — inasomwa mara moja kwa ombi na kushirikiwa na
    menyu ya pembeni (context_processors.portal), ili ukurasa usiiulize database tena.
    """
    # Wahudumu na bot zaidi ya moja: angalia `account.py`
    from . import account
    return account.resolve(request)


@login_required(login_url='/chatbot/login/')
def chatbot_connect(request):
    """Ukurasa wa kuunganisha WhatsApp — QR au hali ya muunganisho."""
    bot = _own_bot(request)
    if not bot:
        return redirect('chatbot_setup_wizard')

    sub = getattr(bot, 'subscription', None)

    # Lango: QR inafunguka baada ya trial (au subscription) kuanza.
    if not sub or not sub.is_active:
        return render(request, 'chatbot/portal/connect.html', {
            'bot': bot, 'sub': sub, 'locked': True,
        })

    from apps.chatbot import bridge
    return render(request, 'chatbot/portal/connect.html', {
        'bot': bot,
        'sub': sub,
        'locked': False,
        'bridge_ok': bridge.is_configured(),
        'trial_days': sub.days_remaining if sub.status == 'trial' else None,
    })


@login_required(login_url='/chatbot/login/')
def chatbot_seed_demo(request):
    """
    Jaza bot na demo data (Zawadi Electronics) kwa mbonyezo mmoja.

    Ipo kwa sababu Render free tier hairuhusu kuendesha `seed_demo` kwa
    mkono. Mtumiaji anajaza bot YAKE mwenyewe; staff anaweza kulenga bot
    nyingine kwa `?email=` au `?bot=`.

    ONYO: inafuta huduma, FAQ na mazungumzo ya bot husika, inaweka demo.
    Kwa hiyo GET inaonyesha ukurasa wa uthibitisho; POST ndio inatekeleza.
    """
    from .demo_seed import seed_demo_bot

    # Lenga bot: staff anaweza kuchagua; wengine ni bot yao wenyewe.
    bot = None
    if request.user.is_staff and (request.GET.get('email') or request.GET.get('bot')):
        if request.GET.get('bot'):
            bot = BotConfig.objects.filter(id=request.GET['bot']).first()
        else:
            c = ChatbotClient.objects.filter(email=request.GET['email']).first()
            bot = c.bots.first() if c else None
    else:
        bot = _own_bot(request)

    if not bot:
        return HttpResponse('Bot haipatikani. Fungua bot kwanza.', status=404)

    if request.method == 'POST':
        try:
            summary = seed_demo_bot(bot)
        except Exception:
            logger.exception('seed_demo imeshindwa')
            messages.error(request, 'Demo seed imeshindwa. Jaribu tena.')
            return redirect('chatbot_dashboard')
        messages.success(
            request,
            f"Demo imejazwa kwa {summary['business']}: "
            f"huduma {summary['services']}, FAQ {summary['faqs']}, "
            f"mazungumzo {summary['conversations']}, jumbe {summary['messages']}."
        )
        return redirect('chatbot_dashboard')

    # GET — ukurasa wa uthibitisho (dark, on-brand, hauhitaji template)
    from django.middleware.csrf import get_token
    from django.utils.html import escape as _esc   # majina yanaandikwa na mteja
    token = get_token(request)
    html = f"""<!doctype html><html lang="sw"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Seed demo — JamiiBot</title>
<style>body{{margin:0;background:#04101F;color:#e9edf3;font-family:system-ui,Segoe UI,Roboto,sans-serif;
display:flex;min-height:100dvh;align-items:center;justify-content:center;padding:22px}}
.c{{max-width:440px;width:100%;background:rgba(255,255,255,.03);border:1px solid rgba(255,255,255,.1);
border-radius:16px;padding:26px}}h1{{font-size:20px;margin:0 0 10px}}p{{color:#9fb0bd;line-height:1.6;font-size:14px}}
b{{color:#F5A623}}.warn{{background:rgba(232,163,61,.12);border:1px solid rgba(232,163,61,.3);color:#f0c98a;
border-radius:10px;padding:12px 14px;font-size:13px;margin:14px 0;line-height:1.6}}
.btn{{display:inline-flex;gap:8px;align-items:center;justify-content:center;width:100%;padding:13px;border:none;
border-radius:11px;background:linear-gradient(135deg,#F5A623,#e0762a);color:#04120E;font-weight:800;font-size:15px;
cursor:pointer;margin-top:8px}}a.back{{display:block;text-align:center;color:#9fb0bd;text-decoration:none;margin-top:14px;font-size:13px}}</style>
</head><body><div class="c">
<h1>Jaza demo data</h1>
<p>Bot: <b>{_esc(bot.bot_name)}</b> — {_esc(bot.business_name or 'bila jina')}</p>
<div class="warn">⚠️ Hii itafuta <b>huduma, FAQ na mazungumzo</b> yaliyopo kwenye bot hii, na kuweka demo ya <b>JamiiBot</b> — bot inayojiuza yenyewe (faida, bei, setup, huduma za JamiiTek, na tips). Itumie kwenye akaunti ya demo tu.</div>
<form method="post">
  <input type="hidden" name="csrfmiddlewaretoken" value="{token}">
  <button class="btn" type="submit">Jaza demo sasa</button>
</form>
<a class="back" href="/chatbot/dashboard/">← Rudi kwenye dashboard</a>
</div></body></html>"""
    return HttpResponse(html)


@login_required(login_url='/chatbot/login/')
def chatbot_website(request):
    """
    Ukurasa unaomwonyesha mteja jinsi ya kuweka bot kwenye tovuti yake
    mwenyewe — link kamili (yenye BOT_ID yake), kitufe cha kunakili, na
    maelekezo hatua kwa hatua. Mteja anafanya haya bila msaada.
    """
    bot = _own_bot(request)
    if not bot:
        return redirect('chatbot_setup_wizard')

    sub = getattr(bot, 'subscription', None)
    origin = request.build_absolute_uri('/').rstrip('/')
    widget_src = f"{origin}/chatbot/widget/{bot.id}.js"
    snippet = f'<script src="{widget_src}" defer></script>'

    from . import triggers, widget_settings as ws
    return render(request, 'chatbot/portal/website.html', {
        'bot':        bot,
        'sub':        sub,
        'active':     bool(sub and sub.is_active) and bot.is_active and bot.status == 'active',
        'origin':     origin,
        'widget_src': widget_src,
        'snippet':    snippet,
        'bot_page':   f"{origin}/bot/",
        'direct_url': f"{origin}/chatbot/c/{bot.id}/",
        'wset':       ws.as_dict(bot),
        'swatches':   ws.COLORS,
        'rescue_choices': ws.RESCUE_CHOICES,
        'styles': [('classic', 'Classic', 'Dark, like WhatsApp. Familiar to most customers.'),
                   ('clean', 'Clean', 'Light and simple, with a small photo of who is talking.'),
                   ('royal', 'Royal', 'Navy and gold, for a premium look.')],
        'day_names':  list(enumerate(ws.DAY_SHORT['en'])),
        'triggers':   triggers.all_for(bot),
        'trigger_delays': list(triggers.DELAYS),
        'trigger_max': triggers.MAX_TRIGGERS,
        'trigger_suggested': triggers.SUGGESTED[ws.lang(bot)],
    })


@login_required(login_url='/chatbot/login/')
def chatbot_widget_settings(request):
    """POST: mipangilio ya kidirisha cha tovuti (rangi, lugha, saa za kazi...)."""
    bot = _own_bot(request)
    if not bot:
        return JsonResponse({'ok': False, 'error': 'No bot'}, status=404)
    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'POST only'}, status=405)
    from . import widget_settings as ws
    data, err = ws.save(bot, request.POST)
    if err:
        return JsonResponse({'ok': False, 'error': err}, status=400)
    return JsonResponse({'ok': True, 'settings': data})


@login_required(login_url='/chatbot/login/')
def chatbot_widget_icon(request):
    """POST icon=<picha> — ikoni/logo ya mmiliki kwenye chat ya tovuti (1,000/= na kuendelea)."""
    bot = _own_bot(request)
    if not bot:
        return redirect('chatbot_setup_wizard')
    if request.method != 'POST':
        return redirect('/chatbot/website/#iconRow')
    if request.POST.get('remove'):
        bot.widget_icon = ''
        bot.save(update_fields=['widget_icon'])
        messages.success(request, "The chat now shows the JamiiBot icon.")
        return redirect('/chatbot/website/#iconRow')
    f = request.FILES.get('icon')
    ctype = (getattr(f, 'content_type', '') or '').lower()
    if not f or ctype not in ('image/png', 'image/jpeg', 'image/webp'):
        messages.error(request, "Choose a PNG, JPG or WEBP picture.")
    elif f.size > 2 * 1024 * 1024:
        messages.error(request, "The picture is too big. Use one under 2 MB.")
    else:
        from apps import storage
        res = storage.upload(f, folder=f'chatbot/icons/{bot.pk}', content_type=ctype)
        if res.get('success') and str(res.get('url', '')).startswith('https://'):
            bot.widget_icon = res['url'][:500]
            bot.save(update_fields=['widget_icon'])
            messages.success(request, "Your icon is on the chat now.")
        else:
            logger.warning('[%s] ikoni ya widget haikupakiwa: %s', bot.session_name, res.get('error'))
            messages.error(request, "The picture didn't upload. Please try again.")
    return redirect('/chatbot/website/#iconRow')


@login_required(login_url='/chatbot/login/')
def chatbot_widget_triggers(request):
    """POST triggers=<JSON> — salamu za kiotomatiki za kidirisha."""
    bot = _own_bot(request)
    if not bot:
        return JsonResponse({'ok': False, 'error': 'No bot'}, status=404)
    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'POST only'}, status=405)
    from . import triggers
    data, err = triggers.save(bot, request.POST.get('triggers'))
    if err:
        return JsonResponse({'ok': False, 'error': err}, status=400)
    return JsonResponse({'ok': True, 'triggers': data})


@login_required(login_url='/chatbot/login/')
def chatbot_connect_qr(request):
    """
    JSON kwa ukurasa unaopiga kila sekunde 5. QR ya WhatsApp inaisha
    baada ya ~60s, kwa hiyo lazima ionekane mpya bila kurefresh.
    """
    bot = _own_bot(request)
    if not bot:
        return JsonResponse({'success': False, 'error': 'Hakuna bot'}, status=404)

    sub = getattr(bot, 'subscription', None)
    if not sub or not sub.is_active:
        return JsonResponse({'success': False, 'error': 'Mpango wako haujaanza'}, status=403)

    from apps.chatbot import bridge
    data = bridge.session_qr(bot.session_name)

    # Session bado haijaanzishwa kwenye bridge (bridge ilirestart, n.k.)
    if not data.get('success') and 'haipo' in str(data.get('error', '')):
        bridge.start_session(bot.session_name)
        data = bridge.session_qr(bot.session_name)

    _apply_session_status(bot, data)

    # Onyo la namba: aliyoiandika hatua ya 5 dhidi ya aliyoiscan
    connected = (data.get('number') or '').lstrip('0')
    declared  = re.sub(r'\D', '', bot.whatsapp_number or '').lstrip('0')
    if connected and declared and not (connected.endswith(declared) or declared.endswith(connected)):
        data['number_mismatch'] = bot.whatsapp_number

    return JsonResponse(data)


@login_required(login_url='/chatbot/login/')
def chatbot_connect_action(request):
    """restart | disconnect — kwa bot ya mtumiaji mwenyewe pekee."""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'POST pekee'}, status=405)

    bot = _own_bot(request)
    if not bot:
        return JsonResponse({'success': False, 'error': 'Hakuna bot'}, status=404)

    sub = getattr(bot, 'subscription', None)
    if not sub or not sub.is_active:
        return JsonResponse({'success': False, 'error': 'Mpango wako haujaanza'}, status=403)

    from apps.chatbot import bridge
    action = request.POST.get('action', '')

    if action == 'restart':
        data = bridge.restart_session(bot.session_name)
    elif action == 'disconnect':
        # Kufuta session kunamlazimisha kuscan upya. Anaandika jina la
        # biashara yake kwanza — kama GitHub inavyodai jina la repo.
        typed = (request.POST.get('confirm') or '').strip().lower()
        if typed != (bot.business_name or '').strip().lower():
            return JsonResponse({
                'success': False,
                'error': 'Andika jina la biashara yako kwa usahihi.',
            }, status=400)
        data = bridge.logout_session(bot.session_name)
    else:
        return JsonResponse({'success': False, 'error': 'Kitendo hakijulikani'}, status=400)

    _apply_session_status(bot, data)
    return JsonResponse(data)


def _apply_session_status(bot, data):
    """Hifadhi hali kutoka bridge kwenye BotConfig."""
    if not data.get('success'):
        return
    fields = []
    status = data.get('status')
    if status and status != bot.connection_status:
        bot.connection_status = status
        fields.append('connection_status')
    number = data.get('number') or ''
    if number != bot.connected_number:
        bot.connected_number = number
        fields.append('connected_number')
    if status == 'connected':
        bot.last_seen_at = timezone.now()
        fields.append('last_seen_at')
    if fields:
        bot.save(update_fields=fields)


@login_required(login_url='/chatbot/login/')
def chatbot_pause(request):
    """Kitufe cha Pause / Resume kwenye dashboard — mteja anasimamisha bot yake wakati wowote."""
    if request.method != 'POST':
        return redirect('chatbot_dashboard')
    bot = _own_bot(request)
    if not bot:
        return redirect('chatbot_setup_wizard')
    action = request.POST.get('action')
    if action == 'pause' and not bot.paused_at:
        bot.paused_at = timezone.now()
        bot.save(update_fields=['paused_at', 'updated_at'])
        messages.success(request, f"{bot.bot_name} is paused. It will not reply to customers until you resume it.")
    elif action == 'resume' and bot.paused_at:
        bot.paused_at = None
        bot.save(update_fields=['paused_at', 'updated_at'])
        messages.success(request, f"{bot.bot_name} is back on and replying to customers.")
    return redirect('chatbot_dashboard')


@login_required(login_url='/chatbot/login/')
def chatbot_resume(request, conv_id):
    """
    Kitufe cha 'Bot irudi' kwenye portal.

    Ni njia ile ile ya `endelea` ya WhatsApp — mmiliki mwingine
    anapendelea kubonyeza. Conversation inapatikana kupitia bot yake
    mwenyewe pekee.
    """
    if request.method != 'POST':
        return redirect('chatbot_conversations')

    bot = _own_bot(request)
    if not bot:
        return redirect('chatbot_setup_wizard')

    conv = get_object_or_404(Conversation, id=conv_id, bot=bot)
    if conv.resume_bot():
        who = conv.customer_name or conv.customer_phone
        messages.success(request, f"Bot imerudi kwa {who}.")
    else:
        messages.info(request, "Mazungumzo haya hayakuwa yamesimama.")
    return redirect('chatbot_conversations')


# ════════════════════════════════════════════════════════
# PORTAL: MAARIFA YA BOT
# ════════════════════════════════════════════════════════

@login_required(login_url='/chatbot/login/')
def chatbot_knowledge(request):
    """
    Maswali bot iliyoshindwa kuyajibu, na rasimu za majibu.

    Hapa ndipo mmiliki anapofundisha bot yake. Hakuna kitu
    kinachoingia kwenye maarifa ya bot bila yeye kubonyeza.
    """
    from .models import KnowledgeGap

    bot = _own_bot(request)
    if not bot:
        return redirect('chatbot_setup_wizard')

    if request.method == 'POST' and request.POST.get('action') == 'save_rules':
        rules = request.POST.get('custom_rules', '').replace('\r\n', '\n').strip()
        if len(rules) > RULES_MAX:
            messages.error(request, f"Rules are too long ({len(rules)} characters). Keep them under {RULES_MAX}.")
        else:
            bot.custom_rules = rules
            bot.save(update_fields=['custom_rules'])
            messages.success(request, "Rules saved — your bot follows them from the next message."
                             if rules else "Rules cleared.")
        from django.urls import reverse
        return redirect(reverse('chatbot_knowledge') + '#rules')

    if request.method == 'POST' and request.POST.get('action') in ('add_url', 'add_file', 'add_text'):
        _add_document(request, bot)
        from django.urls import reverse
        return redirect(reverse('chatbot_knowledge') + '#sources')

    from . import documents, brain
    gaps = bot.knowledge_gaps.exclude(status='dismissed')
    docs = list(bot.documents.all())
    # Mmiliki anaona kurasa zilizosomwa, maonyo, na maandishi yenyewe
    for d in docs:
        d.pages = documents.pages_of(d)
        d.warnings = documents.warnings(d)
        d.organized_from = documents.organized_from(d)
        d.body = documents.body_of(d.content)
    # "Jaribu swali": taarifa zipi bot ingetumia (bila kuita AI)
    # Orodha mbili tu (si maswali manne ya hesabu tofauti)
    # Maswali yote (wazi + yaliyojibiwa) kwa swali MOJA, kisha yanagawanywa.
    # Kikomo kikifikiwa tu ndipo hesabu ya yaliyojibiwa inaulizwa kando.
    GAP_CAP = 2000
    every = list(gaps.filter(status__in=['open', 'drafted', 'answered'])[:GAP_CAP])
    open_gaps = [g for g in every if g.status != 'answered']
    all_answered = [g for g in every if g.status == 'answered']
    answered = all_answered[:20]
    answered_count = (len(all_answered) if len(every) < GAP_CAP
                      else gaps.filter(status='answered').count())
    trial = None
    question = (request.GET.get('jaribu') or '').strip()[:300]
    if question:
        trial = brain.explain(bot, question)
    return render(request, 'chatbot/portal/knowledge.html', {
        'documents': docs,
        'trial': trial,
        'whatsapp_number': bot.whatsapp_number,
        'doc_max': documents.MAX_DOCS,
        'doc_room': max(0, documents.TOTAL_MAX_CHARS - sum(len(d.content or '') for d in docs)),
        'doc_total_max': documents.TOTAL_MAX_CHARS,
        'rules_max': RULES_MAX,
        'client': bot.client,    # menyu ya pembeni inahitaji client (bila hiyo: "Complete Setup")
        'bot': bot,
        'open_gaps':   open_gaps,
        'answered':    answered,
        'open_count':  len(open_gaps),
        'answered_count': answered_count,
    })


RULES_MAX = 8000


def _add_document(request, bot):
    """Link, faili au maandishi -> BotDocument. Makosa yanaonyeshwa kwa mmiliki."""
    from . import documents
    action = request.POST.get('action')
    try:
        if bot.documents.count() >= documents.MAX_DOCS:
            raise documents.DocError(f"You can add up to {documents.MAX_DOCS} sources. Remove one first.")
        # Link na faili: soma -> chambua na panga (digest.py) -> hifadhi
        if action == 'add_url':
            url = request.POST.get('url', '').strip()
            if not url:
                raise documents.DocError("Paste a link first.")
            title, text = documents.read_url(url)
            content, state, why = documents.prepare(bot, 'url', title, text)
            doc, cut = documents.save(bot, 'url', title, url, content)
        elif action == 'add_file':
            f = request.FILES.get('file')
            if not f:
                raise documents.DocError("Choose a file first.")
            title, text = documents.read_file(f)
            content, state, why = documents.prepare(bot, 'file', title, text)
            doc, cut = documents.save(bot, 'file', title, f.name, content)
        else:
            text = request.POST.get('text', '')
            title = request.POST.get('title', '').strip() or 'Notes'
            doc, cut = documents.save(bot, 'text', title, '', text)
            state, why = 'pasted', ''
    except documents.DocError as e:
        messages.error(request, str(e))
        return None
    except Exception:
        logger.exception('kuongeza nyaraka kumeshindwa')
        messages.error(request, "Something went wrong reading that. Please try again.")
        return None

    _report_read(request, bot, doc, cut, state, why)
    return doc


def _report_read(request, bot, doc, cut, state='pasted', why=''):
    """Ujumbe kwa mmiliki: kurasa ngapi, kilichobaki baada ya kupangwa, na maonyo."""
    from . import documents
    pages = documents.pages_of(doc)
    note = " Only the first part was kept because it was very long." if cut else ""
    what = f"{len(pages)} page{'s' if len(pages) != 1 else ''}, " if doc.kind == 'url' else ''
    raw_n = documents.organized_from(doc)
    if state == 'ok' and raw_n:
        kept = len(documents.body_of(doc.content))
        messages.success(request, f"{bot.bot_name} read “{doc.title}” ({what}{raw_n:,} characters), "
                                  f"kept the useful parts and organized them ({kept:,} characters). "
                                  f"It uses them from the next message.{note}")
    else:
        messages.success(request, f"{bot.bot_name} has read “{doc.title}” ({what}{doc.chars:,} characters) "
                                  f"and uses it from the next message.{note}")
    if state == 'raw':
        messages.warning(request, "It was saved as read, without organizing. "
                                  + (why or "Press the read-again button later to organize it."))
    for w in documents.warnings(doc):
        messages.warning(request, w)


@login_required(login_url='/chatbot/login/')
def chatbot_document_action(request, doc_id):
    """toggle | delete | refresh (soma link upya)"""
    from django.urls import reverse
    from .models import BotDocument
    back = reverse('chatbot_knowledge') + '#sources'
    if request.method != 'POST':
        return redirect(back)
    bot = _own_bot(request)
    if not bot:
        return redirect('chatbot_setup_wizard')
    doc = get_object_or_404(BotDocument, id=doc_id, bot=bot)
    action = request.POST.get('action', '')
    if action == 'delete':
        doc.delete()
        messages.info(request, f"Removed “{doc.title}”. The bot no longer uses it.")
    elif action == 'toggle':
        doc.is_active = not doc.is_active
        doc.save(update_fields=['is_active', 'updated_at'])
        messages.info(request, f"“{doc.title}” is {'on' if doc.is_active else 'off'}.")
    elif action == 'refresh':
        from . import documents
        try:
            doc, cut, state, why = documents.refresh(doc)
        except documents.DocError as e:
            messages.error(request, str(e))
        except Exception:
            logger.exception('kusoma link upya kumeshindwa')
            messages.error(request, "Something went wrong reading that. Please try again.")
        else:
            _report_read(request, bot, doc, cut, state, why)
    return redirect(back)


@login_required(login_url='/chatbot/login/')
def chatbot_knowledge_action(request, gap_id):
    """draft | approve | dismiss"""
    from .models import KnowledgeGap
    from . import knowledge

    if request.method != 'POST':
        return redirect('chatbot_knowledge')

    bot = _own_bot(request)
    if not bot:
        return redirect('chatbot_setup_wizard')

    gap = get_object_or_404(KnowledgeGap, id=gap_id, bot=bot)
    action = request.POST.get('action', '')

    if action == 'draft':
        text = knowledge.draft_answer(bot, gap)
        if text:
            gap.suggested_answer = text
            gap.status = 'drafted'
            gap.save(update_fields=['suggested_answer', 'status'])
            return JsonResponse({'success': True, 'answer': text})
        return JsonResponse({'success': False, 'error': 'Could not write a draft. Please try again.'}, status=502)

    if action == 'approve':
        answer = request.POST.get('answer', '').strip()
        if not answer:
            messages.error(request, "The answer cannot be empty.")
            return redirect('chatbot_knowledge')
        knowledge.approve(gap, answer)
        messages.success(request, "Saved — the bot now knows this answer.")
        return redirect('chatbot_knowledge')

    if action == 'dismiss':
        gap.status = 'dismissed'
        gap.save(update_fields=['status'])
        messages.info(request, "Swali limeondolewa kwenye orodha.")
        return redirect('chatbot_knowledge')

    return redirect('chatbot_knowledge')
