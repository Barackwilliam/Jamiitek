"""Kurasa za kifurushi cha 10,000/= (Pro): Miadi, Bot zangu na Timu.

Zote zinapita `account.resolve`, kwa hiyo mmiliki na wahudumu wake wanaona
bot ile ile. Mhudumu anaweza kuona miadi (anafanya kazi na wateja), lakini
hawezi kuongeza bot wala kubadilisha timu.
"""
import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils import timezone

from . import account, appointments, plans
from .i18n import t as _t
from .models import Appointment, BotConfig, BotSubscription, TeamMember

logger = logging.getLogger(__name__)

DAY_CHOICES = list(enumerate(appointments.DAY_NAMES['en']))


def owner_only(view):
    """Wahudumu hawagusi malipo, timu, bot wala mipangilio ya bot."""
    def wrapped(request, *args, **kwargs):
        if request.user.is_authenticated and account.is_member(request):
            messages.info(request, _t(request, "Only the account owner can open that page."))
            return redirect('chatbot_conversations')
        return view(request, *args, **kwargs)
    wrapped.__name__ = view.__name__
    wrapped.__doc__ = view.__doc__
    return wrapped


# ─────────────────────────────────────────────
# MIADI
# ─────────────────────────────────────────────
@login_required(login_url='chatbot_login')
def chatbot_appointments(request):
    client, bot = account.resolve(request)
    if not bot:
        return redirect('chatbot_setup_wizard')

    if request.method == 'POST':
        action = request.POST.get('action', '')
        if action == 'settings':
            if account.is_member(request):
                messages.error(request, _t(request, "Only the account owner can change booking settings."))
            else:
                _, err = appointments.save_settings(bot, request.POST)
                if err:
                    messages.error(request, _t(request, err))
                else:
                    messages.success(request, _t(request, "Booking settings saved."))
        elif action in ('done', 'cancel'):
            appt = Appointment.objects.filter(bot=bot, pk=request.POST.get('id') or 0).first()
            if appt and appt.status == 'booked':
                appt.status = 'done' if action == 'done' else 'cancelled'
                appt.save(update_fields=['status'])
                messages.success(request, _t(request, "Booking updated."))
        return redirect('chatbot_appointments')

    show = request.GET.get('show', 'upcoming')
    now = timezone.now()
    qs = Appointment.objects.filter(bot=bot)
    if show == 'past':
        qs = qs.filter(starts_at__lt=now).order_by('-starts_at')
    elif show == 'all':
        qs = qs.order_by('-starts_at')
    else:
        show = 'upcoming'
        qs = qs.filter(starts_at__gte=now, status='booked').order_by('starts_at')
    cfg = appointments.settings_for(bot)
    return render(request, 'chatbot/portal/appointments.html', {
        'bot': bot,
        'items': qs[:200],
        'show': show,
        'cfg': cfg,
        'services_text': '\n'.join(cfg['services']),
        'day_choices': DAY_CHOICES,
        'slot_choices': appointments.SLOT_CHOICES,
        'upcoming_count': Appointment.objects.filter(bot=bot, status='booked', starts_at__gte=now).count(),
        'is_member': account.is_member(request),
    })


# ─────────────────────────────────────────────
# BOT ZANGU
# ─────────────────────────────────────────────
@login_required(login_url='chatbot_login')
@owner_only
def chatbot_bots(request):
    client, current = account.resolve(request)
    if not client:
        return redirect('chatbot_setup_wizard')
    # Bot zote, kifurushi chao na bot ya kwanza (_jb_primary) kwa swali MOJA
    bots = list(account.bots_with_extras(client=client).order_by('created_at'))

    if request.method == 'POST':
        action = request.POST.get('action', '')
        if action == 'switch':
            bot = next((b for b in bots if str(b.pk) == request.POST.get('bot')), None)
            if bot:
                account.select(request, bot)
                messages.success(request, f"{_t(request, 'Now managing')} {bot.bot_name}.")
            return redirect('chatbot_dashboard')
        if action == 'add':
            if not plans.can_add_bot(client):
                messages.error(request, _t(request, "Your plan doesn't allow another bot. The Pro plan includes 3 bots."))
                return redirect('chatbot_bots')
            bot = _new_bot(client)
            account.select(request, bot)
            messages.success(request, _t(request, "New bot created. Set it up below."))
            return redirect('/chatbot/setup/?step=1&edit=1')
        if action == 'delete':
            bot = next((b for b in bots if str(b.pk) == request.POST.get('bot')), None)
            err = _delete_bot(request, client, bot, bots, request.POST.get('confirm', ''))
            if err:
                messages.error(request, _t(request, err))
            else:
                messages.success(request, _t(request, "Bot deleted."))
            return redirect('chatbot_bots')
        return redirect('chatbot_bots')

    # Bot ya kwanza yenye kifurushi, na idadi ya bot, kutoka kwenye orodha
    # iliyopo (awali maswali 5 zaidi: primary_bot mara 2, count, tier…)
    primary = next((b for b in bots if b.pk == b._jb_primary), None)
    max_bots = plans.MAX_BOTS.get(plans.tier(primary), 1) if primary else 1
    return render(request, 'chatbot/portal/bots.html', {
        'bot': current,
        'bots': bots,
        'current': current,
        'primary': primary,
        'can_add': bool(primary) and len(bots) < max_bots,
        'max_bots': max_bots,
    })


