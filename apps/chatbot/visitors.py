"""
Wageni walio mtandaoni kwenye tovuti ya mmiliki (hatua 5 ya tawk.to).

Kidirisha kinatuma ishara (`web_seen`) mgeni anapofungua ukurasa na kila
dakika ukurasa ukiwa wazi mbele yake. Hapa tunahifadhi ukurasa alioko,
alikotoka na kurasa ngapi ameona, kwenye `WebVisitor`. Mgeni ambaye
ishara yake ya mwisho ni ya dakika 2 zilizopita yuko mtandaoni.

Mmiliki anaweza "kumsalimia" mgeni ambaye hajaandika: ujumbe wake
unakuwa jibu la binadamu (`livechat.human_reply`) kwenye mazungumzo ya
mgeni huyo, na kidirisha kinauonyesha juu ya kitufe cha chat.
"""
import random
import re
from datetime import timedelta
from urllib.parse import urlsplit

from django.db import IntegrityError, transaction
from django.utils import timezone

ONLINE_SECONDS = 120          # ishara inakuja kila sek 60 ukurasa ukiwa wazi
NEW_SESSION_MINUTES = 30      # pengo zaidi ya hili = ziara mpya
KEEP_DAYS = 30
LIST_LIMIT = 100

# Salamu inayojazwa kwenye kisanduku cha "Say hi" (mmiliki anaweza kuibadilisha)
SAY_HI = {
    'sw': 'Habari! 👋 Karibu. Kuna kitu naweza kukusaidia?',
    'en': 'Hi! 👋 Welcome. Is there anything I can help you with?',
}


def clean_url(url):
    """Anwani bila ?query wala #hash (tokeni na taarifa binafsi hukaa huko)."""
    url = str(url or '').strip()
    try:
        p = urlsplit(url)
    except ValueError:
        return ''
    if p.scheme not in ('http', 'https') or not p.netloc:
        return ''
    return f'{p.scheme}://{p.netloc}{p.path}'[:500]


def ref_host(ref, own_host=''):
    """Host ya alikotoka (google.com). Tupu kama ni tovuti ile ile."""
    try:
        host = (urlsplit(str(ref or '')).hostname or '').lower()
    except ValueError:
        return ''
    if host.startswith('www.'):
        host = host[4:]
    own = (own_host or '').lower()
    if own.startswith('www.'):
        own = own[4:]
    if not host or host == own:
        return ''
    return host[:200]


def record(bot, key, url, title='', ref='', mobile=False, now=None):
    """Mgeni yuko kwenye ukurasa huu sasa. Inarudisha `WebVisitor`."""
    from .models import WebVisitor

    now = now or timezone.now()
    page = clean_url(url)
    host = urlsplit(page).hostname or '' if page else ''
    title = ' '.join(str(title or '').split())[:200]
    source = ref_host(ref, host)
    device = 'mobile' if mobile else 'desktop'

    v = WebVisitor.objects.filter(bot=bot, key=key).first()
    if v is None:
        try:
            with transaction.atomic():
                v = WebVisitor.objects.create(
                    bot=bot, key=key, page_url=page, page_title=title, referrer=source,
                    device=device, session_start=now, last_seen=now)
        except IntegrityError:
            v = WebVisitor.objects.get(bot=bot, key=key)
        else:
            _prune(bot, now)
            return v

    fields = ['last_seen']
    if now - v.last_seen > timedelta(minutes=NEW_SESSION_MINUTES):
        # Ziara mpya: hesabu upya kurasa na muda, na alikotoka
        v.visits += 1
        v.pages = 1
        v.session_start = now
        v.referrer = source
        fields += ['visits', 'pages', 'session_start', 'referrer']
    elif page and page != v.page_url:
        v.pages += 1
        fields.append('pages')
    if page and (page != v.page_url or title != v.page_title):
        v.page_url, v.page_title = page, title
        fields += ['page_url', 'page_title']
    if device != v.device:
        v.device = device
        fields.append('device')
    v.last_seen = now
    v.save(update_fields=fields)
    return v


