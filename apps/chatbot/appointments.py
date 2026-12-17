"""Miadi (booking) kupitia bot — kifurushi cha 10,000/=.

Kwa saluni, kliniki, fundi na wengine wanaopanga muda na wateja. Kama duka
(`shop.py`), hakuna AI: hatua ni namba, kwa hiyo hazitumii jumbe za Gemini.

    Mteja: "nataka kuweka miadi"
    Bot:   huduma ipi?        -> "1"
    Bot:   siku ipi?          -> "2"
    Bot:   saa ngapi?         -> "3"
    Bot:   jina lako?         -> "Asha"   (inarukwa kama jina linajulikana)
    Bot:   thibitisha (1/2)   -> "1"
    Bot:   ✅ miadi imewekwa  + taarifa kwa mmiliki (WhatsApp)

Kumbusho: `send_reminders()` (inaitwa na `manage.py booking_reminders` kila
dakika 15) inamkumbusha mteja wa WhatsApp siku moja kabla (au saa chache
kabla kama aliweka leo). Hakuna kumbusho usiku (21:00–08:00).

Mipangilio iko `BotConfig.booking_settings`:
    {"services": ["Kusuka", "Kunyoa"], "days": [0..6] (0 = Jumatatu),
     "start": "08:00", "end": "17:00", "slot": 60}
"""
import logging
import re
from datetime import date, datetime, timedelta

from django.utils import timezone

from .models import Appointment, Message

logger = logging.getLogger(__name__)

STATES = ('appt_service', 'appt_day', 'appt_time', 'appt_name', 'appt_confirm')
DEFAULTS = {'services': [], 'days': [0, 1, 2, 3, 4, 5], 'start': '08:00', 'end': '17:00', 'slot': 60}
SLOT_CHOICES = (15, 30, 45, 60, 90, 120)
DAYS_AHEAD = 7
MAX_SERVICES = 15
QUIET = (21, 8)

_TRIGGER = re.compile(
    r'\b(miadi|muadi|appointment|appointments|booking|book|kuweka nafasi|nafasi ya|reserve|reservation)\b',
    re.IGNORECASE)
CANCEL = {'acha', 'sitisha', 'cancel', 'stop', 'ghairi', 'hapana', 'no', 'basi'}
_TIME_RE = re.compile(r'^([01]\d|2[0-3]):[0-5]\d$')

DAY_NAMES = {
    'sw': ['Jumatatu', 'Jumanne', 'Jumatano', 'Alhamisi', 'Ijumaa', 'Jumamosi', 'Jumapili'],
    'en': ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'],
}