def _delete_bot(request, client, bot, bots, typed):
    """
    Mmiliki anafuta bot yake (William Des 21 2026). Inarudisha kosa au ''.

    Kinga: bot iwe ya akaunti hii (orodha `bots` ni ya `client` tu), jina
    liandikwe sawa, na bot inayobeba kifurushi na historia ya malipo ya akaunti
    (bot ya kwanza) haifutwi: kufuta subscription kungefuta malipo yake pia.
    """
    if bot is None:
        return "That bot was not found."
    if ' '.join((typed or '').split()).lower() != ' '.join((bot.bot_name or '').split()).lower():
        return "Type the bot's name exactly to delete it."
    if len(bots) < 2:
        return "This is your only bot, so it can't be deleted."
    if bot.pk == bot._jb_primary:
        return "This bot carries your plan and payments, so it can't be deleted. You can delete your other bots."
    from .models import SubscriptionPayment as Payment
    if Payment.objects.filter(subscription__bot=bot).exists():
        return "This bot has payment history, so it can't be deleted."
    # WhatsApp ya bot hii inatenganishwa kwanza (isiendelee kupokea jumbe)
    if bot.session_name and bot.connection_status not in ('disconnected', 'logged_out'):
        try:
            from . import bridge
            bridge.logout_session(bot.session_name)
        except Exception:
            logger.warning('[%s] kutenganisha WhatsApp kabla ya kufuta kumeshindikana', bot.session_name)
    name, pk = bot.bot_name, bot.pk
    bot.delete()
    logger.info('Mmiliki %s alifuta bot %s (%s)', client.pk, name, pk)
    # Orodha ya bot za akaunti (pulse) na bot iliyochaguliwa
    from django.core.cache import caches
    try:
        caches['fast'].delete(f'jb:bots:{client.pk}')
    except Exception:
        pass
    if request.session.get(account.SESSION_BOT) == str(pk):
        request.session.pop(account.SESSION_BOT, None)
    return ''


def _new_bot(client):
    """Bot mpya (draft) yenye subscription inayofuata ya bot ya kwanza."""
    with transaction.atomic():
        bot = BotConfig.objects.create(
            client=client, bot_name='New bot', business_name=client.business_name,
            status='draft', is_active=False)
        main = plans.account_sub(plans.primary_bot(client) or bot)
        if main and main.bot_id != bot.pk:
            BotSubscription.objects.create(
                bot=bot, plan=main.plan, status=main.status,
                end_date=main.end_date, trial_ends=main.trial_ends)
    return bot


# ─────────────────────────────────────────────
# TIMU (wahudumu)
# ─────────────────────────────────────────────
@login_required(login_url='chatbot_login')
@owner_only
def chatbot_team(request):
    client, bot = account.resolve(request)
    if not client:
        return redirect('chatbot_setup_wizard')

    if request.method == 'POST':
        action = request.POST.get('action', '')
        if action == 'add':
            err = _add_member(client, request.POST)
            if err:
                messages.error(request, _t(request, err))
            else:
                messages.success(request, _t(request, "Agent added. Share the username and password with them yourself."))
        elif action in ('disable', 'enable'):
            m = TeamMember.objects.filter(client=client, pk=request.POST.get('id') or 0).first()
            if m:
                if action == 'enable' and not plans.can_add_agent(client):
                    messages.error(request, _t(request, "You've reached the number of agents on your plan."))
                else:
                    m.is_active = action == 'enable'
                    m.save(update_fields=['is_active'])
                    m.user.is_active = m.is_active
                    m.user.save(update_fields=['is_active'])
                    messages.success(request, _t(request, "Agent updated."))
        return redirect('chatbot_team')

    primary = plans.primary_bot(client)
    return render(request, 'chatbot/portal/team.html', {
        'bot': bot,
        'members': client.team.select_related('user').order_by('-is_active', 'name'),
        'can_add': plans.can_add_agent(client),
        'max_agents': plans.MAX_AGENTS.get(plans.tier(primary), 0) if primary else 0,
    })


def _add_member(client, post):
    if not plans.can_add_agent(client):
        return "Your plan doesn't include more agents. The Pro plan includes 10."
    name = (post.get('name') or '').strip()[:120]
    username = (post.get('username') or '').strip().lower()
    password = post.get('password') or ''
    if not (name and username and password):
        return "Fill in the name, username and password."
    if User.objects.filter(username__iexact=username).exists():
        return "That username is already taken."
    from apps.security import password_problems
    problems = password_problems(password, username, '', name)
    if problems:
        return problems[0]
    with transaction.atomic():
        user = User.objects.create_user(username=username, password=password,
                                        first_name=name.split()[0])
        TeamMember.objects.create(client=client, user=user, name=name)
    return ''