def _prune(bot, now):
    """Mara moja kati ya 50: futa wageni wa zamani wa bot hii."""
    if random.random() < 0.02:
        bot.web_visitors.filter(last_seen__lt=now - timedelta(days=KEEP_DAYS)).delete()


def _bot_ids(bot):
    """Bot moja (BotConfig) au orodha ya bot ids (bot zote za akaunti)."""
    if isinstance(bot, (list, tuple, set)):
        return [str(b) for b in bot]
    return [str(bot.pk)]


def online(bot, now=None):
    """
    Wageni walio mtandaoni sasa, pamoja na mazungumzo yao (kama yapo).
    `bot` ni BotConfig au orodha ya bot ids: akaunti yenye bot zaidi ya moja
    inaona wageni wa tovuti zake zote (William Des 21 2026: tovuti ilitumia bot
    moja, dashibodi ilikuwa kwenye nyingine, orodha ikasema hakuna mtu).
    """
    from .models import Conversation, WebVisitor

    now = now or timezone.now()
    ids = _bot_ids(bot)
    rows = list(WebVisitor.objects.select_related('bot').filter(bot_id__in=ids,
                                          last_seen__gte=now - timedelta(seconds=ONLINE_SECONDS))
                .order_by('-session_start')[:LIST_LIMIT])
    convs = {(str(c.bot_id), c.customer_phone): c for c in
             Conversation.objects.filter(bot_id__in=ids, customer_phone__in=[v.key for v in rows])}
    for v in rows:
        v.conv = convs.get((str(v.bot_id), v.key))
        v.ref = v.key[-6:]
        v.minutes = max(0, int((now - v.session_start).total_seconds() // 60))
        v.path = urlsplit(v.page_url).path or '/' if v.page_url else ''
        c = v.conv
        v.state = ('waiting' if c and c.is_human_handoff and not _replied(c)
                   else 'live' if c and c.is_human_handoff
                   else 'chatted' if c and c.message_count
                   else '')
    return rows


def _replied(conv):
    from . import livechat
    return livechat.human_is_live(conv)


def counts(bot, now=None):
    """Walio mtandaoni sasa na waliokuja leo (saa za Dar)."""
    now = now or timezone.now()
    start = timezone.localtime(now).replace(hour=0, minute=0, second=0, microsecond=0)
    from django.db.models import Count, Q
    # Hesabu zote mbili kwa swali moja
    from .models import WebVisitor
    return WebVisitor.objects.filter(bot_id__in=_bot_ids(bot)).aggregate(
        online=Count('pk', filter=Q(last_seen__gte=now - timedelta(seconds=ONLINE_SECONDS))),
        today=Count('pk', filter=Q(last_seen__gte=start)))


def invite(bot, key, text):
    """
    Mmiliki anamsalimia mgeni (hata kama hajaandika). Inarudisha (conv, kosa).
    Mazungumzo yanaundwa kama hayapo, kisha ni jibu la binadamu la kawaida.
    """
    from .models import Conversation
    from . import livechat

    key = re.sub(r'[^a-zA-Z0-9]', '', str(key or ''))[:20]
    if not key.startswith('w') or not bot.web_visitors.filter(key=key).exists():
        return None, 'This visitor has left.'
    text = (text or '').strip()
    if not text:
        return None, 'Write a message first.'
    conv, _ = Conversation.objects.get_or_create(
        bot=bot, customer_phone=key,
        defaults={'metadata': {'state': 'chat'}})
    # Salamu ile ile mara mbili inaonekana kama kosa kwa mgeni (ilitokea
    # Des 21: "Say hi" ilibonyezwa tena baada ya mazungumzo kuanza).
    since = timezone.now() - timedelta(hours=12)
    if conv.messages.filter(role='assistant', ai_model=livechat.HUMAN, content=text,
                            created_at__gte=since).exists():
        return None, 'You already sent this greeting to this visitor.'
    msg, err = livechat.human_reply(conv, text, via='visitors')
    if err:
        return None, err
    return conv, ''