TEXT = {
    'service': {'sw': "📅 Karibu tuweke miadi. Unataka huduma gani?\n\n{list}\n\nJibu kwa namba.",
                'en': "📅 Let's book you in. Which service would you like?\n\n{list}\n\nReply with a number."},
    'day': {'sw': "Siku gani inakufaa?\n\n{list}\n\nJibu kwa namba. (Andika *acha* kusitisha.)",
            'en': "Which day suits you?\n\n{list}\n\nReply with a number. (Type *cancel* to stop.)"},
    'time': {'sw': "{day}: saa zilizo wazi\n\n{list}\n\nJibu kwa namba.",
             'en': "{day}: open times\n\n{list}\n\nReply with a number."},
    'full': {'sw': "Samahani, {day} imejaa. Chagua siku nyingine:\n\n{list}",
             'en': "Sorry, {day} is full. Pick another day:\n\n{list}"},
    'no_days': {'sw': "Samahani, hakuna nafasi wazi siku 7 zijazo. Tafadhali wasiliana nasi moja kwa moja.",
                'en': "Sorry, there are no open times in the next 7 days. Please contact us directly."},
    'name': {'sw': "Tafadhali niambie jina lako kwa miadi hii.",
             'en': "Please tell me your name for this booking."},
    'confirm': {'sw': "Thibitisha miadi yako:\n\n• {service}\n• {when}\n• {name}\n\n1. Ndiyo, weka\n2. Hapana, acha",
                'en': "Please confirm your booking:\n\n• {service}\n• {when}\n• {name}\n\n1. Yes, book it\n2. No, cancel"},
    'booked': {'sw': "✅ Miadi yako imewekwa: {service}, {when}. Tutakukumbusha kabla ya muda.",
               'en': "✅ You're booked: {service}, {when}. We'll remind you before the time."},
    'taken': {'sw': "Samahani, muda huo umechukuliwa sasa hivi. Chagua mwingine:\n\n{list}",
              'en': "Sorry, that time was just taken. Pick another:\n\n{list}"},
    'cancelled': {'sw': "Sawa, nimesitisha. Ukihitaji kuweka miadi baadaye, andika *miadi*.",
                  'en': "OK, I've stopped. If you want to book later, type *book*."},
    'again': {'sw': "Jibu kwa namba kutoka kwenye orodha, au andika *acha* kusitisha.",
              'en': "Reply with a number from the list, or type *cancel* to stop."},
    'owner': {'sw': "📅 Miadi mpya: {name} ({phone}) — {service}, {when}.",
              'en': "📅 New booking: {name} ({phone}) — {service}, {when}."},
    'remind': {'sw': "⏰ Kumbusho: una miadi ya {service} na {business} {when}. Usipoweza kufika, tujulishe.",
               'en': "⏰ Reminder: you have a {service} booking with {business} {when}. If you can't make it, let us know."},
}


# ─────────────────────────────────────────────
# Mipangilio
# ─────────────────────────────────────────────
def settings_for(bot):
    data = dict(DEFAULTS)
    data.update({k: v for k, v in (bot.booking_settings or {}).items() if k in DEFAULTS})
    return data


def save_settings(bot, post):
    """Kutoka fomu ya dashboard. Inarudisha (settings, kosa)."""
    services = [s.strip()[:60] for s in (post.get('services') or '').splitlines() if s.strip()][:MAX_SERVICES]
    days_raw = post.getlist('days') if hasattr(post, 'getlist') else post.get('days') or []
    try:
        days = sorted({int(d) for d in days_raw if 0 <= int(d) <= 6})
    except (TypeError, ValueError):
        return None, 'Pick your working days again.'
    start, end = (post.get('start') or '08:00').strip(), (post.get('end') or '17:00').strip()
    if not (_TIME_RE.match(start) and _TIME_RE.match(end)):
        return None, 'Hours must look like 08:00.'
    if _mins(start) >= _mins(end):
        return None, 'Closing time must be after opening time.'
    try:
        slot = int(post.get('slot') or 60)
    except (TypeError, ValueError):
        slot = 0
    if slot not in SLOT_CHOICES:
        return None, 'Pick how long each appointment takes.'
    enabled = str(post.get('enabled', '')).lower() in ('1', 'on', 'true', 'yes')
    if enabled and not days:
        return None, 'Pick at least one working day.'
    data = {'services': services, 'days': days, 'start': start, 'end': end, 'slot': slot}
    bot.booking_settings = data
    bot.booking_enabled = enabled
    bot.save(update_fields=['booking_settings', 'booking_enabled'])
    return data, ''


def _mins(hhmm):
    h, m = hhmm.split(':')
    return int(h) * 60 + int(m)


def lang_for(bot, conv=None):
    if bot.language in ('sw', 'en'):
        return bot.language
    return ((conv.metadata or {}).get('appt') or {}).get('lang', 'sw') if conv else 'sw'


def _t(bot, conv, key, **kw):
    return TEXT[key][lang_for(bot, conv)].format(**kw)


def when_text(dt, lang):
    local = timezone.localtime(dt)
    day = DAY_NAMES[lang][local.weekday()]
    word = 'saa' if lang == 'sw' else 'at'
    return f"{day} {local:%d/%m} {word} {local:%H:%M}"


