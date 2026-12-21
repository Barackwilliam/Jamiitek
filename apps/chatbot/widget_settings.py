"""
Mipangilio ya kidirisha cha tovuti (hatua 3 ya JamiiBot kama tawk.to).

Mmiliki anachagua kwenye ukurasa wa "Add to Website":
  • rangi na upande (kulia/kushoto) wa kidirisha
  • lugha ya maandishi ya kidirisha chenyewe (Kiswahili / English)
  • saa za kazi — nje ya saa hizo mgeni anaambiwa timu haipo na
    anaombwa aache namba/email (bot inamhudumia papo hapo), au kitufe
    kinafichwa kabisa kama mmiliki amechagua hivyo
  • kuuliza mgeni akadirie chat (👍 / 👎)
  • dakika za kusubiri muhudumu kabla bot haijarudi (uokoaji)
  • kuficha "Inaendeshwa na JamiiBot" — kwa kifurushi kilicholipiwa tu
  • kiungo cha moja kwa moja cha chat (`/chatbot/c/<bot_id>/`)

Saa zote ni za `settings.TIME_ZONE` (Africa/Dar_es_Salaam).
"""
import re

from django.utils import timezone

DEFAULT_COLOR = '#00A884'
COLORS = ['#00A884', '#2563EB', '#7C3AED', '#DB2777', '#EA580C', '#0F172A']
POSITIONS = ('right', 'left')
# Muundo wa kidirisha (angalia STYLE() kwenye webchat.py). Classic = ule wa zamani.
STYLES = ('classic', 'clean', 'royal')
LANGS = ('sw', 'en')
RESCUE_CHOICES = (1, 2, 3, 5, 10, 15, 30)
DEFAULT_HOURS = {'on': False, 'days': [0, 1, 2, 3, 4], 'start': '08:00', 'end': '17:00'}

DAY_NAMES = {
    'sw': ['Jumatatu', 'Jumanne', 'Jumatano', 'Alhamisi', 'Ijumaa', 'Jumamosi', 'Jumapili'],
    'en': ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'],
}
DAY_SHORT = {
    'sw': ['Jtt', 'Jnn', 'Jtn', 'Alh', 'Ijm', 'Jms', 'Jpl'],
    'en': ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
}

_COLOR_RE = re.compile(r'^#[0-9a-fA-F]{6}$')
_TIME_RE = re.compile(r'^([01]\d|2[0-3]):([0-5]\d)$')


# ══════════════════════════════════════════════════════════════
#  MAANDISHI YA KIDIRISHA (lugha mbili)
# ══════════════════════════════════════════════════════════════
# Funguo za `ui` zinatumwa kwenye JS ya kidirisha; za `server` zinatumiwa
# na `webchat.py` / `livechat.py` kwa majibu ya mfumo (si ya bot).

