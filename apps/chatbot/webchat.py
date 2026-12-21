"""
Chat ya website — JamiiBot kwenye tovuti ya mteja.

Mmiliki akishafungua bot na kuiunganisha WhatsApp, anaweza pia kuiweka
kwenye tovuti yake mwenyewe kwa mstari mmoja:

    <script src="https://www.jamiitek.com/chatbot/widget/<BOT_ID>.js" defer></script>

Script hiyo inatengeneza kitufe kinachoelea (floating button) chini
kulia. Mtembeleaji akibonyeza, dirisha la chat linafunguka lenye
mwonekano kama WhatsApp. Kila ujumbe unaenda:

    browser -> POST /chatbot/web/<BOT_ID>/ -> _process_message -> jibu

INJINI NI ILE ILE. `_process_message` haijui kama ujumbe umetoka
WhatsApp au tovuti — tunaipa `WebHandler` badala ya `BaileysHandler`.
Handler hiyo inanasa majibu ya bot (yanarudi kwenye browser) badala ya
kuyatuma WhatsApp. State machine, AI, rate limit, handoff — vyote
vinabaki kama vilivyo.

HANDOFF KWENYE TOVUTI
Mtembeleaji akihitaji binadamu:
  1. Taarifa inaenda kwa mmiliki — WhatsApp ya biashara NA email yake.
  2. Mtembeleaji anapewa namba ya mmiliki aipigie moja kwa moja
     (tovuti haina namba ya mtembeleaji, kwa hiyo yeye ndiye anayepiga).
  3. Mmiliki anaweza kumjibu hapa hapa — dashboard au `jibu` kwa WhatsApp.
     Kidirisha kinachukua jibu kwa `web_poll` (angalia `livechat.py`).
"""
import hashlib
import json
import logging
import re
import secrets

from django.conf import settings
from django.http import JsonResponse, HttpResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from . import visitors
from .models import BotConfig, Conversation, Message
from . import widget_settings as ws

logger = logging.getLogger('chatbot.webchat')


# ══════════════════════════════════════════════════════════════
#  HANDLER YA TOVUTI
# ══════════════════════════════════════════════════════════════

class WebHandler:
    """
    Interface ile ile ya `BaileysHandler` (`send_text`, `mark_as_read`,
    `send_interactive_list`) lakini:

      • jibu kwa MTEMBELEAJI linanaswa kwenye `self.replies` — linarudi
        kwenye browser kama JSON.
      • taarifa kwa MMILIKI (`owner_whatsapp`) inaendelea kwa WhatsApp
        halisi kupitia bridge, NA kwa email ya mmiliki.

    Tofauti kati ya hizo mbili ni `to`: ikiwa ni funguo ya mtembeleaji,
    ni jibu la chat; vinginevyo ni taarifa ya mmiliki.
    """

    def __init__(self, bot, customer_key):
        self.bot = bot
        self.customer_key = str(customer_key)
        self.jid = None
        self.replies = []
        self.owner_notified = False
        self.paused = False      # injini inaiweka True bot ikiwa imesimama

    # -- interface inayotarajiwa na injini --------------------------

    def is_configured(self):
        return True

    def mark_as_read(self, message_id):
        return {'success': True}

    def send_text(self, to, message, jid=None):
        if str(to) == self.customer_key:
            # Jibu la bot kwa mtembeleaji
            if message:
                self.replies.append(message)
            return {'success': True, 'message_id': f'web_{len(self.replies)}'}
        # `to` si mtembeleaji => ni taarifa ya mmiliki (handoff)
        return self._notify_owner(message)

    def send_image(self, to, url, caption='', jid=None):
        """Picha ya bidhaa: widget inaigeuza `[[img:URL]]` kuwa <img> (https pekee)."""
        if str(to) != self.customer_key:
            return self._notify_owner(caption)
        if url and str(url).startswith('https://'):
            self.replies.append(f"[[img:{url}]]\n{caption}".strip())
        elif caption:
            self.replies.append(caption)
        return {'success': True, 'message_id': f'web_{len(self.replies)}'}

    def send_interactive_list(self, to, header, body, button_text, sections):
        """Orodha ya huduma inakuwa maandishi — browser haina UI ya WhatsApp."""
        lines = [f'*{header}*', '', body, '']
        n = 0
        for section in sections or []:
            title = section.get('title')
            if title:
                lines.append(f'_{title}_')
            for row in section.get('rows', []):
                n += 1
                line = f"{n}. *{row.get('title', '')}*"
                desc = row.get('description')
                if desc:
                    line += f"\n   {desc}"
                lines.append(line)
            lines.append('')
        if not n:
            return {'success': False, 'error': 'Hakuna vipengele'}
        lines.append('Andika namba ya huduma unayotaka, au uliza swali lako moja kwa moja.')
        return self.send_text(to, '\n'.join(lines).strip())

    def send_interactive_buttons(self, to, body, buttons):
        lines = [body, '']
        for i, b in enumerate(buttons[:3], start=1):
            lines.append(f"{i}. {b.get('title', '')}")
        return self.send_text(to, '\n'.join(lines).strip())

    # -- taarifa ya mmiliki -----------------------------------------

    def _notify_owner(self, message):
        """Taarifa ya handoff -> WhatsApp ya biashara + email ya mmiliki."""
        ok = False

        # 1) WhatsApp ya biashara (kama bridge na session zipo)
        try:
            from .bridge import BaileysHandler, is_configured as _bridge_ok
            if _bridge_ok() and self.bot.owner_whatsapp:
                res = BaileysHandler(self.bot).send_text(self.bot.owner_whatsapp, message)
                ok = ok or bool(res.get('success'))
        except Exception:
            logger.exception('[%s] handoff ya tovuti -> WhatsApp imeshindwa', self.bot.session_name)

        # 2) Email ya mmiliki — njia ya uhakika (bridge inaweza kuwa chini)
        try:
            if self._email_owner(message):
                ok = True
        except Exception:
            logger.exception('[%s] handoff ya tovuti -> email imeshindwa', self.bot.session_name)

        self.owner_notified = self.owner_notified or ok
        return {'success': ok, 'message_id': 'owner_notify'}

    def _email_owner(self, message):
        # Taarifa hii ni ya mwenye bot (mteja wa JamiiTek). Awali, mteja asipokuwa na email, ilitumwa kwa
        # EMAIL_HOST_USER — yaani JamiiTek ilipata taarifa za wateja wa biashara za watu wengine.
        to = ''
        try:
            client = self.bot.client
            to = (client.email or '').strip() or (getattr(client.user, 'email', '') or '').strip()
        except Exception:
            to = ''
        if not to:
            logger.warning('[%s] mwenye bot hana email — taarifa ya tovuti imetumwa WhatsApp tu',
                           self.bot.session_name)
            return False

        from apps.utils.customer_email import send_customer_email
        base = (getattr(settings, 'SITE_URL', '') or 'https://www.jamiitek.com').rstrip('/')
        body = _english(_strip_md(message))
        # Njia hii inatumiwa na taarifa mbili tofauti: mteja anahitaji binadamu, na bot imeacha kujibu.
        if 'imeacha kujibu' in (message or ''):
            reason = next((en for sw, en in _PAUSE_EN if sw in (message or '')), 'its service has stopped')
            subject = f"{self.bot.bot_name} has stopped replying to customers — {self.bot.business_name}"
            text = (f"Hello,\n\nYour JamiiBot {self.bot.bot_name} has stopped replying to customers because "
                    f"{reason}.\n\nCustomers are still writing to you. Reply to them yourself, or turn the bot "
                    f"back on from your billing page.")
            button = ('Turn the bot back on', f'{base}/chatbot/billing/')
        else:
            subject = f"A website visitor wants to talk to you — {self.bot.business_name}"
            text = (f"Hello,\n\nA visitor on your website chat asked to talk to a person, so "
                    f"{self.bot.bot_name} has paused for them.\n\n{body}")
            button = ('Open your conversations', f'{base}/chatbot/conversations/')
        send_customer_email(to, subject, text, button=button, category='handoff')
        return True


# Taarifa za mmiliki zimeandikwa kwa Kiswahili kwa ajili ya WhatsApp; email za wateja ni kwa Kiingereza.
_PAUSE_EN = (
    ('siku 7 za majaribio zimeisha', 'the 7-day free trial has ended'),
    ('kifurushi chako kimeisha muda wake', 'your plan has ended'),
    ('huduma imesimamishwa', 'the service has been suspended'),
    ('jumbe za kifurushi chako za mwezi huu zimekwisha', "you have used all of this month's messages"),
)
_LINES_EN = (
    ('🙋 Mteja anasubiri muhudumu', '🙋 A customer is waiting for your team'),
    ('Mteja anasubiri muhudumu', 'A customer is waiting for your team'),
    ('fungua chat kwenye WhatsApp ya biashara', 'open the chat in your business WhatsApp'),
    ('Sababu: Ameomba', 'Reason: they asked'),
    ('Sababu:', 'Reason:'),
    ('Mazungumzo ya mwisho:', 'Latest messages:'),
    ('Mteja:', 'Customer:'),
    ('Bot imesimama kwa mteja huyu na haitajibu tena.', 'The bot has stopped replying to this customer.'),
    ('Ukimaliza, andika:', 'When you are done, send:'),
    ('mgeni wa tovuti', 'website visitor'),
    ('Bot imesimama kwa mgeni huyu wa tovuti.', 'The bot has paused for this website visitor.'),
    ('Mjibu hapa hapa:', 'Reply from WhatsApp:'),
    ('ujumbe wako', 'your message'),
    ('au kwenye dashboard yako (Conversations).', 'or from your dashboard (Conversations).'),
    ('Uko nje ya saa za kazi, kwa hiyo bot imemwomba aache namba au email.',
     "It's outside your office hours, so the bot asked them to leave a number or email."),
)


def _english(text):
    text = re.sub(r'Asipojibiwa ndani ya dakika (\d+), bot itarudi kumhudumia\.',
                  r'If nobody replies within \1 minutes, the bot will take over again.', text or '')
    for sw, en in _LINES_EN:
        text = text.replace(sw, en)
    return text


def _strip_md(text):
    """Ondoa alama za WhatsApp (*bold*, _italic_) kwa email/plaintext."""
    text = re.sub(r'\*(.*?)\*', r'\1', text or '', flags=re.S)
    text = re.sub(r'_(.*?)_', r'\1', text, flags=re.S)
    return text


# ══════════════════════════════════════════════════════════════
#  MSAADA
# ══════════════════════════════════════════════════════════════

def _raw_visitor(visitor):
    """
    Kitambulisho ghafi cha browser (kutoka localStorage). Kikiwa tupu au
    kibovu, tunazalisha kipya. Hiki ndicho tunachomrudishia browser
    ahifadhi — SI funguo ya database, ili kisiongezeke kila zunguko.
    """
    clean = re.sub(r'[^a-zA-Z0-9]', '', str(visitor or ''))
    if len(clean) < 6:
        clean = secrets.token_hex(8)   # herufi 16
    return clean[:32]