# ─────────────────────────────────────────────
# Nafasi zilizo wazi
# ─────────────────────────────────────────────
def open_slots(bot, day, now=None):
    """Saa zilizo wazi kwa siku hii (datetime zenye timezone)."""
    now = now or timezone.now()
    cfg = settings_for(bot)
    if day.weekday() not in cfg['days']:
        return []
    tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime.combine(day, datetime.min.time()), tz) + timedelta(minutes=_mins(cfg['start']))
    end = timezone.make_aware(datetime.combine(day, datetime.min.time()), tz) + timedelta(minutes=_mins(cfg['end']))
    step = timedelta(minutes=cfg['slot'])
    taken = set(Appointment.objects.filter(bot=bot, status='booked', starts_at__gte=start, starts_at__lt=end)
                .values_list('starts_at', flat=True))
    slots, t = [], start
    # Nusu saa ya kujiandaa: mteja asipate nafasi inayoanza sasa hivi
    earliest = now + timedelta(minutes=30)
    while t + step <= end:
        if t >= earliest and t not in taken:
            slots.append(t)
        t += step
    return slots


def open_days(bot, now=None):
    now = now or timezone.now()
    today = timezone.localdate(now)
    days = []
    for i in range(DAYS_AHEAD):
        d = today + timedelta(days=i)
        if open_slots(bot, d, now):
            days.append(d)
    return days


def _day_list(days, lang):
    return '\n'.join(f"{i}. {DAY_NAMES[lang][d.weekday()]} {d:%d/%m}" for i, d in enumerate(days, 1))


def _slot_list(slots):
    return '\n'.join(f"{i}. {timezone.localtime(s):%H:%M}" for i, s in enumerate(slots, 1))


# ─────────────────────────────────────────────
# Mazungumzo
# ─────────────────────────────────────────────
def is_active(bot):
    return bool(bot.booking_enabled) and bool(settings_for(bot)['days'])


def is_trigger(text):
    return bool(_TRIGGER.search(text or ''))


def _meta(conv):
    return conv.metadata.setdefault('appt', {})


def _set(conv, state):
    conv.metadata['state'] = state
    conv.save(update_fields=['metadata'])


def _say(wa, conv, phone, text, jid=None):
    res = wa.send_text(phone, text, jid=jid)
    if not res.get('success'):
        logger.error('[%s] miadi: ujumbe haukufika kwa %s: %s', conv.bot.session_name, phone, res.get('error'))
    Message.objects.create(conversation=conv, role='assistant', content=text)


def _number(text):
    m = re.match(r'^\s*(\d{1,2})\s*[.)]?\s*$', text or '')
    return int(m.group(1)) if m else None


def _start(bot, wa, conv, phone, jid, text):
    meta = conv.metadata['appt'] = {}
    if bot.language not in ('sw', 'en'):
        meta['lang'] = 'en' if re.search(r'\b(book|booking|appointment|reserve)\b', text or '', re.I) \
            and not re.search(r'\b(miadi|nataka|naomba)\b', text or '', re.I) else 'sw'
    services = settings_for(bot)['services']
    if len(services) > 1:
        lst = '\n'.join(f"{i}. {s}" for i, s in enumerate(services, 1))
        _say(wa, conv, phone, _t(bot, conv, 'service', list=lst), jid)
        _set(conv, 'appt_service')
        return True
    meta['service'] = services[0] if services else ''
    return _ask_day(bot, wa, conv, phone, jid)


def _ask_day(bot, wa, conv, phone, jid, key='day', day=None):
    days = open_days(bot)
    lang = lang_for(bot, conv)
    if not days:
        _say(wa, conv, phone, _t(bot, conv, 'no_days'), jid)
        _set(conv, 'chat')
        return True
    _meta(conv)['days'] = [d.isoformat() for d in days]
    extra = {'day': DAY_NAMES[lang][day.weekday()] if day else ''}
    _say(wa, conv, phone, _t(bot, conv, key, list=_day_list(days, lang), **extra), jid)
    _set(conv, 'appt_day')
    return True