TEXT = {
    'sw': {
        'ui': {
            'open': 'Fungua chat', 'close': 'Funga', 'send': 'Tuma',
            'placeholder': 'Andika ujumbe...',
            'online': 'Mtandaoni', 'offline': 'Tuko nje ya saa za kazi',
            'live': 'Mtoa huduma yuko hapa', 'waiting': 'Unasubiri mtoa huduma…',
            'team': 'Timu yetu', 'net_error': 'Samahani, mtandao umekwama. Tafadhali jaribu tena.',
            'call': 'Piga simu', 'powered': 'Inaendeshwa na',
            'rate_q': 'Je, mazungumzo haya yamekusaidia?', 'rate_thanks': 'Asante kwa maoni yako!',
            'hours': 'Saa za kazi', 'joined': 'amejiunga na mazungumzo',
            'clear': 'Futa chat', 'clear_q': 'Futa mazungumzo haya na uanze upya?',
            'clear_yes': 'Futa', 'clear_no': 'Hapana', 'reply': 'Jibu',
        },
        'server': {
            'unavailable': 'Samahani, huduma hii haipatikani kwa sasa.',
            'too_many': 'Umetuma jumbe nyingi kwa muda mfupi. Tafadhali subiri kidogo.',
            'error': 'Samahani, kumetokea hitilafu. Tafadhali jaribu tena.',
            'paused_call': 'Asante kwa ujumbe wako! Kwa msaada wa haraka, wasiliana nasi moja kwa moja: 📞 {num}',
            'paused': 'Asante kwa ujumbe wako! Tafadhali jaribu tena baadaye kidogo.',
            'queue': 'Uko kwenye foleni ya kuhudumiwa na mtoa huduma wetu. Tafadhali subiri kidogo.',
            'call_owner': '📞 Unaweza pia kumpigia mmiliki moja kwa moja: {num}',
            'rescue': ('Samahani kwa kukusubirisha. Timu yetu iko na shughuli kwa sasa. '
                       'Tafadhali acha namba yako ya simu au email hapa, tutakutafuta mapema. '
                       'Unaweza pia kuendelea kuuliza, nitajitahidi kukusaidia.'),
            'offline': ('Timu yetu iko nje ya saa za kazi kwa sasa ({hours}). '
                        'Tafadhali acha namba yako ya simu au email hapa, tutakutafuta tukirudi. '
                        'Unaweza pia kuendelea kuuliza, nitajitahidi kukusaidia.'),
            'ticket_saved': ('Asante! Nimepokea {contact}. Ombi lako ni namba #{number}, '
                             'na timu yetu itakutafuta mapema. Unaweza kuendelea kuuliza hapa.'),
            'ticket_saved_offline': ('Asante! Nimepokea {contact}. Ombi lako ni namba #{number}, '
                                     'na timu yetu itakutafuta tukirudi kazini ({hours}). '
                                     'Unaweza kuendelea kuuliza hapa.'),
            'ticket_whatsapp': ('Timu yetu iko nje ya saa za kazi kwa sasa ({hours}). '
                                'Nimehifadhi ombi lako kama namba #{number}, na mtoa huduma '
                                'atakujibu hapa tukirudi kazini.'),
        },
    },
    'en': {
        'ui': {
            'open': 'Open chat', 'close': 'Close', 'send': 'Send',
            'placeholder': 'Type a message...',
            'online': 'Online', 'offline': "We're outside office hours",
            'live': 'Our team is here', 'waiting': 'Waiting for our team…',
            'team': 'Our team', 'net_error': 'Sorry, the connection failed. Please try again.',
            'call': 'Call', 'powered': 'Powered by',
            'rate_q': 'Did this chat help you?', 'rate_thanks': 'Thank you for your feedback!',
            'hours': 'Office hours', 'joined': 'joined the chat',
            'clear': 'Delete chat', 'clear_q': 'Delete this chat and start again?',
            'clear_yes': 'Delete', 'clear_no': 'Cancel', 'reply': 'Reply',
        },
        'server': {
            'unavailable': 'Sorry, this service is not available right now.',
            'too_many': "You've sent many messages in a short time. Please wait a moment.",
            'error': 'Sorry, something went wrong. Please try again.',
            'paused_call': 'Thank you for your message! For quick help, contact us directly: 📞 {num}',
            'paused': 'Thank you for your message! Please try again a little later.',
            'queue': "You're in the queue for our team. Please wait a moment.",
            'call_owner': '📞 You can also call us directly: {num}',
            'rescue': ('Sorry for the wait. Our team is busy right now. '
                       'Please leave your phone number or email here and we will get back to you soon. '
                       'You can also keep asking, I will do my best to help.'),
            'offline': ("Our team is outside office hours right now ({hours}). "
                        'Please leave your phone number or email here and we will get back to you. '
                        'You can also keep asking, I will do my best to help.'),
            'ticket_saved': ('Thank you! I have your {contact}. Your request is number #{number}, '
                             'and our team will get back to you soon. You can keep asking here.'),
            'ticket_saved_offline': ('Thank you! I have your {contact}. Your request is number #{number}, '
                                     'and our team will get back to you when we are back ({hours}). '
                                     'You can keep asking here.'),
            'ticket_whatsapp': ("Our team is outside office hours right now ({hours}). "
                                'I have saved your request as number #{number}, and someone '
                                'will reply here when we are back.'),
        },
    },
}


def lang(bot):
    return bot.widget_lang if bot.widget_lang in LANGS else 'sw'


def ui_text(bot):
    return dict(TEXT[lang(bot)]['ui'])