# ─────────────────────────────────────────────
# LUGHA (kitufe cha EN/SW)
# ─────────────────────────────────────────────
def chatbot_language(request, lang):
    """Badilisha lugha ya dashboard na urudi ukurasa ule ule."""
    from django.utils.http import url_has_allowed_host_and_scheme
    from .i18n import LANGS, SESSION_KEY
    from .models import ChatbotClient
    if lang in LANGS:
        request.session[SESSION_KEY] = lang
        if request.user.is_authenticated:
            ChatbotClient.objects.filter(user=request.user).update(ui_language=lang)
    nxt = request.GET.get('next') or request.META.get('HTTP_REFERER') or '/chatbot/dashboard/'
    if not url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()},
                                           require_https=request.is_secure()):
        nxt = '/chatbot/dashboard/'
    return redirect(nxt)


# ─────────────────────────────────────────────
# KUFUTA MAZUNGUMZO NA WAGENI (William, Des 21 2026)
# ─────────────────────────────────────────────
# Mmiliki pekee. Kila id inakaguliwa kuwa ya bot za akaunti hii; ujumbe
# unafutwa pamoja na mazungumzo (CASCADE), oda/tiketi/miadi zinabaki na
# `conversation` tupu (SET_NULL).
BULK_LIMIT = 300


def _bulk_guard(request):
    from django.http import JsonResponse
    if request.method != 'POST':
        return None, JsonResponse({'ok': False, 'error': 'POST only'}, status=405)
    if account.is_member(request):
        return None, JsonResponse({'ok': False, 'error': 'Only the account owner can delete chats.'}, status=403)
    client, bot = account.resolve(request)
    if not client:
        return None, JsonResponse({'ok': False, 'error': 'No account'}, status=404)
    return client, None


@login_required(login_url='chatbot_login')
def chatbot_conversations_delete(request):
    """POST ids=<uuid> (moja au nyingi) — inafuta mazungumzo kwa kudumu. JSON."""
    import uuid
    from django.http import JsonResponse
    from .models import Conversation
    client, err = _bulk_guard(request)
    if err:
        return err
    ids = []
    for raw in request.POST.getlist('ids')[:BULK_LIMIT]:
        try:
            ids.append(uuid.UUID(str(raw)))
        except (ValueError, TypeError):
            continue
    if not ids:
        return JsonResponse({'ok': False, 'error': 'Pick at least one chat.'}, status=400)
    qs = Conversation.objects.filter(pk__in=ids, bot__client=client)
    found = [str(i) for i in qs.values_list('pk', flat=True)]
    deleted = len(found)
    with transaction.atomic():
        qs.delete()
    logger.info('[%s] mmiliki amefuta mazungumzo %d', client.pk, deleted)
    return JsonResponse({'ok': True, 'deleted': deleted, 'ids': found})


@login_required(login_url='chatbot_login')
def chatbot_visitors_delete(request):
    """
    POST items=<bot_id>:<key> (moja au nyingi), chats=1 (hiari) — inaondoa
    wageni kwenye orodha ya Visitors, na chats zao ukitaka. JSON.
    Mgeni aliye bado kwenye tovuti anarudi kwenye orodha kwa ishara inayofuata.
    """
    import re
    from django.http import JsonResponse
    from . import pulse
    from .models import Conversation, WebVisitor
    client, err = _bulk_guard(request)
    if err:
        return err
    bot_ids = {str(b) for b in BotConfig.objects.filter(client=client).values_list('pk', flat=True)}
    pairs = set()
    for raw in request.POST.getlist('items')[:BULK_LIMIT]:
        bid, _, key = str(raw).partition(':')
        key = re.sub(r'[^a-zA-Z0-9]', '', key)[:20]
        if bid in bot_ids and key.startswith('w') and len(key) >= 7:
            pairs.add((bid, key))
    if not pairs:
        return JsonResponse({'ok': False, 'error': 'Pick at least one visitor.'}, status=400)
    with_chats = str(request.POST.get('chats', '')).lower() in ('1', 'true', 'on')
    visitors = chats = 0
    with transaction.atomic():
        for bid, key in pairs:
            visitors += WebVisitor.objects.filter(bot_id=bid, key=key).delete()[1].get('chatbot.WebVisitor', 0)
            if with_chats:
                chats += Conversation.objects.filter(bot_id=bid, customer_phone=key).delete()[1].get('chatbot.Conversation', 0)
    for bid, key in pairs:
        pulse.gone(bid, key)
    logger.info('[%s] mmiliki amefuta wageni %d, chats %d', client.pk, visitors, chats)
    return JsonResponse({'ok': True, 'deleted': visitors, 'chats': chats,
                         'items': [f'{b}:{k}' for b, k in sorted(pairs)]})