def _ask_time(bot, wa, conv, phone, jid, day, key='time'):
    slots = open_slots(bot, day)
    lang = lang_for(bot, conv)
    if not slots:
        return _ask_day(bot, wa, conv, phone, jid, key='full', day=day)
    _meta(conv)['day'] = day.isoformat()
    _meta(conv)['slots'] = [s.isoformat() for s in slots]
    label = f"{DAY_NAMES[lang][day.weekday()]} {day:%d/%m}"
    if key == 'taken':
        _say(wa, conv, phone, _t(bot, conv, 'taken', list=_slot_list(slots)), jid)
    else:
        _say(wa, conv, phone, _t(bot, conv, 'time', day=label, list=_slot_list(slots)), jid)
    _set(conv, 'appt_time')
    return True


def _ask_confirm(bot, wa, conv, phone, jid):
    meta = _meta(conv)
    lang = lang_for(bot, conv)
    when = when_text(datetime.fromisoformat(meta['at']), lang)
    _say(wa, conv, phone, _t(bot, conv, 'confirm', service=meta.get('service') or '-',
                             when=when, name=meta.get('name') or conv.customer_name or '-'), jid)
    _set(conv, 'appt_confirm')
    return True


def handle(bot, wa, conv, phone, text, msg_data):
    """True = miadi imejibu (injini isimame). False = endelea na mtiririko wa kawaida."""
    state = conv.metadata.get('state', 'chat')
    in_flow = state in STATES
    jid = msg_data.get('jid')

    if not is_active(bot):
        if in_flow:
            _set(conv, 'chat')
        return False

    t = (text or '').strip().lower()
    if in_flow and t in CANCEL:
        _say(wa, conv, phone, _t(bot, conv, 'cancelled'), jid)
        conv.metadata.pop('appt', None)
        _set(conv, 'chat')
        return True

    if not in_flow:
        if is_trigger(text):
            return _start(bot, wa, conv, phone, jid, text)
        return False

    meta = _meta(conv)
    if state == 'appt_name':
        name = (text or '').strip()[:120]
        if len(name) < 2:
            _say(wa, conv, phone, _t(bot, conv, 'name'), jid)
            return True
        meta['name'] = name
        return _ask_confirm(bot, wa, conv, phone, jid)

    n = _number(text)
    if n is None:
        # Swali jingine katikati — AI ijibu, miadi isubiri
        _set(conv, 'chat')
        return False

    if state == 'appt_service':
        services = settings_for(bot)['services']
        if not 1 <= n <= len(services):
            _say(wa, conv, phone, _t(bot, conv, 'again'), jid)
            return True
        meta['service'] = services[n - 1]
        return _ask_day(bot, wa, conv, phone, jid)

    if state == 'appt_day':
        days = meta.get('days') or []
        if not 1 <= n <= len(days):
            _say(wa, conv, phone, _t(bot, conv, 'again'), jid)
            return True
        return _ask_time(bot, wa, conv, phone, jid, date.fromisoformat(days[n - 1]))

    if state == 'appt_time':
        slots = meta.get('slots') or []
        if not 1 <= n <= len(slots):
            _say(wa, conv, phone, _t(bot, conv, 'again'), jid)
            return True
        meta['at'] = slots[n - 1]
        if conv.customer_name and not meta.get('name'):
            meta['name'] = conv.customer_name
        if not meta.get('name'):
            _say(wa, conv, phone, _t(bot, conv, 'name'), jid)
            _set(conv, 'appt_name')
            return True
        return _ask_confirm(bot, wa, conv, phone, jid)

    if state == 'appt_confirm':
        if n == 2:
            _say(wa, conv, phone, _t(bot, conv, 'cancelled'), jid)
            conv.metadata.pop('appt', None)
            _set(conv, 'chat')
            return True
        if n != 1:
            _say(wa, conv, phone, _t(bot, conv, 'again'), jid)
            return True
        return _book(bot, wa, conv, phone, jid)

    return False