def server_text(bot, key, lng=None, **kw):
    text = TEXT[lng if lng in LANGS else lang(bot)]['server'][key]
    return text.format(**kw) if kw else text


# ══════════════════════════════════════════════════════════════
#  SAA ZA KAZI
# ══════════════════════════════════════════════════════════════

def hours(bot):
    raw = bot.widget_hours if isinstance(bot.widget_hours, dict) else {}
    out = dict(DEFAULT_HOURS)
    out.update({k: v for k, v in raw.items() if k in DEFAULT_HOURS})
    return out


def _minutes(hhmm):
    h, m = hhmm.split(':')
    return int(h) * 60 + int(m)


def is_open(bot, now=None):
    """Timu iko kazini sasa? Saa za kazi zikiwa zimezimwa, daima ndiyo."""
    h = hours(bot)
    if not h['on']:
        return True
    now = timezone.localtime(now or timezone.now())
    if now.weekday() not in h['days']:
        return False
    try:
        start, end = _minutes(h['start']), _minutes(h['end'])
    except (ValueError, AttributeError):
        return True
    cur = now.hour * 60 + now.minute
    return start <= cur < end


def _day_ranges(days):
    """[0,1,2,3,4,6] -> [(0,4),(6,6)]"""
    days = sorted(set(days))
    ranges, start, prev = [], None, None
    for d in days:
        if start is None:
            start = prev = d
        elif d == prev + 1:
            prev = d
        else:
            ranges.append((start, prev))
            start = prev = d
    if start is not None:
        ranges.append((start, prev))
    return ranges


def hours_label(bot, lng=None):
    """'Jumatatu–Ijumaa 08:00–17:00' — tupu kama saa za kazi zimezimwa."""
    h = hours(bot)
    if not h['on'] or not h['days']:
        return ''
    lng = lng or lang(bot)
    names = DAY_NAMES[lng]
    parts = []
    for a, b in _day_ranges(h['days']):
        parts.append(names[a] if a == b else f'{names[a]}–{names[b]}')
    return f"{', '.join(parts)} {h['start']}–{h['end']}"


# ══════════════════════════════════════════════════════════════
#  RANGI
# ══════════════════════════════════════════════════════════════

def can_color(bot):
    """Rangi yako ni ya kifurushi cha 1,000/= na kuendelea."""
    from . import plans
    try:
        return plans.has(bot, 'colors')
    except Exception:
        return False


def color(bot):
    c = bot.widget_color or ''
    if not can_color(bot):
        return DEFAULT_COLOR
    return c if _COLOR_RE.match(c) else DEFAULT_COLOR


# ══════════════════════════════════════════════════════════════
#  IKONI / LOGO
# ══════════════════════════════════════════════════════════════

def can_icon(bot):
    from . import plans
    try:
        return plans.has(bot, 'custom_icon')
    except Exception:
        return False


def icon_url(bot, origin):
    """Picha ya kitufe na kichwa cha chat: ya mmiliki (ikiruhusiwa) au ya JamiiBot."""
    if bot.widget_icon and bot.widget_icon.startswith('https://') and can_icon(bot):
        return bot.widget_icon
    return f'{origin}/static/img/jamiibot-icon.png'


def text_on(hex_color):
    """Maandishi meupe au meusi juu ya rangi hii (yanayosomeka zaidi)."""
    c = hex_color.lstrip('#')
    r, g, b = (int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))

    def lin(v):
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    lum = 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)
    # Tofauti na nyeupe dhidi ya nyeusi; chagua kubwa zaidi
    return '#FFFFFF' if (1.05 / (lum + 0.05)) >= ((lum + 0.05) / 0.05) else '#0B141A'


# ══════════════════════════════════════════════════════════════
#  BRANDING
# ══════════════════════════════════════════════════════════════

def can_hide_branding(bot):
    """Kuficha 'Inaendeshwa na JamiiBot': kifurushi cha 1,000/= na kuendelea,
    kilicholipiwa (si siku 7 za majaribio). Kifurushi cha Bure kinaonyesha
    JamiiBot kila mara — ndiyo tangazo letu."""
    from . import plans
    try:
        sub = plans.account_sub(bot)
        return bool(sub and sub.status == 'active' and not sub.is_expired
                    and plans.has(bot, 'hide_branding'))
    except Exception:
        return False


