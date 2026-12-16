"""
Ticket za JamiiBot (hatua 4 ya tawk.to).

PENGO
Mgeni wa tovuti aliyekosa muhudumu (nje ya saa za kazi, au timu ilichelewa)
aliambiwa "acha namba au email". Akiiacha, ilikuwa ujumbe mmoja kati ya
mamia kwenye mazungumzo: hakuna kilichomkumbusha mmiliki amtafute, wala
alama ya kuonyesha kama ameshahudumiwa.

SASA
  • Mgeni aliyeokolewa (`livechat.maybe_rescue`) akiandika namba au email,
    ticket inaundwa, bot inamthibitishia kwa namba ya ticket, na mmiliki
    anapata taarifa moja WhatsApp.
  • Mteja wa WhatsApp akiomba muhudumu nje ya saa za kazi, ticket inaundwa
    papo hapo (namba yake tunayo) na anaambiwa ukweli badala ya
    "atakujibu hivi punde".
  • Mmiliki anaona ticket zote kwenye ukurasa wa Tickets, anapiga simu,
    anaandika WhatsApp au email, na anazifunga. Kwa WhatsApp: `tiketi`
    (orodha) na `funga 12`.

Ticket moja iliyo wazi kwa kila mazungumzo: mgeni akiandika tena, ticket
ile ile inajazwa, si mpya.
"""
import logging
import re

from django.db import IntegrityError, transaction
from django.db.models import Max
from datetime import timedelta

from django.utils import timezone
from django.utils.dateparse import parse_datetime

logger = logging.getLogger('chatbot.tickets')

# Namba za simu: 0712 345 678, +255 712 345 678, 255712345678 na za nje
_PHONE = re.compile(r'(?<![\w@.])\+?\d[\d \-]{7,16}\d(?![\w@])')
_EMAIL = re.compile(r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}')

REQUEST_MAX = 600
# Namba iliyoandikwa siku hiyo hiyo ya uokoaji ndiyo ombi la kutafutwa;
# wiki ijayo ni mazungumzo mapya (oda, n.k.).
RESCUE_WINDOW = timedelta(hours=24)
LIST_LIMIT = 200

CMD_LIST = ['tiketi', 'tickets', 'ticket']
CMD_CLOSE = ['funga', 'close']


# ══════════════════════════════════════════════════════════════
#  KUTAMBUA MAWASILIANO
# ══════════════════════════════════════════════════════════════

def extract_contact(text):
    """(namba, email) kutoka kwenye ujumbe; tupu kama hakuna."""
    text = text or ''
    email = ''
    m = _EMAIL.search(text)
    if m:
        email = m.group(0).strip('.').lower()[:254]
        text = text.replace(m.group(0), ' ')
    phone = ''
    for m in _PHONE.finditer(text):
        digits = re.sub(r'\D', '', m.group(0))
        if 9 <= len(digits) <= 15:
            phone = ('+' if m.group(0).startswith('+') else '') + digits
            break
    return phone, email


def contact_words(phone, email, lng='sw'):
    """'namba 0712345678 na email a@b.co' — kwa ujumbe wa kuthibitisha."""
    if lng == 'en':
        parts = ([f'number {phone}'] if phone else []) + ([f'email {email}'] if email else [])
        return ' and '.join(parts)
    parts = ([f'namba {phone}'] if phone else []) + ([f'email {email}'] if email else [])
    return ' na '.join(parts)


# ══════════════════════════════════════════════════════════════
#  KUUNDA NA KUSASISHA
# ══════════════════════════════════════════════════════════════

def open_ticket(conv):
    from .models import Ticket
    return Ticket.objects.filter(conversation=conv, status='open').order_by('-created_at').first()


def _request_text(conv, skip_contact_only=True):
    """
    Alichoomba mteja, kwa maneno yake: jumbe zake za mwisho (si za bot),
    bila ujumbe wenye namba/email peke yake.
    """
    rows = list(conv.messages.filter(role='user').order_by('-created_at')
                .values_list('content', flat=True)[:6])
    keep = []
    for body in rows:
        body = (body or '').strip()
        if not body:
            continue
        if skip_contact_only:
            rest = _EMAIL.sub('', body)
            rest = _PHONE.sub('', rest)
            if len(re.sub(r'[\W_]+', '', rest)) < 4:
                continue
        keep.append(body)
        if len(keep) >= 3:
            break
    text = '\n'.join(reversed(keep))
    return text[:REQUEST_MAX]