def _book(bot, wa, conv, phone, jid):
    from django.db import transaction
    meta = _meta(conv)
    at = datetime.fromisoformat(meta['at'])
    lang = lang_for(bot, conv)
    with transaction.atomic():
        # Watu wawili wakichagua muda ule ule kwa wakati mmoja: wa pili anapata orodha mpya
        if Appointment.objects.select_for_update().filter(bot=bot, status='booked', starts_at=at).exists():
            return _ask_time(bot, wa, conv, phone, jid, timezone.localtime(at).date(), key='taken')
        appt = Appointment.objects.create(
            bot=bot, conversation=conv, customer_name=meta.get('name', '')[:120],
            customer_phone=_phone(conv),
            service=(meta.get('service') or '')[:120], starts_at=at)
    when = when_text(at, lang)
    _say(wa, conv, phone, _t(bot, conv, 'booked', service=appt.service or '-', when=when), jid)
    conv.metadata.pop('appt', None)
    _set(conv, 'chat')
    _notify_owner(bot, appt)
    return True


def _phone(conv):
    # LID (tarakimu 15+) au kitambulisho cha tovuti si namba ya kupiga
    p = (conv.customer_phone or '').lstrip('+')
    return p[:40] if p.isdigit() and len(p) < 15 else ''


def _notify_owner(bot, appt):
    if not bot.owner_digits or (appt.conversation and bot.is_owner(appt.conversation.customer_phone)):
        return
    lang = 'en' if bot.language == 'en' else 'sw'
    text = TEXT['owner'][lang].format(name=appt.customer_name or '-', phone=appt.customer_phone or '-',
                                      service=appt.service or '-', when=when_text(appt.starts_at, lang))
    try:
        from .bridge import BaileysHandler
        BaileysHandler(bot).send_text(bot.owner_whatsapp, text)
    except Exception:
        logger.exception('[%s] taarifa ya miadi kwa mmiliki haikutumwa', bot.session_name)


# ─────────────────────────────────────────────
# Kumbusho
# ─────────────────────────────────────────────
def _quiet(now):
    hour = timezone.localtime(now).hour
    return hour >= QUIET[0] or hour < QUIET[1]


def send_reminders(now=None):
    """Kumbusho moja kwa kila miadi ya WhatsApp ndani ya saa 24 zijazo. Inarudisha idadi."""
    now = now or timezone.now()
    if _quiet(now):
        return 0
    from . import plans
    sent = 0
    qs = (Appointment.objects.filter(status='booked', reminded_at__isnull=True,
                                     starts_at__gt=now, starts_at__lte=now + timedelta(hours=24),
                                     bot__is_active=True, bot__status='active', bot__booking_enabled=True)
          .select_related('bot', 'conversation'))
    for appt in qs:
        # Aliyeweka saa 2 kabla hahitaji kumbusho
        if appt.starts_at - appt.created_at < timedelta(hours=2):
            appt.reminded_at = now
            appt.save(update_fields=['reminded_at'])
            continue
        bot = appt.bot
        conv = appt.conversation
        jid = (conv.metadata or {}).get('jid') if conv else None
        if not jid or not plans.has(bot, 'appointments'):
            appt.reminded_at = now          # chat ya tovuti: hakuna njia ya kumfikia
            appt.save(update_fields=['reminded_at'])
            continue
        lang = 'en' if bot.language == 'en' else 'sw'
        text = TEXT['remind'][lang].format(service=appt.service or ('miadi' if lang == 'sw' else 'booking'),
                                           business=bot.business_name or bot.bot_name,
                                           when=when_text(appt.starts_at, lang))
        from .bridge import BaileysHandler
        res = BaileysHandler(bot).send_text(conv.customer_phone, text, jid=jid)
        appt.reminded_at = now
        appt.save(update_fields=['reminded_at'])
        if res.get('success'):
            Message.objects.create(conversation=conv, role='assistant', content=text)
            sent += 1
        else:
            logger.warning('[%s] kumbusho la miadi #%s halikufika: %s', bot.session_name, appt.pk, res.get('error'))
    return sent