def show_branding(bot):
    return not (bot.widget_hide_branding and can_hide_branding(bot))


def rescue_minutes(bot):
    m = getattr(bot, 'rescue_minutes', None) or 3
    return max(1, min(30, int(m)))


# ══════════════════════════════════════════════════════════════
#  KUHIFADHI (kutoka fomu ya mmiliki)
# ══════════════════════════════════════════════════════════════

def _bool(v):
    return str(v).lower() in ('1', 'true', 'on', 'yes')


def style(bot):
    s = getattr(bot, 'widget_style', '') or 'classic'
    return s if s in STYLES else 'classic'


def save(bot, data):
    """
    Inahifadhi mipangilio kutoka POST. Inarudisha (settings_dict, kosa).
    Kosa ni kwa Kiingereza (portal iko kwa Kiingereza).
    """
    col = (data.get('color') or '').strip()
    if not _COLOR_RE.match(col):
        return None, 'Pick a valid colour.'
    pos = data.get('position') or 'right'
    if pos not in POSITIONS:
        return None, 'Pick left or right.'
    sty = data.get('style') or style(bot)
    if sty not in STYLES:
        return None, 'Pick a chat style.'
    lng = data.get('lang') or 'sw'
    if lng not in LANGS:
        return None, 'Pick Kiswahili or English.'

    try:
        rescue = int(data.get('rescue_minutes') or 3)
    except (TypeError, ValueError):
        rescue = 0
    if rescue not in RESCUE_CHOICES:
        return None, 'Pick how many minutes the bot waits for your team.'

    on = _bool(data.get('hours_on'))
    days_raw = data.getlist('days') if hasattr(data, 'getlist') else (data.get('days') or [])
    try:
        days = sorted({int(d) for d in days_raw if 0 <= int(d) <= 6})
    except (TypeError, ValueError):
        return None, 'Pick your working days again.'
    start = (data.get('start') or DEFAULT_HOURS['start']).strip()
    end = (data.get('end') or DEFAULT_HOURS['end']).strip()
    if not (_TIME_RE.match(start) and _TIME_RE.match(end)):
        return None, 'Office hours must look like 08:00.'
    if on:
        if not days:
            return None, 'Pick at least one working day.'
        if _minutes(start) >= _minutes(end):
            return None, 'Closing time must be after opening time.'

    hide_offline = _bool(data.get('hide_offline')) and on
    # Rangi ni ya kifurushi cha kulipia: ya Bure inabaki ile iliyokuwepo
    if not can_color(bot):
        col = bot.widget_color if _COLOR_RE.match(bot.widget_color or '') else DEFAULT_COLOR
    hide_branding = _bool(data.get('hide_branding'))
    if hide_branding and not can_hide_branding(bot):
        hide_branding = False

    bot.widget_color = col.upper()
    bot.widget_position = pos
    bot.widget_style = sty
    bot.widget_lang = lng
    bot.widget_hours = {'on': on, 'days': days, 'start': start, 'end': end}
    bot.widget_hide_offline = hide_offline
    bot.widget_rating = _bool(data.get('rating'))
    bot.widget_hide_branding = hide_branding
    bot.rescue_minutes = rescue
    bot.save(update_fields=['widget_color', 'widget_position', 'widget_style', 'widget_lang', 'widget_hours',
                            'widget_hide_offline', 'widget_rating', 'widget_hide_branding',
                            'rescue_minutes'])
    return as_dict(bot), ''


def as_dict(bot):
    return {
        'color': color(bot),
        'position': bot.widget_position if bot.widget_position in POSITIONS else 'right',
        'style': style(bot),
        'lang': lang(bot),
        'hours': hours(bot),
        'hide_offline': bool(bot.widget_hide_offline),
        'rating': bool(bot.widget_rating),
        'hide_branding': bool(bot.widget_hide_branding),
        'can_hide_branding': can_hide_branding(bot),
        'can_color': can_color(bot),
        'can_icon': can_icon(bot),
        'icon': bot.widget_icon if can_icon(bot) else '',
        'rescue_minutes': rescue_minutes(bot),
        'is_open': is_open(bot),
        'hours_label': hours_label(bot, 'en'),
    }
