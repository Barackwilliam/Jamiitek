"""
Inbox moja — mazungumzo ya tovuti na WhatsApp sehemu moja (hatua 2).

Kama tawk.to: mmiliki anaona kila mteja, anaweka tag na maelezo yake
mwenyewe, anaweza kumzuia (ban) mtu anayesumbua, na ana majibu ya haraka
anayoyaingiza kwa "/" kwenye kisanduku cha jibu.

Taarifa zote hapa ni za mmiliki tu: mteja hazioni, na bot haizitumii
kwenye majibu yake.
"""
import re

from django.utils import timezone

from . import livechat

MAX_TAGS = 8
MAX_TAG_LEN = 24
MAX_NOTES = 2000
MAX_QUICK = 30
MAX_QUICK_KEY = 20
MAX_QUICK_TEXT = 1000

# Inbox inaonyesha mazungumzo ya karibuni tu. Ukurasa wenye maelfu ya
# safu ungekuwa mzito kwenye simu, na utafutaji uko upande wa browser.
LIST_LIMIT = 300

_TAG_RE = re.compile(r'[^\w\- ]+', re.UNICODE)
_KEY_RE = re.compile(r'[^a-z0-9\-_]+')


# ══════════════════════════════════════════════════════════════
#  MAZUNGUMZO: kituo, tag, maelezo, ban
# ══════════════════════════════════════════════════════════════

def channel(conv):
    return 'web' if livechat.is_web(conv) else 'whatsapp'


def with_last_message(qs):
    """
    Ongeza `last_text` na `last_role` (ujumbe wa mwisho) kwa swali moja,
    badala ya kuuliza database mara moja kwa kila safu.
    """
    from django.db.models import OuterRef, Subquery
    from .models import Message
    last = (Message.objects.filter(conversation=OuterRef('pk'))
            .exclude(role='system').order_by('-created_at'))
    return qs.annotate(last_text=Subquery(last.values('content')[:1]),
                       last_role=Subquery(last.values('role')[:1]))


def decorate(convs):
    """Ongeza `channel` na `ref` kwa kila mazungumzo, kwa ajili ya template."""
    out = []
    for c in convs:
        c.channel = channel(c)
        c.ref = livechat.short_ref(c) if c.channel == 'web' else c.customer_phone
        out.append(c)
    return out


def clean_tags(raw):
    """
    Tag kutoka kwa mmiliki: orodha au maandishi yenye koma.
    Herufi ndogo, bila alama za ajabu, bila kurudiwa, upeo `MAX_TAGS`.
    """
    if isinstance(raw, str):
        raw = raw.split(',')
    tags = []
    for t in raw or []:
        t = _TAG_RE.sub('', str(t)).strip().lower()
        t = re.sub(r'\s+', ' ', t)[:MAX_TAG_LEN].strip()
        if t and t not in tags:
            tags.append(t)
        if len(tags) >= MAX_TAGS:
            break
    return tags


def set_tags(conv, raw):
    conv.tags = clean_tags(raw)
    conv.save(update_fields=['tags'])
    return conv.tags


def set_notes(conv, text):
    conv.notes = (text or '').strip()[:MAX_NOTES]
    conv.save(update_fields=['notes'])
    return conv.notes


def ban(conv):
    """
    Zuia mteja. Bot haimjibu tena na mmiliki haarifiwi kuhusu jumbe zake.
    Jumbe zake bado zinahifadhiwa, ili mmiliki aone kinachoendelea.
    Kama alikuwa anasubiri binadamu, hasubiri tena.
    """
    if conv.is_banned:
        return False
    conv.is_banned = True
    conv.banned_at = timezone.now()
    conv.save(update_fields=['is_banned', 'banned_at'])
    conv.resume_bot()   # anatoka kwenye orodha ya wanaosubiri
    return True


def unban(conv):
    if not conv.is_banned:
        return False
    conv.is_banned = False
    conv.banned_at = None
    conv.save(update_fields=['is_banned', 'banned_at'])
    return True


# ══════════════════════════════════════════════════════════════
#  MAJIBU YA HARAKA
# ══════════════════════════════════════════════════════════════

def quick_replies(bot):
    """Orodha safi ya majibu ya haraka ya bot hii (data ya zamani ikiwa mbovu, inarukwa)."""
    out = []
    for q in bot.quick_replies or []:
        if isinstance(q, dict) and q.get('key') and q.get('text'):
            out.append({'key': str(q['key']), 'text': str(q['text'])})
    return out


def clean_key(raw):
    key = (raw or '').strip().lower().lstrip('/').replace(' ', '-')
    return _KEY_RE.sub('', key)[:MAX_QUICK_KEY]


def save_quick_reply(bot, key, text):
    """
    Ongeza au badilisha jibu la haraka. Inarudisha (orodha, kosa).
    Kosa ni kwa Kiingereza: linaonekana kwenye dashboard.
    """
    key = clean_key(key)
    text = (text or '').strip()
    if not key:
        return None, 'Give the reply a short name, like "price".'
    if not text:
        return None, 'Write the reply text.'
    if len(text) > MAX_QUICK_TEXT:
        return None, f'Keep the reply under {MAX_QUICK_TEXT} characters.'
    items = [q for q in quick_replies(bot) if q['key'] != key]
    if len(items) >= MAX_QUICK:
        return None, f'You can save up to {MAX_QUICK} quick replies. Delete one first.'
    items.append({'key': key, 'text': text})
    items.sort(key=lambda q: q['key'])
    bot.quick_replies = items
    bot.save(update_fields=['quick_replies'])
    return items, None


def delete_quick_reply(bot, key):
    key = clean_key(key)
    items = [q for q in quick_replies(bot) if q['key'] != key]
    bot.quick_replies = items
    bot.save(update_fields=['quick_replies'])
    return items