def _next_number(bot):
    from .models import Ticket
    top = Ticket.objects.filter(bot=bot).aggregate(n=Max('number'))['n'] or 0
    return top + 1


def create(conv, source, phone='', email=''):
    """
    Ticket mpya, au ile iliyo wazi ikijazwa.
    Inarudisha (ticket, hali): 'new' | 'updated' | 'same'.
    """
    from .models import Ticket
    existing = open_ticket(conv)
    if existing:
        changed = []
        if phone and not existing.phone:
            existing.phone = phone
            changed.append('phone')
        if email and not existing.email:
            existing.email = email
            changed.append('email')
        req = _request_text(conv)
        if req and req != existing.request:
            existing.request = req
            changed.append('request')
        if changed:
            existing.save(update_fields=changed + ['updated_at'])
        contact_added = 'phone' in changed or 'email' in changed
        return existing, ('updated' if contact_added else 'same')

    name = (conv.customer_name or conv.wa_contact_name or '')[:150]
    for _ in range(3):
        try:
            with transaction.atomic():
                t = Ticket.objects.create(
                    bot=conv.bot, conversation=conv, number=_next_number(conv.bot),
                    source=source, name=name, phone=phone[:20], email=email,
                    request=_request_text(conv))
            return t, 'new'
        except IntegrityError:
            continue   # ombi lingine limechukua namba hiyo hiyo
    raise RuntimeError('ticket number collision')


def close(ticket):
    if ticket.status == 'closed':
        return False
    ticket.status = 'closed'
    ticket.closed_at = timezone.now()
    ticket.save(update_fields=['status', 'closed_at', 'updated_at'])
    return True


def reopen(ticket):
    if ticket.status == 'open':
        return False
    ticket.status = 'open'
    ticket.closed_at = None
    ticket.save(update_fields=['status', 'closed_at', 'updated_at'])
    return True


# ══════════════════════════════════════════════════════════════
#  MAHALI PA KUUNGANISHA NA INJINI
# ══════════════════════════════════════════════════════════════

def capture_from_web(conv, text):
    """
    Mgeni wa tovuti aliyeokolewa ameandika namba au email?

    Inarudisha jibu la kumthibitishia, au '' kama hakuna ticket iliyoundwa.
    Kabla ya uokoaji hakuna kinachofanyika: namba inayotajwa kwenye
    mazungumzo ya kawaida (oda, `collect_phone`) si ombi la kutafutwa.
    """
    from . import livechat, widget_settings as ws
    if not livechat.is_web(conv):
        return ''
    meta = conv.metadata or {}
    rescued = parse_datetime(meta.get('rescued_at') or meta.get('rescued_for') or '')
    if not rescued or timezone.now() - rescued > RESCUE_WINDOW:
        return ''
    phone, email = extract_contact(text)
    if not (phone or email):
        return ''
    source = 'offline' if meta.get('rescued_offline') else 'rescue'
    ticket, state = create(conv, source, phone=phone, email=email)
    if state == 'same':
        return ''   # namba ile ile tena: bot ijibu kama kawaida
    bot = conv.bot
    lng = ws.lang(bot)
    words = contact_words(phone, email, lng)
    if state == 'new':
        _tell_owner(ticket)
    if ws.is_open(bot):
        return ws.server_text(bot, 'ticket_saved', contact=words, number=ticket.number)
    return ws.server_text(bot, 'ticket_saved_offline', contact=words,
                          number=ticket.number, hours=ws.hours_label(bot, lng))