def _customer_key(raw):
    """
    Funguo ya database kwa kila browser. `Conversation.customer_phone` ina
    kikomo cha herufi 20, kwa hiyo tunafupisha na kuweka 'w' mbele ili
    isichanganyike na namba halisi za simu.

    LAZIMA iwe idempotent: `_customer_key(x)` ni ile ile kila mara kwa `x`
    ile ile. Ndiyo maana tunaipa kitambulisho GHAFI (`_raw_visitor`), si
    funguo iliyokwisha tengenezwa — vinginevyo 'w' ingeongezeka kila
    zunguko na kila ujumbe ungetengeneza mazungumzo mapya.
    """
    clean = re.sub(r'[^a-zA-Z0-9]', '', str(raw or '')) or secrets.token_hex(8)
    return ('w' + clean)[:20]


def _clean_greeting(text, name=''):
    """Weka jina; ondoa nafasi zilizobaki ('Karibu !' -> 'Karibu!')."""
    g = (text or '').replace('{name}', name or '')
    if not name:
        g = re.sub(r'\s+([!?.,])', r'\1', g)
        g = re.sub(r'\s{2,}', ' ', g)
    return g.strip()


def _owner_call_number(bot):
    """Namba ya mmiliki mtembeleaji anayoweza kuipigia. Tupu ikiwa haipo."""
    num = (bot.owner_whatsapp or '').strip()
    if not num:
        try:
            num = (bot.client.phone or '').strip()
        except Exception:
            num = ''
    return num