def whatsapp_offline(conv):
    """
    Mteja wa WhatsApp ameomba muhudumu nje ya saa za kazi.

    Inarudisha jibu la kumpa (badala ya "atakujibu hivi punde"), au '' kama
    timu iko kazini au saa za kazi hazijawekwa.
    """
    from . import livechat, widget_settings as ws
    bot = conv.bot
    if livechat.is_web(conv) or ws.is_open(bot):
        return ''
    ident = conv.customer_phone or ''
    phone = '' if len(ident) >= 15 else ident   # LID si namba ya simu
    ticket, _ = create(conv, 'whatsapp', phone=phone)
    return ws.server_text(bot, 'ticket_whatsapp', lng='sw', number=ticket.number,
                          hours=ws.hours_label(bot, 'sw'))


def _tell_owner(ticket):
    """Taarifa moja kwa mmiliki: ticket mpya ya mgeni wa tovuti."""
    bot = ticket.bot
    if not (bot.notify_handoff and bot.owner_whatsapp):
        return
    from . import livechat
    who = ticket.name or 'Mgeni wa tovuti'
    contact = ' · '.join(x for x in (ticket.phone, ticket.email) if x)
    lines = [f"🎫 *Ticket #{ticket.number}*: {who}", contact]
    if ticket.request:
        lines += ["", f"_Anachotaka:_ {ticket.request[:300]}"]
    lines += ["", "Ukishamhudumia, andika: `funga " + str(ticket.number) + "`"]
    if ticket.conversation and livechat.is_web(ticket.conversation):
        lines.append(f"Kumjibu kwenye chat: `jibu {livechat.short_ref(ticket.conversation)} ujumbe`")
    try:
        from .bridge import BaileysHandler, is_configured
        if is_configured():
            BaileysHandler(bot).send_text(bot.owner_whatsapp, "\n".join(lines))
    except Exception:
        logger.exception('[%s] taarifa ya ticket kwa mmiliki imeshindwa', bot.session_name)


# ══════════════════════════════════════════════════════════════
#  AMRI ZA MMILIKI (WhatsApp)
# ══════════════════════════════════════════════════════════════

def handle_owner_command(bot, wa, from_phone, text):
    """`tiketi` na `funga 12`. Inarudisha True kama ilikuwa amri."""
    from .models import Ticket
    parts = (text or '').strip().lower().split()
    if not parts:
        return False
    first = parts[0]

    if first in CMD_LIST and len(parts) == 1:
        rows = list(Ticket.objects.filter(bot=bot, status='open').order_by('created_at')[:10])
        if not rows:
            wa.send_text(from_phone, "Hakuna ticket iliyo wazi. 👍")
            return True
        total = Ticket.objects.filter(bot=bot, status='open').count()
        lines = [f"*Ticket zilizo wazi ({total})*", ""]
        for t in rows:
            contact = ' · '.join(x for x in (t.phone, t.email) if x) or 'hakuna mawasiliano'
            lines.append(f"#{t.number} *{t.name or 'Mteja'}*: {contact}")
            if t.request:
                lines.append(f"  {t.request.splitlines()[-1][:80]}")
        lines += ["", "Ukishamhudumia mteja, andika `funga <namba>`."]
        wa.send_text(from_phone, "\n".join(lines))
        return True

    if first in CMD_CLOSE and len(parts) == 2:
        raw = parts[1].lstrip('#')
        if not raw.isdigit() or len(raw) > 6:
            return False   # si namba ya ticket (labda "funga duka")
        t = Ticket.objects.filter(bot=bot, number=int(raw)).first()
        if not t:
            wa.send_text(from_phone, f"Sijaipata ticket #{raw}.")
        elif close(t):
            wa.send_text(from_phone, f"Ticket #{t.number} imefungwa. ✅")
        else:
            wa.send_text(from_phone, f"Ticket #{t.number} ilikuwa imeshafungwa.")
        return True

    return False


# ══════════════════════════════════════════════════════════════
#  DASHBOARD
# ══════════════════════════════════════════════════════════════

def decorate(rows):
    """Viungo vya kumfikia mteja: simu, WhatsApp, email."""
    for t in rows:
        digits = re.sub(r'\D', '', t.phone or '')
        if digits.startswith('0') and len(digits) == 10:
            digits = '255' + digits[1:]
        t.tel = ('+' + digits) if digits else ''
        t.wa_link = f'https://wa.me/{digits}' if digits else ''
        t.mail_link = f'mailto:{t.email}' if t.email else ''
    return rows