def _cors(response, request):
    origin = request.headers.get('Origin', '*')
    response['Access-Control-Allow-Origin'] = origin or '*'
    response['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
    response['Access-Control-Allow-Headers'] = 'Content-Type'
    response['Access-Control-Max-Age'] = '86400'
    response['Vary'] = 'Origin'
    return response


# ══════════════════════════════════════════════════════════════
#  VIEW: POST ujumbe wa chat
# ══════════════════════════════════════════════════════════════

@csrf_exempt
def web_chat(request, bot_id):
    """
    Browser -> Django. Inakimbiza injini PAPO HAPO (si nyuma kama
    WhatsApp) kwa sababu browser inasubiri jibu kwenye response ile ile.
    """
    if request.method == 'OPTIONS':
        return _cors(HttpResponse(status=204), request)

    if request.method != 'POST':
        return _cors(JsonResponse({'error': 'POST pekee'}, status=405), request)

    try:
        bot = BotConfig.objects.select_related('client').get(id=bot_id)
    except (BotConfig.DoesNotExist, ValueError, Exception):
        return _cors(JsonResponse({'error': 'Bot haipo'}, status=404), request)

    if not bot.is_active or bot.status != 'active':
        return _cors(JsonResponse({
            'replies': [ws.server_text(bot, 'unavailable')],
            'handoff': False,
        }), request)

    try:
        data = json.loads(request.body or '{}')
    except (json.JSONDecodeError, ValueError):
        return _cors(JsonResponse({'error': 'JSON si sahihi'}, status=400), request)

    text = (data.get('message') or '').strip()[:2000]
    raw = _raw_visitor(data.get('visitor') or '')

    # Kikomo kwa IP: mgeni anaweza kubadilisha `visitor` kila ombi, kwa hiyo
    # kikomo cha kila mteja peke yake hakitoshi kuzuia mafuriko ya AI.
    from apps.turnstile import get_client_ip
    from .ratelimit import _hit
    ip = get_client_ip(request) or 'unknown'
    ok_m, _ = _hit(f'chat:web:ip:m:{bot.id}:{ip}', 20, 60)
    ok_h, _ = _hit(f'chat:web:ip:h:{ip}', 300, 3600)
    if not (ok_m and ok_h):
        return _cors(JsonResponse({
            'replies': [ws.server_text(bot, 'too_many')],
            'handoff': False,
        }, status=429), request)
    contact_name = (data.get('name') or '').strip()[:60]

    customer_key = _customer_key(raw)

    if not text:
        # Kufungua dirisha. Salamu inatoka HAPA (server) mara MOJA tu, si
        # kwenye browser — vinginevyo ingeonekana mara mbili: browser
        # ingeionyesha, kisha injini ingeirudia kwenye ujumbe wa kwanza.
        conv, is_new = Conversation.objects.get_or_create(
            bot=bot, customer_phone=customer_key,
            defaults={'wa_contact_name': contact_name,
                      'customer_name':   contact_name,
                      'metadata':        {'state': 'greeting'}},
        )
        greeting = _clean_greeting(bot.greeting_msg or 'Karibu! Nitakusaidiaje leo?', contact_name)
        # Mgeni amebonyeza salamu ya kiotomatiki (`triggers.py`): hiyo ndiyo
        # inakuwa ujumbe wa kwanza wa bot, na inahifadhiwa ili mmiliki na AI
        # waione. Maneno yasiyo kwenye orodha ya mmiliki yanapuuzwa.
        from . import triggers
        opener = triggers.accepted_text(bot, data.get('trigger'))
        if opener:
            greeting = opener
        replies = [greeting]

        if opener and not is_new:
            Message.objects.create(conversation=conv, role='assistant', content=opener,
                                   ai_model=triggers.AI_MODEL)
        if is_new:
            Message.objects.create(conversation=conv, role='assistant', content=greeting,
                                   ai_model=triggers.AI_MODEL if opener else '')
            # Salamu peke yake (swali moja). Jina na namba vinaulizwa na AI
            # baadaye, wakati unaofaa (apps/chatbot/flow.py).
            meta = conv.metadata or {}
            meta['state'] = 'chat'
            conv.metadata = meta
            conv.save(update_fields=['metadata'])
        else:
            # Mgeni anarudi. Anaona salamu tu — swali la jina au namba
            # halionyeshwi tena. Kama tungeacha hali ya 'collect_name',
            # ujumbe wake wa kwanza ungechukuliwa kama jina (ndivyo
            # "Unafanyaje kazi" ilivyokuwa jina). Tunarudi kwenye mazungumzo.
            meta = conv.metadata or {}
            if meta.get('state') in ('collect_name', 'collect_phone', 'greeting'):
                meta['state'] = 'chat'
                conv.metadata = meta
                conv.save(update_fields=['metadata'])

        from . import livechat
        return _cors(JsonResponse({
            'replies': replies,
            'visitor': raw,
            'bot_name': bot.bot_name,
            'business_name': bot.business_name,
            'handoff': conv.is_human_handoff,
            'live': livechat.human_is_live(conv),
            # Kidirisha kinaanza kuuliza majibu ya binadamu kuanzia hapa
            'cursor': livechat.initial_cursor(conv).isoformat(),
        }), request)

    handler = WebHandler(bot, customer_key)

    msg_data = {
        'from':          customer_key,
        'text':          text,
        'message_id':    f'web_{timezone.now().timestamp()}_{secrets.token_hex(3)}',
        'contact_name':  contact_name,
        'msg_type':      'text',
        'jid':           '',
        'is_lid':        False,
        'channel':       'web',
    }

    from .views import _process_message

    try:
        _process_message(bot, msg_data, handler=handler)
    except Exception:
        logger.exception('[%s] web_chat: kushughulikia ujumbe kumeshindwa', bot.session_name)
        return _cors(JsonResponse({
            'replies': [ws.server_text(bot, 'error')],
            'visitor': customer_key,
            'handoff': False,
        }), request)

    conv = Conversation.objects.filter(bot=bot, customer_phone=customer_key).first()
    in_handoff = bool(conv and conv.is_human_handoff)

    replies = list(handler.replies)
    call_number = ''

    # Bot imesimama (trial imeisha, haijalipiwa). Kwenye WhatsApp tunanyamaza
    # kwa sababu mmiliki anaona ujumbe kwenye simu yake. Kwenye tovuti
    # hakuna anayeuona — ukimya ungeonekana kama site imeharibika.
    if getattr(handler, 'paused', False) and not replies:
        call_number = _owner_call_number(bot)
        if call_number:
            replies.append(ws.server_text(bot, 'paused_call', num=call_number))
        else:
            replies.append(ws.server_text(bot, 'paused'))

    from . import livechat
    live = bool(conv and livechat.human_is_live(conv))
    cursor = ''

    # Nje ya saa za kazi hakuna wa kusubiri: `maybe_rescue` inamwambia mgeni
    # papo hapo aache namba/email na bot inaendelea. Ujumbe huo unarudi hapa
    # hapa (si kwa poll), na `cursor` inasogea ili poll isiurudie.
    if in_handoff and not live and conv and not ws.is_open(bot):
        rescued = livechat.maybe_rescue(conv)
        if rescued:
            # "Nakuunganisha na mtoa huduma sasa hivi" ingepingana na ujumbe huu
            promise = (bot.human_handoff_msg or '').strip()
            replies = [r for r in replies if (r or '').strip() != promise or not promise]
            replies.append(rescued.content)
            cursor = rescued.created_at.isoformat()
            in_handoff = conv.is_human_handoff

    if in_handoff and not live:
        call_number = _owner_call_number(bot)
        # Kwenye tovuti, ukimya (kama WhatsApp) unaonekana kama bot
        # imeharibika. Kwa hiyo tunampa mtembeleaji jibu la wazi kila
        # wakati akiwa kwenye hali ya handoff — mpaka binadamu ajibu.
        # Akishajibu, wanazungumza moja kwa moja: hakuna "foleni" wala
        # namba ya kupiga kila ujumbe.
        if not replies:
            replies.append(ws.server_text(bot, 'queue'))
        if call_number:
            replies.append(ws.server_text(bot, 'call_owner', num=call_number))

    return _cors(JsonResponse({
        'replies':  replies,
        'visitor':  raw,
        'handoff':  in_handoff,
        'live':     live,
        'cursor':   cursor,
        'call_number': call_number,
        'bot_name': bot.bot_name,
        'business_name': bot.business_name,
    }), request)


# ══════════════════════════════════════════════════════════════
#  VIEW: GET majibu ya binadamu (kidirisha kinauliza kila sekunde chache)
# ══════════════════════════════════════════════════════════════

@csrf_exempt
def web_poll(request, bot_id):
    """
    Kidirisha cha tovuti kinauliza: "kuna jumbe mpya kwangu tangu `after`?"

    Inarudisha jumbe za nje ya mzunguko tu (jibu la mmiliki, uokoaji) —
    majibu ya kawaida ya bot yalishafika kwenye response ya `web_chat`.
    Ombi hili ni jepesi (swali moja la database) na kidirisha kinauliza
    haraka pale tu mgeni yuko kwenye handoff.
    """
    if request.method == 'OPTIONS':
        return _cors(HttpResponse(status=204), request)
    if request.method != 'GET':
        return _cors(JsonResponse({'error': 'GET pekee'}, status=405), request)

    try:
        bot = BotConfig.objects.get(id=bot_id)
    except (BotConfig.DoesNotExist, ValueError, Exception):
        return _cors(JsonResponse({'error': 'Bot haipo'}, status=404), request)

    from apps.turnstile import get_client_ip
    from .ratelimit import _hit
    ip = get_client_ip(request) or 'unknown'
    ok, _ = _hit(f'chat:web:poll:{bot.id}:{ip}', 60, 60)
    if not ok:
        return _cors(JsonResponse({'messages': [], 'retry': 30}, status=429), request)

    raw = re.sub(r'[^a-zA-Z0-9]', '', request.GET.get('visitor') or '')
    after_raw = request.GET.get('after') or ''
    empty = {'messages': [], 'handoff': False, 'live': False, 'cursor': after_raw}
    if len(raw) < 6:
        return _cors(JsonResponse(empty), request)

    conv = Conversation.objects.filter(bot=bot, customer_phone=_customer_key(raw)).first()
    if not conv:
        return _cors(JsonResponse(empty), request)

    from . import livechat
    if bot.is_active and bot.status == 'active':
        livechat.maybe_rescue(conv)

    cursor = livechat.parse_cursor(after_raw) or livechat.initial_cursor(conv)
    msgs = livechat.pending(conv, cursor)
    if msgs:
        cursor = msgs[-1].created_at
        if any(m.ai_model == livechat.HUMAN for m in msgs):
            # Jibu la mmiliki limemfikia mgeni: dashibodi inapiga mlio wa 'umefika'
            from . import pulse
            pulse.event(bot.id, 'delivered', {'conv': str(conv.id), 'ch': 'web'})

    resp = _cors(JsonResponse({
        'messages': [{'id': str(m.id), 'text': m.content,
                      'human': m.ai_model == livechat.HUMAN} for m in msgs],
        'handoff':  conv.is_human_handoff,
        'live':     livechat.human_is_live(conv),
        'cursor':   cursor.isoformat(),
    }), request)
    resp['Cache-Control'] = 'no-store'
    return resp


# ══════════════════════════════════════════════════════════════
#  VIEW: mgeni yuko kwenye ukurasa (wageni walio mtandaoni)
# ══════════════════════════════════════════════════════════════

@csrf_exempt
def web_seen(request, bot_id):
    """
    POST {visitor, url, title, ref, m} — kidirisha kinatuma mgeni
    anapofungua ukurasa na kila dakika ukurasa ukiwa wazi (`visitors.py`).

    Mgeni asiye na kitambulisho bado anapewa hapa, ili chat yake ya
    baadaye iwe ya mgeni yule yule kwenye ukurasa wa Visitors. `wake` ni
    kweli mmiliki akishamwandikia (amemsalimia), ili kidirisha kiulize.
    """
    if request.method == 'OPTIONS':
        return _cors(HttpResponse(status=204), request)
    if request.method != 'POST':
        return _cors(JsonResponse({'error': 'POST pekee'}, status=405), request)
    try:
        data = json.loads(request.body or b'{}')
        if not isinstance(data, dict):
            raise ValueError
    except (ValueError, TypeError):
        return _cors(JsonResponse({'error': 'JSON si sahihi'}, status=400), request)

    # Dashibodi ya mmiliki inaona mgeni huyu PAPO HAPO (pulse, RAM), kabla ya
    # database. Bot inayojulikana tu, ili anwani za uongo zisijaze kumbukumbu.
    from . import pulse
    sent = re.sub(r'[^a-zA-Z0-9]', '', str(data.get('visitor') or ''))
    if len(sent) >= 6 and pulse.known(bot_id):
        pulse.seen(bot_id, _customer_key(sent[:32]), visitors.clean_url(data.get('url')))

    try:
        bot = BotConfig.objects.get(id=bot_id)
    except (BotConfig.DoesNotExist, ValueError, Exception):
        return _cors(JsonResponse({'error': 'Bot haipo'}, status=404), request)

    from apps.turnstile import get_client_ip
    from .ratelimit import _hit
    ip = get_client_ip(request) or 'unknown'
    raw = _raw_visitor(data.get('visitor') or '')
    key = _customer_key(raw)
    pulse.seen(bot.id, key, visitors.clean_url(data.get('url')))
    # Wageni wengi wa mtandao mmoja wa simu wanashiriki IP moja: kikomo ni
    # kwa ajili ya kuandika database tu, si kuhesabu (hiyo iko juu, RAM).
    ok, _ = _hit(f'chat:web:seen:{bot.id}:{ip}', 90, 60)
    if not ok:
        return _cors(JsonResponse({'ok': False}, status=429), request)
    visitors.record(bot, key, data.get('url'), data.get('title'), data.get('ref'),
                    mobile=bool(data.get('m')))
    wake = Conversation.objects.filter(bot=bot, customer_phone=key,
                                       is_human_handoff=True).exists()
    resp = _cors(JsonResponse({'visitor': raw, 'wake': wake}), request)
    resp['Cache-Control'] = 'no-store'
    return resp


@csrf_exempt
def web_gone(request, bot_id):
    """
    sendBeacon ya `pagehide`: mgeni amefunga ukurasa. Inapunguza hesabu ya
    "online" ya dashibodi mara moja badala ya kusubiri dakika moja. RAM tu,
    hakuna database.
    """
    if request.method == 'OPTIONS':
        return _cors(HttpResponse(status=204), request)
    if request.method == 'POST':
        from . import pulse
        try:
            data = json.loads(request.body[:500] or b'{}')
            raw = re.sub(r'[^a-zA-Z0-9]', '', str(data.get('visitor') or ''))
        except (ValueError, TypeError, AttributeError):
            raw = ''
        if len(raw) >= 6 and pulse.known(bot_id):
            pulse.gone(bot_id, _customer_key(raw))
    return _cors(HttpResponse(status=204), request)


@csrf_exempt
def web_clear(request, bot_id):
    """
    POST {visitor} — mgeni amefuta chat upande wake. Kidirisha kinaanza
    chat mpya kwa kitambulisho kipya; hapa bot inarudi (kama ilikuwa
    imesimama kumsubiri mtu), mmiliki anaona mstari unaosema mgeni
    ameondoka, na mgeni wa zamani anaondoka kwenye orodha ya Visitors.
    Mazungumzo yenyewe yanabaki kwa mmiliki: anayafuta kwenye dashboard.
    """
    if request.method == 'OPTIONS':
        return _cors(HttpResponse(status=204), request)
    if request.method != 'POST':
        return _cors(JsonResponse({'ok': False}, status=405), request)
    try:
        bot = BotConfig.objects.get(id=bot_id)
    except (BotConfig.DoesNotExist, ValueError, Exception):
        return _cors(JsonResponse({'ok': False}, status=404), request)

    from apps.turnstile import get_client_ip
    from .ratelimit import _hit
    ok, _ = _hit(f'chat:web:clear:{bot.id}:{get_client_ip(request) or "unknown"}', 10, 3600)
    if not ok:
        return _cors(JsonResponse({'ok': False}, status=429), request)
    try:
        data = json.loads(request.body[:500] or b'{}')
    except (json.JSONDecodeError, ValueError):
        return _cors(JsonResponse({'ok': False}, status=400), request)
    raw = re.sub(r'[^a-zA-Z0-9]', '', str(data.get('visitor') or ''))
    if len(raw) < 6:
        return _cors(JsonResponse({'ok': False}, status=400), request)

    key = _customer_key(raw)
    conv = Conversation.objects.filter(bot=bot, customer_phone=key).first()
    if conv:
        conv.resume_bot()
        Message.objects.create(conversation=conv, role='system',
                               content='The visitor cleared this chat on their side and started a new one.')
    bot.web_visitors.filter(key=key).delete()
    from . import pulse
    pulse.gone(bot.id, key)
    return _cors(JsonResponse({'ok': True}), request)


# ══════════════════════════════════════════════════════════════
#  VIEW: mgeni anakadiria chat (👍 / 👎)
# ══════════════════════════════════════════════════════════════

@csrf_exempt
def web_rate(request, bot_id):
    """POST {visitor, rating: 'up'|'down'} — mara ya mwisho ndiyo inabaki."""
    if request.method == 'OPTIONS':
        return _cors(HttpResponse(status=204), request)
    if request.method != 'POST':
        return _cors(JsonResponse({'ok': False}, status=405), request)
    try:
        bot = BotConfig.objects.get(id=bot_id)
    except (BotConfig.DoesNotExist, ValueError, Exception):
        return _cors(JsonResponse({'ok': False}, status=404), request)

    from apps.turnstile import get_client_ip
    from .ratelimit import _hit
    ok, _ = _hit(f'chat:web:rate:{bot.id}:{get_client_ip(request) or "unknown"}', 10, 3600)
    if not ok:
        return _cors(JsonResponse({'ok': False}, status=429), request)

    try:
        data = json.loads(request.body or '{}')
    except (json.JSONDecodeError, ValueError):
        return _cors(JsonResponse({'ok': False}, status=400), request)
    rating = data.get('rating')
    raw = re.sub(r'[^a-zA-Z0-9]', '', str(data.get('visitor') or ''))
    if rating not in ('up', 'down') or len(raw) < 6:
        return _cors(JsonResponse({'ok': False}, status=400), request)

    conv = Conversation.objects.filter(bot=bot, customer_phone=_customer_key(raw)).first()
    if not conv or not conv.messages.filter(role='user').exists():
        return _cors(JsonResponse({'ok': False}, status=404), request)
    conv.rating = rating
    conv.rated_at = timezone.now()
    conv.save(update_fields=['rating', 'rated_at'])
    return _cors(JsonResponse({'ok': True}), request)


# ══════════════════════════════════════════════════════════════
#  VIEW: kiungo cha moja kwa moja cha chat (bila tovuti)
# ══════════════════════════════════════════════════════════════

def web_direct(request, bot_id):
    """
    `/chatbot/c/<bot_id>/` — ukurasa mzima wa chat. Mmiliki asiye na tovuti
    anaweza kuweka kiungo hiki kwenye Instagram, kadi ya biashara au SMS.
    Ni kidirisha kile kile, kinafunguka chenyewe na kujaza ukurasa.
    """
    from django.shortcuts import render
    from django.http import Http404
    try:
        bot = BotConfig.objects.get(id=bot_id)
    except (BotConfig.DoesNotExist, ValueError, Exception):
        raise Http404
    resp = render(request, 'chatbot/web_direct.html', {
        'bot': bot,
        'lang': ws.lang(bot),
        'color': ws.color(bot),
        'widget_src': f'/chatbot/widget/{bot.id}.js?direct=1&v={WIDGET_VERSION}',
    })
    resp['X-Robots-Tag'] = 'noindex'
    return resp


# ══════════════════════════════════════════════════════════════
#  VIEW: script ya widget (JS)
# ══════════════════════════════════════════════════════════════

def web_widget_js(request, bot_id):
    """
    Inarudisha JavaScript inayotengeneza kitufe kinachoelea + dirisha la
    chat kwenye tovuti ya mteja. `bot_id` na `origin` zimewekwa ndani
    wakati wa kutuma, na UI yote iko ndani ya Shadow DOM ili CSS ya
    tovuti ya mteja isiharibu mwonekano (na kinyume chake).
    """
    try:
        bot = BotConfig.objects.get(id=bot_id)
    except (BotConfig.DoesNotExist, ValueError, Exception):
        return HttpResponse('/* JamiiBot: bot haipo */',
                            content_type='application/javascript', status=404)

    origin = request.build_absolute_uri('/').rstrip('/')
    direct = request.GET.get('direct') == '1'
    is_open = ws.is_open(bot)
    if bot.widget_hide_offline and not is_open and not direct:
        # Nje ya saa za kazi, mmiliki amechagua kuficha kitufe kabisa.
        # Cache fupi ili kitufe kirudi mara saa za kazi zikianza.
        resp = HttpResponse('/* JamiiBot: nje ya saa za kazi */',
                            content_type='application/javascript; charset=utf-8')
        resp['Cache-Control'] = 'public, max-age=60'
        resp['Access-Control-Allow-Origin'] = '*'
        return resp

    from . import triggers
    color = ws.color(bot)
    cfg = {
        'botId':        str(bot.id),
        'origin':       origin,
        'endpoint':     f'{origin}/chatbot/web/{bot.id}/',
        'pollUrl':      f'{origin}/chatbot/web/{bot.id}/poll/',
        'rateUrl':      f'{origin}/chatbot/web/{bot.id}/rate/',
        'seenUrl':      f'{origin}/chatbot/web/{bot.id}/seen/',
        'goneUrl':      f'{origin}/chatbot/web/{bot.id}/gone/',
        'clearUrl':     f'{origin}/chatbot/web/{bot.id}/clear/',
        'triggers':     [] if direct else triggers.active(bot),
        'botName':      bot.bot_name or 'JamiiBot',
        'businessName': bot.business_name or '',
        'greeting':     _clean_greeting(bot.greeting_msg or 'Karibu! Nitakusaidiaje leo?'),
        'logo':         ws.icon_url(bot, origin),
        'brandUrl':     f'{origin}/bot/',
        'color':        color,
        'colorText':    ws.text_on(color),
        'position':     bot.widget_position if bot.widget_position in ws.POSITIONS else 'right',
        'style':        ws.style(bot),
        'lang':         ws.lang(bot),
        't':            ws.ui_text(bot),
        'offline':      not is_open,
        'hours':        ws.hours_label(bot),
        'rating':       bool(bot.widget_rating),
        'branding':     ws.show_branding(bot),
        'direct':       direct,
    }

    js = _WIDGET_JS.replace('__CONFIG__', json.dumps(cfg))
    # ETag: kivinjari kinauliza kila dakika "kuna jipya?" na seva inajibu
    # 304 (bila mwili) kama hakuna. Toleo jipya la kidirisha au mpangilio
    # mpya wa mmiliki unawafikia wageni ndani ya dakika moja (Des 21: simu
    # ya William ilibaki na toleo la zamani).
    etag = '"' + hashlib.sha1(js.encode('utf-8')).hexdigest()[:16] + '"'
    if etag in (request.META.get('HTTP_IF_NONE_MATCH') or ''):
        resp = HttpResponse(status=304)
    else:
        resp = HttpResponse(js, content_type='application/javascript; charset=utf-8')
    resp['ETag'] = etag
    resp['Cache-Control'] = 'public, max-age=60'
    resp['Access-Control-Allow-Origin'] = '*'
    return resp


# JavaScript ya widget. `__CONFIG__` inabadilishwa na JSON halisi.
# Kila kitu kiko ndani ya IIFE + Shadow DOM — hakuna kinachovuja kwenda
# tovuti ya mteja.
_WIDGET_JS = r"""
(function () {
  if (window.__jamiiBotLoaded) return;
  window.__jamiiBotLoaded = true;

  var CFG = __CONFIG__;
  var LS_KEY = 'jt_wc_' + CFG.botId;
  // Maandishi ya kidirisha kwa lugha aliyochagua mmiliki (Kiswahili chaguo-msingi)
  var T = CFG.t || {};
  function tx(k, dflt) { return T[k] || dflt; }
  var LS_RATED = 'jt_wc_rated_' + CFG.botId;

  var memVisitor = '';   // localStorage ikizuiwa (private mode), kitambulisho kinabaki hapa
  function getVisitor() {
    try { return localStorage.getItem(LS_KEY) || memVisitor; } catch (e) { return memVisitor; }
  }
  function setVisitor(v) {
    if (v) memVisitor = v;
    try { if (v) localStorage.setItem(LS_KEY, v); } catch (e) {}
  }
  function newVisitor() {
    var a = '', c = window.crypto || window.msCrypto;
    try { var b = new Uint8Array(8); c.getRandomValues(b); for (var i = 0; i < 8; i++) a += ('0' + b[i].toString(16)).slice(-2); }
    catch (e) { a = (Date.now().toString(16) + Math.random().toString(16).slice(2)).slice(0, 16); }
    return a;
  }
  // Alama: mgeni alikuwa anasubiri binadamu. Akirudi kwenye ukurasa,
  // tunauliza mara moja kama amejibiwa — hata kabla hajafungua dirisha.
  var LS_WAIT = 'jt_wc_wait_' + CFG.botId;
  function setWaiting(on) {
    try { if (on) localStorage.setItem(LS_WAIT, '1'); else localStorage.removeItem(LS_WAIT); } catch (e) {}
  }
  function wasWaiting() {
    try { return localStorage.getItem(LS_WAIT) === '1'; } catch (e) { return false; }
  }
  // Kipindi cha tab hii: salamu ya kiotomatiki inaonekana mara moja tu,
  // na "mgeni anayerudi" ni aliyekuja kabla ya kipindi hiki kuanza.
  function ssGet(k) { try { return sessionStorage.getItem(k + CFG.botId); } catch (e) { return null; } }
  function ssSet(k, v) { try { sessionStorage.setItem(k + CFG.botId, v); } catch (e) {} }
  var returning = ssGet('jt_wc_ret_');
  if (returning === null) {
    try { returning = localStorage.getItem('jt_wc_v_' + CFG.botId) ? '1' : '0'; } catch (e) { returning = '0'; }
    ssSet('jt_wc_ret_', returning);
  }
  returning = returning === '1';
  try { localStorage.setItem('jt_wc_v_' + CFG.botId, '1'); } catch (e) {}

  // ── Shadow host ────────────────────────────────────────────
  var host = document.createElement('div');
  host.id = 'jamiibot-widget';
  host.style.all = 'initial';
  document.body.appendChild(host);
  var root = host.attachShadow ? host.attachShadow({ mode: 'open' }) : host;

  var style = document.createElement('style');
  style.textContent = CSS();
  root.appendChild(style);

  var wrap = document.createElement('div');
  wrap.className = 'jt-wrap' + (CFG.position === 'left' ? ' jt-left' : '') + (CFG.direct ? ' jt-direct' : '');
  wrap.innerHTML = HTML();
  root.appendChild(wrap);

  // ── Vipengele ──────────────────────────────────────────────
  var launcher = root.querySelector('.jt-launcher');
  var panel    = root.querySelector('.jt-panel');
  var closeBtn = root.querySelector('.jt-close');
  var clearBtn = root.querySelector('.jt-clear');
  var confirmBar = root.querySelector('.jt-confirm');
  var body     = root.querySelector('.jt-body');
  var form     = root.querySelector('.jt-form');
  var input    = root.querySelector('.jt-input');
  var sendBtn  = root.querySelector('.jt-send');
  var badge    = root.querySelector('.jt-badge');
  var statusTx = root.querySelector('.jt-status-tx');
  var dot      = root.querySelector('.jt-dot');
  var rateBar  = root.querySelector('.jt-rate');
  var teaser   = root.querySelector('.jt-teaser');
  var teaserTx = root.querySelector('.jt-teaser-tx');
  var teaserWho = root.querySelector('.jt-teaser-who');
  var teaserAv  = root.querySelector('.jt-teaser-av');

  var opened = false, inited = false, busy = false, unread = 0, sentCount = 0;
  // Chat ya moja kwa moja: jibu la binadamu linafika kwa kuuliza server
  var cursor = '', handoff = false, live = false, seen = {}, pollTimer = null, polling = false;
  var vv = window.visualViewport;
  // Dashibodi ya mmiliki inaondoa kidirisha hiki na kupakia kipya baada ya
  // kubadilisha logo au muundo (Des 21: kidirisha cha majaribio kilibaki cha zamani).
  var stopped = false, beatTimer = null;
  window.__jamiiBotStop = function () {
    stopped = true;
    if (pollTimer) { clearTimeout(pollTimer); pollTimer = null; }
    if (beatTimer) { clearInterval(beatTimer); beatTimer = null; }
    try { host.parentNode.removeChild(host); } catch (e) {}
    if (opened) document.documentElement.style.overflow = '';
    window.__jamiiBotLoaded = false;
    window.__jamiiBotStop = null;
  };
  // Salamu ya kiotomatiki iliyobonyezwa: inatumwa server iwe ujumbe wa kwanza
  var pendingTrigger = '';

  launcher.addEventListener('click', function () { toggle(true); });

  // ── Mgeni anafuta chat yake ────────────────────────────────
  // Skrini inasafishwa na chat mpya inaanza kwa kitambulisho kipya, ili
  // bot isikumbuke mazungumzo ya zamani. Mmiliki anabaki na nakala yake.
  clearBtn.addEventListener('click', function () { confirmBar.hidden = !confirmBar.hidden; });
  root.querySelector('.jt-c-no').addEventListener('click', function () { confirmBar.hidden = true; });
  root.querySelector('.jt-c-yes').addEventListener('click', function () {
    confirmBar.hidden = true;
    var old = getVisitor();
    if (old) {
      try {
        fetch(CFG.clearUrl, { method: 'POST', headers: { 'Content-Type': 'application/json' },
                              body: JSON.stringify({ visitor: old }), keepalive: true }).catch(function () {});
      } catch (e) {}
    }
    if (pollTimer) { clearTimeout(pollTimer); pollTimer = null; }
    body.innerHTML = '';
    seen = {}; cursor = ''; lastKind = ''; joined = false; sentCount = 0;
    handoff = false; live = false; setWaiting(false); setState({ handoff: false, live: false });
    rateBar.hidden = true;
    setVisitor(newVisitor());
    inited = true;
    initChat();
  });
  closeBtn.addEventListener('click', function () { toggle(false); });

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var t = (input.value || '').trim();
    if (!t || busy) return;
    input.value = '';
    autoGrow();
    addBubble(t, 'out');
    sentCount++;
    send(t);
  });

  input.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      form.dispatchEvent(new Event('submit', { cancelable: true }));
    }
  });
  input.addEventListener('input', autoGrow);
  input.addEventListener('focus', function(){ setTimeout(scroll, 300); });

  // ── Keyboard-aware sizing ──────────────────────────────────
  // Simu ikifungua keyboard, `visualViewport` inapungua. Tunaweka
  // urefu wa dirisha uwe sawa na sehemu inayoonekana, ili input
  // ibaki juu ya keyboard na maandishi yasijifiche.
  function isMobile(){ return window.innerWidth <= 480; }
  function fit(){
    if (!panel.classList.contains('open')) return;
    if (isMobile() && vv){
      panel.style.height = Math.round(vv.height) + 'px';
      panel.style.top    = Math.round(vv.offsetTop) + 'px';
      panel.style.bottom = 'auto';
      scroll();
    } else {
      panel.style.height = ''; panel.style.top = ''; panel.style.bottom = '';
    }
  }
  if (vv){ vv.addEventListener('resize', fit); vv.addEventListener('scroll', fit); }
  window.addEventListener('resize', fit);
  window.addEventListener('orientationchange', function(){ setTimeout(fit, 250); });

  function toggle(show) {
    opened = show;
    if (show) { hideTeaser(); ssSet('jt_wc_open_', '1'); }
    panel.classList.toggle('open', show);
    launcher.classList.toggle('hidden', show);
    if (isMobile()) document.documentElement.style.overflow = show ? 'hidden' : '';
    fit();
    if (show) {
      unread = 0; badge.style.display = 'none';
      if (!inited) { inited = true; initChat(); }
      setTimeout(function () { input.focus(); }, 300);
    }
    schedulePoll();
  }

  // ── Kufungua: salamu inatoka server MARA MOJA ──────────────
  function initChat() {
    var typing = showTyping();
    fetch(CFG.endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ visitor: getVisitor(), trigger: pendingTrigger })
    })
    .then(function (r) { return r.json(); })
    .then(function (d) {
      typing.remove();
      pendingTrigger = '';
      if (d.visitor) setVisitor(d.visitor);
      if (d.cursor && !cursor) cursor = d.cursor;
      setState(d);
      quietIn = true;
      renderSequential(d.replies || [CFG.greeting], 0, function () { quietIn = false; schedulePoll(0); });
    })
    .catch(function () {
      typing.remove();
      if (CFG.greeting) addBubble(CFG.greeting, 'in');
    });
  }

  // ── Mawasiliano na server ──────────────────────────────────
  function send(text) {
    busy = true; sendBtn.disabled = true;
    var typing = showTyping();
    fetch(CFG.endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: text, visitor: getVisitor() })
    })
    .then(function (r) { if (r.ok) ding('out'); return r.json(); })
    .then(function (d) {
      typing.remove();
      lastIn = Date.now() - 1200;   // mlio wa jibu usigongane na wa 'umefika'
      if (d.visitor) setVisitor(d.visitor);
      // Ujumbe wa nje ya saa za kazi umerudi hapa; poll isiurudie
      if (d.cursor) cursor = d.cursor;
      var reps = d.replies || [];
      setState(d);
      renderSequential(reps, 0, function () {
        if (d.handoff && !d.live && d.call_number) addCall(d.call_number);
        maybeAskRating();
      });
    })
    .catch(function () {
      typing.remove();
      addBubble(tx('net_error', 'Samahani, mtandao umekwama. Tafadhali jaribu tena.'), 'in');
    })
    .finally(function () {
      busy = false; sendBtn.disabled = false;
      if (opened) input.focus();
    });
  }

  // ── Chat ya moja kwa moja ──────────────────────────────────
  // Majibu ya mmiliki hayaji kwenye response ya ujumbe wa mgeni —
  // yanaandikwa baadaye, kwenye dashboard au WhatsApp yake. Kwa hiyo
  // kidirisha kinauliza: haraka mgeni akisubiri binadamu na dirisha
  // liko wazi, polepole vinginevyo, na hakiulizi kabisa kama hakuna
  // anayesubiri na dirisha limefungwa.
  function setState(d) {
    if (typeof d.handoff === 'boolean') handoff = d.handoff;
    if (typeof d.live === 'boolean') live = d.live;
    setWaiting(handoff);
    statusTx.textContent = live ? tx('live', 'Mtoa huduma yuko hapa')
                         : handoff ? tx('waiting', 'Unasubiri mtoa huduma…')
                         : CFG.offline ? tx('offline', 'Tuko nje ya saa za kazi')
                         : (CFG.businessName || tx('online', 'Mtandaoni'));
    dot.classList.toggle('off', !!CFG.offline && !live);
  }

  // ── Ukadiriaji (👍 / 👎) ────────────────────────────────────
  // Unaonekana mara moja, baada ya mgeni kutuma jumbe 2 na kupata jibu.
  function rated() { try { return !!localStorage.getItem(LS_RATED); } catch (e) { return false; } }
  function maybeAskRating() {
    if (!CFG.rating || rated() || sentCount < 2 || !rateBar.hidden) return;
    rateBar.hidden = false; scroll();
  }
  rateBar.addEventListener('click', function (e) {
    var b = e.target.closest('[data-rate]');
    if (!b) return;
    try { localStorage.setItem(LS_RATED, b.getAttribute('data-rate')); } catch (x) {}
    rateBar.innerHTML = '<span class="jt-rate-q">' + esc(tx('rate_thanks', 'Asante kwa maoni yako!')) + '</span>';
    fetch(CFG.rateUrl, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ visitor: getVisitor(), rating: b.getAttribute('data-rate') })
    }).catch(function () {});
    setTimeout(function () { rateBar.hidden = true; }, 2500);
  });

  function pollDelay() {
    var ms = opened ? (handoff ? 4000 : 15000) : (handoff ? 20000 : 0);
    if (ms && document.hidden) ms = Math.max(ms, 30000);
    return ms;
  }

  function schedulePoll(ms) {
    if (pollTimer) { clearTimeout(pollTimer); pollTimer = null; }
    if (stopped || !getVisitor()) return;
    var wait = typeof ms === 'number' ? ms : pollDelay();
    if (!wait && ms !== 0) return;
    pollTimer = setTimeout(poll, wait);
  }

  function poll() {
    pollTimer = null;
    if (polling || !getVisitor()) return;
    polling = true;
    var url = CFG.pollUrl + '?visitor=' + encodeURIComponent(getVisitor())
            + (cursor ? '&after=' + encodeURIComponent(cursor) : '');
    fetch(url, { cache: 'no-store' })
    .then(function (r) { return r.json(); })
    .then(function (d) {
      if (d.cursor) cursor = d.cursor;
      setState(d);
      (d.messages || []).forEach(function (m) {
        if (seen[m.id]) return;
        seen[m.id] = 1;
        addBubble(m.text, 'in', m.human);
        if (!opened && m.human) showTeaser(m.text, true);
      });
    })
    .catch(function () {})
    .finally(function () { polling = false; schedulePoll(); });
  }

  document.addEventListener('visibilitychange', function () {
    if (!document.hidden && (opened || handoff)) schedulePoll(0);
  });
  if (getVisitor() && wasWaiting()) { handoff = true; schedulePoll(1500); }
  // Kiungo cha moja kwa moja (/chatbot/c/<id>/): chat inafunguka yenyewe
  if (CFG.direct) setTimeout(function () { toggle(true); }, 0);

  // ── Salamu juu ya kitufe (ya kiotomatiki au ya mmiliki) ─────
  function showTeaser(text, human) {
    if (opened || CFG.direct) return;
    teaserWho.textContent = human ? teamName() : CFG.botName;
    teaserAv.className = 'jt-teaser-av' + (human ? ' team' : '');
    teaserAv.innerHTML = human ? esc(initials(teamName())) : '<img src="' + esc(CFG.logo) + '" alt="">';
    teaserTx.textContent = text.length > 160 ? text.slice(0, 157) + '…' : text;
    teaser.hidden = false;
    if (!human) return;
    unread = Math.max(unread, 1); badge.textContent = unread; badge.style.display = 'flex';
  }
  function hideTeaser() { teaser.hidden = true; }
  teaser.addEventListener('click', function (e) {
    if (e.target.closest('.jt-teaser-x')) { hideTeaser(); ssSet('jt_wc_trig_', '1'); return; }
    hideTeaser(); toggle(true);
  });
  teaser.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && !e.target.closest('.jt-teaser-x')) { hideTeaser(); toggle(true); }
  });

  function pickTrigger() {
    var href = String(location.href).toLowerCase(), list = CFG.triggers || [];
    for (var i = 0; i < list.length; i++) {
      var t = list[i];
      if (t.url && href.indexOf(String(t.url).toLowerCase()) < 0) continue;
      if (t.who === 'new' && returning) continue;
      if (t.who === 'returning' && !returning) continue;
      return t;
    }
    return null;
  }
  (function () {
    if (CFG.direct || ssGet('jt_wc_trig_') || ssGet('jt_wc_open_') || wasWaiting()) return;
    var t = pickTrigger();
    if (!t) return;
    setTimeout(function () {
      if (opened || inited || handoff || ssGet('jt_wc_trig_')) return;
      ssSet('jt_wc_trig_', '1');
      pendingTrigger = t.text;
      showTeaser(t.text, false);
    }, (t.delay || 0) * 1000 + 600);
  })();

  // ── Mgeni yuko hapa (ukurasa wa Visitors kwa mmiliki) ───────
  // Ishara moja ukurasa ukifunguka, kisha kila dakika ukiwa wazi mbele
  // ya mgeni. Inasimama baada ya saa 3 kwenye ukurasa mmoja.
  var beats = 0;
  function beat() {
    if (stopped || document.hidden || beats >= 180 || !CFG.seenUrl) return;
    beats++;
    // Mgeni mpya anapewa kitambulisho hapa hapa: seva inamhesabu "online"
    // mara moja (kwenye RAM), kabla ya kusoma database.
    if (!getVisitor()) setVisitor(newVisitor());
    fetch(CFG.seenUrl, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ visitor: getVisitor(), url: String(location.href), title: document.title || '',
                             ref: document.referrer || '', m: isMobile() })
    })
    .then(function (r) { return r.json(); })
    .then(function (d) {
      if (d.visitor && !getVisitor()) setVisitor(d.visitor);
      // Mmiliki amemwandikia mgeni: uliza sasa (jibu linaonekana juu ya kitufe)
      if (d.wake && !handoff) { handoff = true; setWaiting(true); schedulePoll(0); }
    })
    .catch(function () {});
  }
  beat();
  beatTimer = setInterval(beat, 60000);
  document.addEventListener('visibilitychange', function () { if (!document.hidden) beat(); });
  // Mgeni akifunga ukurasa, dashibodi ya mmiliki inaona papo hapo
  window.addEventListener('pagehide', function () {
    var v = getVisitor();
    if (stopped || !v || !CFG.goneUrl || !navigator.sendBeacon) return;
    try { navigator.sendBeacon(CFG.goneUrl, new Blob([JSON.stringify({ visitor: v })], { type: 'text/plain' })); } catch (e) {}
  });

  // Tuma majibu moja baada ya jingine, kila moja na "typing" fupi —
  // inaonekana kama binadamu anaandika, kama WhatsApp.
  function renderSequential(list, i, done) {
    if (i >= list.length) { if (done) done(); return; }
    var t = showTyping();
    var delay = Math.min(900, 300 + list[i].length * 12);
    setTimeout(function () {
      t.remove();
      addBubble(list[i], 'in');
      renderSequential(list, i + 1, done);
    }, delay);
  }

  // ── Mlio (William, Des 21 2026): anayepokea anasikia mlio, na aliyetuma
  // anasikia mlio mdogo ujumbe wake ukishafika. Kivinjari kinaruhusu sauti
  // baada ya mgeni kugusa kidirisha tu, kwa hiyo AudioContext inaundwa hapo.
  var actx = null, lastIn = 0, quietIn = false;
  function unlockSound() {
    try {
      if (!actx) { var C = window.AudioContext || window.webkitAudioContext; if (C) actx = new C(); }
      if (actx && actx.state === 'suspended') actx.resume();
    } catch (e) {}
  }
  function ding(kind) {
    if (!actx || actx.state !== 'running') return;
    try {
      var t = actx.currentTime, notes = kind === 'out' ? [660, 990] : [880, 1320];
      notes.forEach(function (f, i) {
        var o = actx.createOscillator(), g = actx.createGain(), at = t + i * (kind === 'out' ? .07 : .12);
        o.type = 'sine'; o.frequency.value = f;
        g.gain.setValueAtTime(0.0001, at);
        g.gain.exponentialRampToValueAtTime(kind === 'out' ? 0.09 : 0.16, at + .02);
        g.gain.exponentialRampToValueAtTime(0.0001, at + (kind === 'out' ? .18 : .35));
        o.connect(g); g.connect(actx.destination); o.start(at); o.stop(at + .4);
      });
    } catch (e) {}
  }
  root.addEventListener('pointerdown', unlockSound, { passive: true });
  root.addEventListener('keydown', unlockSound);

  // ── UI helpers ─────────────────────────────────────────────
  // Ujumbe mfululizo wa mtu mmoja unakaa pamoja: jina juu ya wa kwanza tu,
  // na mstari mdogo unaonyesha mtoa huduma alipoingia kwenye mazungumzo.
  var lastKind = '', joined = false;
  function addNote(text) {
    var n = document.createElement('div');
    n.className = 'jt-note';
    n.innerHTML = '<span>' + esc(text) + '</span>';
    body.appendChild(n);
    lastKind = '';
  }
  function addBubble(text, dir, human) {
    var kind = dir === 'out' ? 'out' : (human ? 'team' : 'bot');
    if (kind === 'team' && !joined) {
      joined = true;
      addNote(teamName() + ' ' + tx('joined', 'amejiunga na mazungumzo'));
    }
    var first = kind !== lastKind;
    lastKind = kind;
    var b = document.createElement('div');
    b.className = 'jt-msg ' + dir + (human ? ' human' : '') + (first ? ' first' : ' next');
    // Picha ya bidhaa: "[[img:https://...]]\nmaelezo" (WebHandler.send_image)
    var img = '', m = /^\[\[img:(https:\/\/[^\]\s"'<>]+)\]\]\n?/.exec(text);
    if (m) { img = '<img class="jt-pic" src="' + esc(m[1]) + '" alt="" loading="lazy">'; text = text.slice(m[0].length); }
    var who = '', av = '';
    if (dir === 'in') {
      if (first) who = '<span class="jt-who ' + kind + '">' + esc(kind === 'team' ? teamName() : (CFG.botName || 'JamiiBot')) + '</span>';
      // Picha ndogo ya anayeongea (inaonekana kwenye muundo wa Clean na Royal)
      av = !first ? '<span class="jt-av gap"></span>'
         : kind === 'team' ? '<span class="jt-av team">' + esc(initials(teamName())) + '</span>'
         : '<span class="jt-av bot"><img src="' + esc(CFG.logo) + '" alt=""></span>';
    }
    b.innerHTML = av + '<div class="jt-bubble">' + who + img + fmt(text) + '<span class="jt-time">' + now() + '</span></div>';
    body.appendChild(b);
    scroll();
    if (dir === 'in' && !opened) {
      unread++; badge.textContent = unread; badge.style.display = 'flex';
    }
    if (dir === 'in' && !quietIn && Date.now() - lastIn > 1500) { lastIn = Date.now(); ding('in'); }
  }

  function teamName() { return CFG.businessName || tx('team', 'Timu yetu'); }
  function initials(n) {
    var w = String(n || '').trim().split(/\s+/);
    return ((w[0] || 'T').charAt(0) + (w[1] ? w[1].charAt(0) : '')).toUpperCase();
  }

  function addCall(number) {
    var tel = number.replace(/[^\d+]/g, '');
    var b = document.createElement('div');
    b.className = 'jt-msg in first';
    lastKind = '';
    b.innerHTML = '<a class="jt-callbtn" href="tel:' + tel + '">📞 ' + esc(tx('call', 'Piga simu')) + ' ' + esc(number) + '</a>';
    body.appendChild(b);
    scroll();
  }

  function showTyping() {
    var t = document.createElement('div');
    t.className = 'jt-msg in first';
    t.innerHTML = '<div class="jt-bubble jt-typing"><span></span><span></span><span></span></div>';
    body.appendChild(t); scroll();
    return t;
  }

  function fmt(text) {
    // *bold* na _italic_ za WhatsApp + linebreaks + links salama
    var s = esc(text);
    s = s.replace(/\*\*(.+?)\*\*/g, '<b>$1</b>');   // **x** (kinga)
    s = s.replace(/\*(.+?)\*/g, '<b>$1</b>');
    s = s.replace(/_(.+?)_/g, '<i>$1</i>');
    s = s.replace(/(https?:\/\/[^\s]+)/g, '<a href="$1" target="_blank" rel="noopener">$1</a>');
    s = s.replace(/\n/g, '<br>');
    return s;
  }
  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function now() {
    var d = new Date();
    return ('0' + d.getHours()).slice(-2) + ':' + ('0' + d.getMinutes()).slice(-2);
  }
  function scroll() { body.scrollTop = body.scrollHeight; }
  function autoGrow() {
    input.style.height = 'auto';
    input.style.height = Math.min(96, input.scrollHeight) + 'px';
  }

  // ── HTML + CSS ─────────────────────────────────────────────
  function HTML() {
    var sub = CFG.offline ? tx('offline', 'Tuko nje ya saa za kazi')
            : (CFG.businessName ? CFG.businessName : tx('online', 'Mtandaoni'));
    var hours = CFG.offline && CFG.hours
      ? '<div class="jt-hours">' + esc(tx('hours', 'Saa za kazi')) + ': ' + esc(CFG.hours) + '</div>' : '';
    var brand = CFG.branding === false ? ''
      : '<a class="jt-brand" href="' + esc(CFG.brandUrl) + '" target="_blank" rel="noopener">'
        + esc(tx('powered', 'Inaendeshwa na')) + ' <b>JamiiBot</b></a>';
    return ''
      + '<button class="jt-launcher" aria-label="' + esc(tx('open', 'Fungua chat')) + '">'
      +   '<img class="jt-logo" src="' + esc(CFG.logo) + '" alt="' + esc(CFG.botName) + '">'
      +   '<span class="jt-badge"></span>'
      + '</button>'
      + '<div class="jt-teaser" hidden role="button" tabindex="0">'
      +   '<button type="button" class="jt-teaser-x" aria-label="' + esc(tx('close', 'Funga')) + '">&#10005;</button>'
      +   '<span class="jt-teaser-av"></span>'
      +   '<span class="jt-teaser-body"><span class="jt-teaser-who"></span><span class="jt-teaser-tx"></span>'
      +     '<span class="jt-teaser-go">' + esc(tx('reply', 'Jibu')) + ' &#8250;</span></span>'
      + '</div>'
      + '<div class="jt-panel" role="dialog" aria-label="Chat">'
      +   '<div class="jt-head">'
      +     '<div class="jt-avatar"><img class="jt-logo" src="' + esc(CFG.logo) + '" alt=""></div>'
      +     '<div class="jt-head-txt">'
      +       '<div class="jt-title">' + esc(CFG.botName) + '</div>'
      +       '<div class="jt-status"><span class="jt-dot"></span><span class="jt-status-tx">' + esc(sub) + '</span></div>'
      +     '</div>'
      +     '<button type="button" class="jt-clear" title="' + esc(tx('clear', 'Futa chat')) + '" aria-label="' + esc(tx('clear', 'Futa chat')) + '">' + ICON_TRASH() + '</button>'
      +     '<button class="jt-close" aria-label="' + esc(tx('close', 'Funga')) + '">&#10005;</button>'
      +   '</div>'
      +   '<div class="jt-confirm" hidden role="alertdialog"><span>' + esc(tx('clear_q', 'Futa mazungumzo haya na uanze upya?')) + '</span>'
      +     '<button type="button" class="jt-c-no">' + esc(tx('clear_no', 'Hapana')) + '</button>'
      +     '<button type="button" class="jt-c-yes">' + esc(tx('clear_yes', 'Futa')) + '</button></div>'
      +   hours
      +   '<div class="jt-body"></div>'
      +   '<div class="jt-rate" hidden><span class="jt-rate-q">' + esc(tx('rate_q', 'Je, mazungumzo haya yamekusaidia?')) + '</span>'
      +     '<button type="button" data-rate="up" aria-label="Ndiyo">&#128077;</button>'
      +     '<button type="button" data-rate="down" aria-label="Hapana">&#128078;</button></div>'
      +   '<form class="jt-form">'
      +     '<textarea class="jt-input" rows="1" placeholder="' + esc(tx('placeholder', 'Andika ujumbe...')) + '"></textarea>'
      +     '<button type="submit" class="jt-send" aria-label="' + esc(tx('send', 'Tuma')) + '">' + ICON_SEND() + '</button>'
      +   '</form>'
      +   brand
      + '</div>';
  }

  function ICON_TRASH() {
    return '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
      + '<path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6M10 11v6M14 11v6"/></svg>';
  }

  function ICON_SEND() {
    return '<svg viewBox="0 0 24 24" width="22" height="22" fill="currentColor"><path d="M2 21l21-9L2 3v7l15 2-15 2z"/></svg>';
  }

  function CSS() {
    return ''
    + '*{box-sizing:border-box;margin:0;padding:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}'
    + '.jt-wrap{position:fixed;bottom:20px;right:20px;z-index:2147483000}'
    // launcher
    + '.jt-launcher{position:fixed;bottom:20px;right:20px;width:62px;height:62px;border:none;border-radius:50%;'
    +   'background:#fff;color:#fff;cursor:pointer;box-shadow:0 6px 20px rgba(0,0,0,.4);padding:0;overflow:hidden;'
    +   'display:flex;align-items:center;justify-content:center;transition:transform .18s,box-shadow .18s;animation:jt-pop .4s ease}'
    + '.jt-launcher:hover{transform:scale(1.08);box-shadow:0 8px 26px rgba(0,0,0,.5)}'
    + '.jt-launcher:active{transform:scale(.94)}'
    + '.jt-launcher.hidden{display:none}'
    + '.jt-logo{width:100%;height:100%;object-fit:cover;display:block}'
    + '.jt-badge{position:absolute;top:-2px;right:-2px;min-width:20px;height:20px;padding:0 5px;border-radius:10px;'
    +   'background:#ff3b30;color:#fff;font-size:12px;font-weight:700;display:none;align-items:center;justify-content:center}'
    // panel — WhatsApp DARK, flexible column
    + '.jt-panel{position:fixed;bottom:20px;right:20px;width:380px;max-width:calc(100vw - 32px);'
    +   'height:620px;max-height:calc(100vh - 40px);max-height:calc(100dvh - 40px);'
    +   'background:#0B141A;border-radius:16px;overflow:hidden;display:flex;flex-direction:column;'
    +   'box-shadow:0 12px 44px rgba(0,0,0,.55);opacity:0;transform:translateY(24px) scale(.96);pointer-events:none;'
    +   'transition:opacity .22s,transform .22s;transform-origin:bottom right}'
    + '.jt-panel.open{opacity:1;transform:translateY(0) scale(1);pointer-events:auto}'
    // header
    + '.jt-head{background:#202C33;color:#E9EDEF;padding:11px 14px;display:flex;align-items:center;gap:10px;flex:0 0 auto}'
    + '.jt-avatar{width:40px;height:40px;border-radius:50%;background:#fff;overflow:hidden;flex:0 0 auto}'
    + '.jt-head-txt{flex:1;min-width:0}'
    + '.jt-title{font-weight:600;font-size:16px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}'
    + '.jt-status{font-size:12px;color:#8696A0;display:flex;align-items:center;gap:5px}'
    + '.jt-dot{width:8px;height:8px;border-radius:50%;background:#00A884;display:inline-block}'
    + '.jt-close{background:none;border:none;color:#AEBAC1;font-size:17px;cursor:pointer;padding:6px;border-radius:8px}'
    + '.jt-close:hover{color:#E9EDEF;background:rgba(255,255,255,.08)}'
    + '.jt-clear{background:none;border:none;color:inherit;opacity:.75;cursor:pointer;padding:6px;border-radius:8px;display:flex}'
    + '.jt-clear:hover{opacity:1;background:rgba(0,0,0,.12)}'
    + '.jt-confirm{display:flex;align-items:center;gap:8px;padding:9px 12px;background:#2A1B1B;color:#F5D6D6;font-size:13px;flex:0 0 auto}'
    + '.jt-confirm[hidden]{display:none}'
    + '.jt-confirm span{flex:1}'
    + '.jt-confirm button{border:none;border-radius:16px;padding:6px 13px;font-size:13px;font-weight:600;cursor:pointer}'
    + '.jt-c-no{background:rgba(255,255,255,.12);color:inherit}.jt-c-yes{background:#E5484D;color:#fff}'
    // body — dark
    + '.jt-body{flex:1 1 auto;min-height:0;overflow-y:auto;-webkit-overflow-scrolling:touch;padding:14px 12px;'
    +   'display:flex;flex-direction:column;gap:2px;background:#0B141A;'
    +   'background-image:radial-gradient(rgba(255,255,255,.02) 1px,transparent 1px);background-size:26px 26px}'
    + '.jt-msg{display:flex;max-width:82%}'
    + '.jt-msg.in{align-self:flex-start}'
    + '.jt-msg.out{align-self:flex-end}'
    + '.jt-msg.first{margin-top:6px}'
    + '.jt-note{align-self:center;text-align:center;margin:10px 0 2px}'
    + '.jt-note span{display:inline-block;background:#182229;color:#AEBAC1;font-size:11.5px;padding:4px 12px;border-radius:9px}'
    + '.jt-pic{display:block;width:100%;max-width:240px;border-radius:6px;margin:-2px 0 6px;background:#111B21}'
    + '.jt-bubble{position:relative;padding:7px 10px 8px;border-radius:9px;font-size:14.5px;line-height:1.42;color:#E9EDEF;'
    +   'box-shadow:0 1px 1px rgba(0,0,0,.25);word-wrap:break-word;overflow-wrap:anywhere;white-space:pre-wrap;animation:jt-in .18s ease}'
    + '.jt-msg.in .jt-bubble{background:#202C33}'
    + '.jt-msg.out .jt-bubble{background:#005C4B}'
    + '.jt-msg.in.first .jt-bubble{border-top-left-radius:2px}'
    + '.jt-msg.out.first .jt-bubble{border-top-right-radius:2px}'
    + '.jt-bubble a{color:#53BDEB}'
    + '.jt-who{display:block;font-size:12px;font-weight:700;color:#53BDEB;margin-bottom:2px}'
    + '.jt-who.bot{color:#06CF9C}'
    + '.jt-av{display:none;width:28px;height:28px;border-radius:50%;flex:0 0 auto;align-self:flex-end;overflow:hidden;'
    +   'align-items:center;justify-content:center;font-size:11px;font-weight:800;background:#fff}'
    + '.jt-av img{width:100%;height:100%;object-fit:cover;display:block}'
    + '.jt-av.gap{visibility:hidden}'
    // Saa inakaa mwisho wa mstari wa mwisho (kama WhatsApp), si chini peke yake
    + '.jt-time{float:right;margin:7px 0 -4px 10px;font-size:10.5px;line-height:1;color:#8696A0;white-space:nowrap}'
    + '.jt-msg.out .jt-time{color:rgba(233,237,239,.65)}'
    // typing
    + '.jt-typing{padding:12px 14px;display:flex;gap:4px;align-items:center}'
    + '.jt-typing span{width:7px;height:7px;border-radius:50%;background:#8696A0;display:inline-block;animation:jt-blink 1.2s infinite}'
    + '.jt-typing span:nth-child(2){animation-delay:.2s}.jt-typing span:nth-child(3){animation-delay:.4s}'
    // call button
    + '.jt-callbtn{display:inline-flex;align-items:center;gap:8px;background:#00A884;color:#04120E;text-decoration:none;'
    +   'padding:11px 16px;border-radius:24px;font-weight:700;font-size:14px;box-shadow:0 2px 8px rgba(0,0,0,.35)}'
    + '.jt-callbtn:active{transform:scale(.96)}'
    // form
    + '.jt-form{display:flex;align-items:flex-end;gap:8px;padding:9px 10px;background:#1F2C34;flex:0 0 auto}'
    + '.jt-input{flex:1;resize:none;border:none;outline:none;background:#2A3942;color:#E9EDEF;border-radius:22px;'
    +   'padding:11px 16px;font-size:14.5px;max-height:96px;line-height:1.4}'
    + '.jt-input::placeholder{color:#8696A0}'
    + '.jt-send{width:46px;height:46px;flex:0 0 auto;border:none;border-radius:50%;background:#00A884;color:#04120E;'
    +   'cursor:pointer;display:flex;align-items:center;justify-content:center;transition:transform .15s,background .15s}'
    + '.jt-send:hover{background:#06cf9c}.jt-send:active{transform:scale(.9)}'
    + '.jt-send:disabled{opacity:.5;cursor:default}'
    + '.jt-brand{display:block;text-align:center;font-size:11px;color:#667781;padding:6px;background:#111B21;'
    +   'text-decoration:none;cursor:pointer;transition:color .15s;flex:0 0 auto}'
    + '.jt-brand:hover{color:#E9EDEF}'
    + '.jt-brand b{color:#00A884}'
    // animations
    + '@keyframes jt-pop{from{transform:scale(0)}to{transform:scale(1)}}'
    + '@keyframes jt-in{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:translateY(0)}}'
    + '@keyframes jt-blink{0%,60%,100%{opacity:.3}30%{opacity:1}}'
    // mobile: full screen, keyboard-flexible (JS sets exact height via visualViewport)
    + '@media(max-width:480px){.jt-panel{width:100vw;max-width:100vw;left:0;right:0;top:0;bottom:0;'
    +   'height:100vh;height:100dvh;max-height:none;border-radius:0}'
    +   '.jt-launcher{bottom:16px;right:16px}}'
    + THEME() + STYLE();
  }

  // Muundo wa kidirisha aliochagua mmiliki: classic (WhatsApp, giza),
  // clean (nyeupe) au royal (bluu ya giza na dhahabu). Classic ni CSS ya msingi.
  function STYLE() {
    var c = /^#[0-9a-fA-F]{6}$/.test(CFG.color || '') ? CFG.color : '#00A884';
    var ct = CFG.colorText === '#FFFFFF' ? '#FFFFFF' : '#0B141A';
    if (CFG.style === 'clean') return ''
      + '.jt-panel{background:#F4F6FA;box-shadow:0 12px 44px rgba(16,24,40,.22)}'
      + '.jt-head{background:#fff;color:#111B21;border-bottom:1px solid #E7EBF0}'
      + '.jt-status,.jt-close{color:#5B6B77}.jt-close:hover{color:#111B21;background:#F0F2F5}'
      + '.jt-dot{background:#16C784;box-shadow:none}'
      + '.jt-avatar{box-shadow:0 0 0 2px ' + c + '}'
      + '.jt-body{background:#F4F6FA;background-image:none;gap:3px;padding:14px 12px 12px 10px}'
      + '.jt-msg{align-items:flex-end;gap:6px;max-width:86%}'
      + '.jt-av{display:flex}.jt-av.team{background:' + c + ';color:' + ct + '}.jt-av.bot{background:#fff;box-shadow:0 1px 2px rgba(16,24,40,.12)}'
      + '.jt-bubble{border-radius:18px;padding:9px 13px;color:#1A2A33;box-shadow:none}'
      + '.jt-msg.in .jt-bubble{background:#fff;box-shadow:0 1px 2px rgba(16,24,40,.08)}'
      + '.jt-msg.out .jt-bubble{background:' + c + ';color:' + ct + '}'
      + '.jt-msg.in.first .jt-bubble{border-top-left-radius:18px}.jt-msg.out.first .jt-bubble{border-top-right-radius:18px}'
      + '.jt-msg.in.next .jt-bubble{border-top-left-radius:6px}.jt-msg.out.next .jt-bubble{border-top-right-radius:6px}'
      + '.jt-who.team{color:#0B7A55}.jt-who.bot{color:#6B7A86}'
      + '.jt-time{color:#98A4AE}.jt-msg.out .jt-time{color:' + ct + ';opacity:.75}'
      + '.jt-bubble a{color:#0B6BCB}.jt-msg.out .jt-bubble a{color:' + ct + ';text-decoration:underline}'
      + '.jt-pic{background:#EEF1F5}'
      + '.jt-note span{background:#E3F6EF;color:#0B7A55;font-weight:600}'
      + '.jt-typing span{background:#98A4AE}'
      + '.jt-form{background:#fff;border-top:1px solid #E7EBF0}'
      + '.jt-input{background:#F1F3F6;color:#111B21}.jt-input::placeholder{color:#98A4AE}'
      + '.jt-brand{background:#fff;color:#98A4AE}.jt-brand:hover{color:#111B21}'
      + '.jt-hours{background:#FFF8E6;color:#7A5B00}'
      + '.jt-rate{background:#fff;color:#5B6B77;border-top:1px solid #E7EBF0}'
      + '.jt-rate button{background:#F1F3F6;border-color:#E7EBF0}'
      + '.jt-clear:hover{background:#F0F2F5}.jt-confirm{background:#FFF1F1;color:#7A1F1F}.jt-c-no{background:#fff;color:#5B6B77}'
      + '.jt-teaser{background:#fff;color:#111B21;box-shadow:0 0 0 2px ' + c + ',0 14px 34px rgba(16,24,40,.30)}'
      + '.jt-teaser-who{color:#54656F}.jt-teaser-x{color:#8696A0}.jt-teaser-x:hover{background:#F0F2F5;color:#111B21}'
      + '.jt-teaser-av{box-shadow:0 1px 3px rgba(16,24,40,.18)}';
    if (CFG.style === 'royal') {
      var gold = 'linear-gradient(135deg,#D4AF37,#F5D77A)';
      return ''
      + '.jt-panel{background:#0E1530;box-shadow:0 12px 44px rgba(0,0,0,.55),0 0 0 1px rgba(212,175,55,.18)}'
      + '.jt-head{background:linear-gradient(135deg,#16204A,#0E1530);color:#F3EBD3;border-bottom:1px solid rgba(212,175,55,.25)}'
      + '.jt-status,.jt-close{color:#B9B3A0}.jt-close:hover{color:#F3EBD3;background:rgba(255,255,255,.08)}'
      + '.jt-dot{background:#F5D77A;box-shadow:0 0 8px #F5D77A}.jt-dot.off{background:#7D8597;box-shadow:none}'
      + '.jt-avatar{box-shadow:0 0 0 2px #D4AF37}'
      + '.jt-body{background:radial-gradient(circle at 85% 0,rgba(212,175,55,.10),transparent 45%),#0E1530;gap:3px;padding:14px 12px 12px 10px}'
      + '.jt-msg{align-items:flex-end;gap:6px;max-width:86%}'
      + '.jt-av{display:flex}.jt-av.team{background:' + gold + ';color:#0E1530}.jt-av.bot{background:#fff;box-shadow:0 0 0 1px rgba(212,175,55,.45)}'
      + '.jt-bubble{border-radius:16px;padding:9px 13px;box-shadow:none}'
      + '.jt-msg.in .jt-bubble{background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.08);color:#EDE8D8}'
      + '.jt-msg.out .jt-bubble{background:' + gold + ';color:#1B1606;box-shadow:0 6px 18px rgba(212,175,55,.22)}'
      + '.jt-msg.in.first .jt-bubble{border-top-left-radius:16px}.jt-msg.out.first .jt-bubble{border-top-right-radius:16px}'
      + '.jt-msg.in.next .jt-bubble{border-top-left-radius:5px}.jt-msg.out.next .jt-bubble{border-top-right-radius:5px}'
      + '.jt-who.team{color:#F5D77A}.jt-who.bot{color:#8FA0D8}'
      + '.jt-time{color:#8E8AA0}.jt-msg.out .jt-time{color:rgba(27,22,6,.6)}'
      + '.jt-bubble a{color:#F5D77A}.jt-msg.out .jt-bubble a{color:#1B1606;text-decoration:underline}'
      + '.jt-pic{background:#141C3D}'
      + '.jt-note span{background:rgba(212,175,55,.12);color:#F5D77A;border:1px solid rgba(212,175,55,.3)}'
      + '.jt-typing span{background:#B9B3A0}'
      + '.jt-form{background:#0B1128;border-top:1px solid rgba(255,255,255,.06)}'
      + '.jt-input{background:rgba(255,255,255,.06);color:#EDE8D8}.jt-input::placeholder{color:#8E8AA0}'
      + '.jt-send,.jt-send:hover{background:' + gold + ';color:#0E1530}'
      + '.jt-callbtn{background:' + gold + ';color:#1B1606}'
      + '.jt-launcher{box-shadow:0 0 0 3px #D4AF37,0 6px 20px rgba(0,0,0,.4)}'
      + '.jt-teaser{background:#0E1530;color:#F3EBD3;box-shadow:0 0 0 2px #D4AF37,0 14px 34px rgba(0,0,0,.4)}'
      + '.jt-teaser-who{color:#F5D77A}.jt-teaser-av.team,.jt-teaser-go{background:' + gold + ';color:#1B1606}'
      + '.jt-brand{background:#0B1128;color:#7D8597}.jt-brand:hover{color:#F3EBD3}.jt-brand b{color:#F5D77A}'
      + '.jt-hours{background:#141C3D;color:#B9B3A0}'
      + '.jt-rate{background:#0B1128;color:#B9B3A0;border-top-color:rgba(255,255,255,.06)}'
      + '.jt-rate button{background:rgba(255,255,255,.06);border-color:rgba(255,255,255,.1)}';
    }
    return '';
  }

  // Rangi na upande alivyochagua mmiliki (zinafunika CSS ya msingi hapo juu)
  function THEME() {
    var c = /^#[0-9a-fA-F]{6}$/.test(CFG.color || '') ? CFG.color : '#00A884';
    var ct = CFG.colorText === '#FFFFFF' ? '#FFFFFF' : '#0B141A';
    var sub = ct === '#FFFFFF' ? 'rgba(255,255,255,.82)' : 'rgba(11,20,26,.72)';
    var css = ''
      + '.jt-head{background:' + c + ';color:' + ct + '}'
      + '.jt-status{color:' + sub + '}'
      + '.jt-close{color:' + sub + '}.jt-close:hover{color:' + ct + ';background:rgba(0,0,0,.12)}'
      + '.jt-dot{background:' + (ct === '#FFFFFF' ? '#7CFFB2' : '#0B7A55') + ';box-shadow:0 0 0 2px rgba(255,255,255,.35)}'
      + '.jt-dot.off{background:#9AA5AD}'
      + '.jt-send{background:' + c + ';color:' + ct + '}.jt-send:hover{background:' + c + ';filter:brightness(1.1)}'
      + '.jt-launcher{box-shadow:0 0 0 3px ' + c + ',0 6px 20px rgba(0,0,0,.4)}'
      + '.jt-callbtn{background:' + c + ';color:' + ct + '}'
      + '.jt-brand b{color:' + c + '}'
      + '.jt-hours{background:#182229;color:#AEBAC1;font-size:12px;padding:7px 14px;flex:0 0 auto}'
      + '.jt-rate{display:flex;align-items:center;gap:8px;justify-content:center;padding:8px 10px;'
      +   'background:#111B21;color:#AEBAC1;font-size:13px;flex:0 0 auto;border-top:1px solid #222D34}'
      + '.jt-rate[hidden]{display:none}'
      + '.jt-rate button{background:#202C33;border:1px solid #2A3942;border-radius:18px;font-size:16px;'
      +   'padding:4px 12px;cursor:pointer;line-height:1.2}'
      + '.jt-rate button:hover{border-color:' + c + '}'
      // Salamu juu ya kitufe: kadi ya giza yenye pete ya rangi ya mmiliki, ili
      // ionekane juu ya tovuti nyeupe na ya giza (Des 21: nyeupe ilipotea)
      + '.jt-teaser{position:fixed;bottom:94px;right:20px;max-width:290px;display:flex;gap:10px;align-items:flex-start;'
      +   'background:#1F2C34;color:#E9EDEF;border-radius:16px 16px 4px 16px;padding:12px 34px 12px 12px;font-size:14px;'
      +   'line-height:1.4;cursor:pointer;box-shadow:0 0 0 2px ' + c + ',0 14px 34px rgba(0,0,0,.38);animation:jt-in .25s ease}'
      + '.jt-teaser[hidden]{display:none}'
      + '.jt-teaser:hover{transform:translateY(-2px);transition:transform .15s}'
      + '.jt-teaser-av{width:34px;height:34px;border-radius:50%;flex:0 0 auto;overflow:hidden;background:#fff;display:flex;'
      +   'align-items:center;justify-content:center;font-size:12px;font-weight:800}'
      + '.jt-teaser-av img{width:100%;height:100%;object-fit:cover;display:block}'
      + '.jt-teaser-av.team{background:' + c + ';color:' + ct + '}'
      + '.jt-teaser-body{min-width:0;display:block}'
      + '.jt-teaser-who{display:block;font-size:12.5px;font-weight:700;color:rgba(233,237,239,.72);margin-bottom:2px}'
      + '.jt-teaser-tx{display:block;white-space:pre-wrap;overflow-wrap:anywhere;font-weight:500}'
      + '.jt-teaser-go{display:inline-block;margin-top:8px;background:' + c + ';color:' + ct + ';font-size:12.5px;font-weight:700;'
      +   'padding:4px 12px;border-radius:12px}'
      + '.jt-teaser-x{position:absolute;top:6px;right:6px;width:26px;height:26px;border:none;background:none;'
      +   'color:rgba(233,237,239,.6);font-size:13px;cursor:pointer;border-radius:50%}'
      + '.jt-teaser-x:hover{background:rgba(255,255,255,.1);color:#fff}'
      + '@media(max-width:480px){.jt-teaser{bottom:88px;right:16px;max-width:calc(100vw - 32px)}}';
    if (CFG.position === 'left') {
      css += '.jt-wrap,.jt-launcher,.jt-panel,.jt-teaser{right:auto;left:20px}'
           + '.jt-teaser{border-radius:16px 16px 16px 4px}'
           + '.jt-panel{transform-origin:bottom left}'
           + '@media(max-width:480px){.jt-launcher,.jt-teaser{left:16px;right:auto}.jt-panel{left:0}}';
    }
    if (CFG.direct) {
      css += '.jt-launcher{display:none!important}.jt-close{display:none}'
           + '.jt-panel{top:0;bottom:0;left:0;right:0;width:100%;max-width:640px;height:100%;max-height:none;'
           +   'margin:0 auto;border-radius:0}'
           + '@media(min-width:700px){.jt-panel{top:24px;bottom:24px;height:auto;border-radius:16px}}';
    }
    return css;
  }
})();
"""

# Toleo la kidirisha: linabadilika kila msimbo wa JS ukibadilika. Kurasa zetu
# (jamiitek.com, kiungo cha chat) zinaweka ?v= hii ili simu zisibaki na toleo la zamani.
WIDGET_VERSION = hashlib.sha1(_WIDGET_JS.encode('utf-8')).hexdigest()[:10]

