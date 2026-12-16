"""
Dawati la Jamii — timu ya blog inatafuta changamoto za watu wa Tanzania.

William (16 Des 2026): timu ya blog "iangalie jamii inapitia changamoto gani au
kitu gani kinapaswa kutatuliwa au kitu gani kitateka hisia za watu wengi".

Mara mbili kwa wiki (Jumanne na Ijumaa, saa za Tanzania):

  1. ISHARA — inasoma vyanzo vya BURE vinavyoonyesha watu wanazungumza nini:
       • Google Trends Tanzania (vitu vinavyotafutwa zaidi leo)
       • Google News kwa Kiswahili (utapeli, M-Pesa, simu, ajira, intaneti…)
       • BBC Swahili
       • Feeds za ziada kwenye DAWATI_EXTRA_FEEDS (mf. RSS ya JamiiForums)
       • Maswali ambayo JamiiBot ya JamiiTek haikuweza kuyajibu (namba zinaondolewa)
       • Comments za watu kwenye ukurasa wa Facebook wa JamiiTek (majina hayatumwi)
  2. MADA — AI inachagua mada 3: tatizo halisi, kwa nini linagusa watu, aina ya
     makala (kisa / jinsi-ya / onyo), huduma ya JamiiTek inayohusiana, na vyanzo
     rasmi vya kuthibitisha hatua.
  3. RASIMU — mada ya kwanza inaandikwa kama makala ya Kiswahili: kisa cha mfano
     (kimeandikwa wazi kuwa ni mfano) + hatua za vitendo. Ina EDITOR_MARKER, kwa
     hiyo HAIWEZI kuchapishwa mpaka hatua zikaguliwe dhidi ya vyanzo rasmi.
  4. KAZI — William anapata kazi ya Grace "Mada 3 za jamii" kwenye panel, yenye
     mada zote tatu na link ya rasimu.

Haichapishi chochote yenyewe. Ikichapishwa, Grace anaandaa kionjo chake (grace._vionjo).

Inaitwa na /tasks/news/ (thread ya nyuma), au:
    python manage.py dawati_jamii [--force]
"""
import calendar
import logging
import os
import re
from datetime import datetime, timedelta, timezone as dt_tz
from urllib.parse import quote_plus

from django.utils import timezone

logger = logging.getLogger(__name__)

DAYS = {1, 4}                 # Jumanne, Ijumaa
KEY_PREFIX = 'jamii:'         # BlogPost.source_name
CATEGORY_SLUG = 'jamii'
CATEGORY_NAME = 'Jamii na Teknolojia'
SIGNAL_HOURS = 96
MAX_PER_FEED = 12
MAX_SIGNALS = 70

GOOGLE_NEWS_QUERIES = (
    'utapeli mtandaoni', 'M-Pesa', 'simu imeibiwa', 'WhatsApp', 'ajira vijana',
    'intaneti bando', 'biashara ndogo', 'TCRA', 'NIDA', 'mikopo mtandaoni',
)


def default_feeds():
    feeds = ['https://trends.google.com/trending/rss?geo=TZ',
             'https://feeds.bbci.co.uk/swahili/rss.xml']
    feeds += [f'https://news.google.com/rss/search?q={quote_plus(q)}&hl=sw&gl=TZ&ceid=TZ:sw'
              for q in GOOGLE_NEWS_QUERIES]
    extra = [u.strip() for u in os.getenv('DAWATI_EXTRA_FEEDS', '').split(',') if u.strip()]
    return feeds + extra


# ─────────────────────────────────────────────
# 1. ISHARA
# ─────────────────────────────────────────────
_PHONE = re.compile(r'(\+?\d[\d\s-]{6,}\d)')


def _scrub(text, limit=220):
    """Ondoa namba za simu/akaunti na nafasi nyingi — hakuna taarifa binafsi kwa AI."""
    text = re.sub(r'<[^>]+>', ' ', text or '')
    text = _PHONE.sub('[namba]', text)
    text = re.sub(r'\S+@\S+', '[email]', text)
    return ' '.join(text.split())[:limit]


def _entry_time(entry):
    for k in ('published_parsed', 'updated_parsed'):
        if entry.get(k):
            try:
                return datetime.fromtimestamp(calendar.timegm(entry[k]), tz=dt_tz.utc)
            except Exception:
                return None
    return None


def feed_signals(feeds=None, hours=SIGNAL_HOURS, parse=None):
    """Vichwa vya karibuni kutoka RSS. Feed ikishindwa inarukwa kimya."""
    if parse is None:
        try:
            import feedparser
        except ImportError:
            logger.error('feedparser haijafungwa')
            return []
        parse = feedparser.parse
    cutoff = timezone.now() - timedelta(hours=hours)
    out, seen = [], set()
    for url in feeds if feeds is not None else default_feeds():
        try:
            parsed = parse(url)
        except Exception:
            logger.warning('Dawati la Jamii: feed imeshindikana %s', url)
            continue
        source = 'Google Trends TZ' if 'trends.google' in url else (
            (parsed.feed.get('title') if getattr(parsed, 'feed', None) else '') or url.split('/')[2])
        for e in list(getattr(parsed, 'entries', []) or [])[:MAX_PER_FEED]:
            title = _scrub(e.get('title'), 160)
            if not title or title.lower() in seen:
                continue
            when = _entry_time(e)
            if when and when < cutoff:
                continue
            seen.add(title.lower())
            traffic = e.get('ht_approx_traffic') or ''
            out.append({'source': source, 'text': title + (f' ({traffic} searches)' if traffic else '')})
    return out


def bot_signals(days=30, limit=15):
    """Maswali ambayo JamiiBot ya JamiiTek ilishindwa kuyajibu (bot za wateja haziguswi)."""
    try:
        from apps.chatbot.models import KnowledgeGap
        from apps.wafanyakazi.ibrahimu import bots
        since = timezone.now() - timedelta(days=days)
        gaps = (KnowledgeGap.objects.filter(bot__in=bots(), last_asked_at__gte=since)
                .order_by('-times_asked')[:limit])
        return [{'source': 'JamiiBot (swali lisilojibiwa)',
                 'text': _scrub(g.question) + (f' (mara {g.times_asked})' if g.times_asked > 1 else '')}
                for g in gaps if (g.question or '').strip()]
    except Exception:
        logger.exception('Dawati la Jamii: maswali ya JamiiBot')
        return []


def comment_signals(days=14, limit=15):
    """Comments za watu kwenye ukurasa wa Facebook wa JamiiTek (bila majina)."""
    try:
        from apps.wafanyakazi import facebook
        if not facebook.is_configured():
            return []
        since = timezone.now() - timedelta(days=days)
        return [{'source': 'Comment Facebook ya JamiiTek', 'text': _scrub(c['message'])}
                for c in facebook.new_comments(since, limit=limit)]
    except Exception:
        logger.exception('Dawati la Jamii: comments za Facebook')
        return []


def gather_signals(feeds=None, parse=None):
    signals = bot_signals() + comment_signals() + feed_signals(feeds, parse=parse)
    return signals[:MAX_SIGNALS]


# ─────────────────────────────────────────────
# 2. MADA
# ─────────────────────────────────────────────
SERVICES = ('JamiiBot (chatbot ya WhatsApp ya biashara)', 'tovuti za biashara na web builder',
            'domain na email za biashara', 'JamiiLite (programu ya WiFi ya biashara)',
            'mifumo na apps za biashara', 'hakuna — elimu kwa jamii tu')

_PICK_SYS = """Wewe ni mhariri wa blog ya JamiiTek (Dar es Salaam). Blog inaandika makala za
Kiswahili zinazowasaidia Watanzania wa kawaida na wafanyabiashara wadogo na matatizo ya
teknolojia na maisha ya kidijitali: utapeli, simu, M-Pesa, WhatsApp, ajira mtandaoni,
biashara ndogo, usalama wa akaunti, intaneti.

Kutoka kwenye ISHARA ulizopewa (kinachotafutwa, habari, maswali ya watu), chagua MADA 3
ambazo:
  • ni tatizo halisi ambalo watu wengi Tanzania wanalipitia SASA;
  • makala inaweza kumsaidia mtu kwa vitendo (hatua anazoweza kufanya leo);
  • zinagusa hisia (hofu, hasara, matumaini, aibu, fahari) bila kutia chumvi;
  • si siasa, si udaku, si habari za mtu binafsi, si dini;
  • hazirudii makala zilizopo kwenye orodha ya VICHWA VILIVYOPO.

Rudisha JSON pekee:
{"topics": [{"mada": "...", "tatizo": "...", "kwa_nini_inagusa": "...",
  "aina": "kisa|jinsi-ya|onyo", "ishara": ["..."], "huduma": "...",
  "vyanzo_rasmi": ["..."], "kichwa_pendekezo": "..."}]}
"huduma" ni moja ya hizi: """ + '; '.join(SERVICES) + """.
"vyanzo_rasmi" ni taasisi au kurasa rasmi za kuthibitisha hatua (mf. TCRA, Vodacom M-Pesa,
WhatsApp Help Center, Apple Support, Polisi Tanzania) — usibuni link."""


def pick_topics(signals, existing_titles, client=None):
    """Rudisha orodha ya mada (dict) — tupu AI ikishindwa."""
    from apps.news_blog import _chat, _json
    if client is None:
        from apps.blog_ai import _client
        client = _client()
    if client is None or not signals:
        return []
    user = ('ISHARA:\n' + '\n'.join(f"- [{s['source']}] {s['text']}" for s in signals)
            + '\n\nVICHWA VILIVYOPO (usivirudie):\n'
            + '\n'.join(f'- {t}' for t in existing_titles[:80])
            + '\n\nChagua mada 3 sasa. JSON pekee.')
    try:
        raw = _chat(client, temperature=0.7, max_tokens=1600,
                    messages=[{'role': 'system', 'content': _PICK_SYS},
                              {'role': 'user', 'content': user}])
        data = _json(raw) or {}
    except Exception:
        logger.exception('Dawati la Jamii: kuchagua mada')
        return []
    topics = []
    for t in (data.get('topics') or [])[:3]:
        if isinstance(t, dict) and (t.get('mada') or '').strip():
            topics.append({k: t.get(k) for k in ('mada', 'tatizo', 'kwa_nini_inagusa', 'aina', 'ishara',
                                                 'huduma', 'vyanzo_rasmi', 'kichwa_pendekezo')})
    return topics


# ─────────────────────────────────────────────
# 3. RASIMU
# ─────────────────────────────────────────────
_WRITE_SYS = """Wewe ni mwandishi wa blog ya JamiiTek. Andika makala ya Kiswahili fasaha kwa
Mtanzania wa kawaida, kwa sauti ya mtu anayesimulia na kusaidia.

Muundo wa makala:
  1. Kisa kifupi cha mfano (mtu wa kubuni, mahali na hali halisi ya Tanzania) kinachoonyesha
     tatizo. Sema wazi kwa sentensi moja kuwa ni kisa cha mfano.
  2. Kwa nini hili linatokea (kwa lugha rahisi).
  3. Hatua za vitendo, zenye namba, anazoweza kufanya leo.
  4. Makosa ya kuepuka.
  5. Hitimisho la kutia moyo. Kama huduma ya JamiiTek inahusika kweli, itaje kwa sentensi
     moja tu, bila kuuza kwa nguvu.

Sheria: usibuni takwimu, bei, sheria, namba za simu za taasisi wala nukuu. Kama hatua inategemea
taasisi (TCRA, M-Pesa, WhatsApp…), iandike kwa ujumla; mhariri ataithibitisha.
Body ni HTML rahisi (<p>, <h2>, <ol>, <ul>, <li>, <strong>) bila <h1>.

Rudisha JSON pekee: {"title": "...", "excerpt": "...(herufi 150-300)", "body": "<p>...</p>",
"meta_title": "...(≤60)", "meta_description": "...(≤155)", "focus_keyword": "...", "tags": ["..."]}"""


def write_article(topic, client=None):
    """Rudisha dict ya makala, au None."""
    from apps.blog_ai import _clean_html
    from apps.news_blog import _chat, _json, _slug
    if client is None:
        from apps.blog_ai import _client
        client = _client()
    if client is None:
        return None
    user = (f"MADA: {topic.get('mada')}\nTATIZO: {topic.get('tatizo')}\n"
            f"KWA NINI INAGUSA: {topic.get('kwa_nini_inagusa')}\nAINA: {topic.get('aina')}\n"
            f"KICHWA CHA KUANZIA: {topic.get('kichwa_pendekezo') or ''}\n"
            f"HUDUMA YA JAMIITEK INAYOHUSIKA: {topic.get('huduma') or 'hakuna'}\n\n"
            'Andika makala sasa. JSON pekee.')
    try:
        raw = _chat(client, temperature=0.75, max_tokens=3000,
                    messages=[{'role': 'system', 'content': _WRITE_SYS},
                              {'role': 'user', 'content': user}])
        data = _json(raw) or {}
    except Exception:
        logger.exception('Dawati la Jamii: kuandika makala')
        return None
    title = (data.get('title') or '').strip()[:200]
    body = (data.get('body') or '').strip()
    if not title or not body:
        return None
    tags = data.get('tags') or []
    if isinstance(tags, list):
        tags = ', '.join(str(t) for t in tags[:6])
    return {
        'title': title, 'slug': _slug(title), 'excerpt': (data.get('excerpt') or '').strip()[:320],
        'body': _clean_html(body), 'meta_title': (data.get('meta_title') or '').strip()[:70],
        'meta_description': (data.get('meta_description') or '').strip()[:170],
        'focus_keyword': (data.get('focus_keyword') or title).strip()[:100], 'tags': tags,
    }


def editor_block(topic):
    """Sehemu ya mhariri: makala haichapishiki mpaka hatua zithibitishwe na sehemu hii ifutwe."""
    from django.utils.html import escape
    from apps.models import EDITOR_MARKER
    sources = [s for s in (topic.get('vyanzo_rasmi') or []) if str(s).strip()]
    signals = [s for s in (topic.get('ishara') or []) if str(s).strip()]
    return (
        '<h2>Kwa mhariri (futa kabla ya kuchapisha)</h2>\n'
        f'<p>{EDITOR_MARKER} Thibitisha kila hatua dhidi ya vyanzo rasmi hapa chini, rekebisha '
        'kisichokuwa sahihi, kisha futa sehemu hii yote.</p>\n'
        + ('<p><strong>Vyanzo rasmi vya kukagua:</strong></p>\n<ul>'
           + ''.join(f'<li>{escape(str(s)[:200])}</li>' for s in sources[:6]) + '</ul>\n' if sources else '')
        + ('<p><strong>Ishara zilizoleta mada hii:</strong></p>\n<ul>'
           + ''.join(f'<li>{escape(str(s)[:200])}</li>' for s in signals[:6]) + '</ul>\n' if signals else '')
    )


# ─────────────────────────────────────────────
# 4. KUENDESHA
# ─────────────────────────────────────────────
def is_desk_day(now=None):
    now = now or timezone.localtime()
    return now.weekday() in DAYS


def already_ran_today(now=None):
    from apps.wafanyakazi.models import Kazi
    now = now or timezone.localtime()
    return Kazi.objects.filter(key=f'grace:jamii:{now.date().isoformat()}').exists()


def _topic_lines(topics):
    lines = []
    for i, t in enumerate(topics, 1):
        lines.append(f"{i}. {t.get('mada')}: {t.get('tatizo') or ''} "
                     f"Inagusa kwa sababu: {t.get('kwa_nini_inagusa') or ''} "
                     f"(aina: {t.get('aina') or '-'}; huduma: {t.get('huduma') or '-'})")
    return '\n'.join(lines)


def run(force=False, feeds=None, parse=None, client=None):
    """
    Rudisha {'topics': [...], 'post': BlogPost|None, 'kazi': Kazi|None, 'skipped': str|None}.
    """
    from apps.models import BlogCategory, BlogPost
    from apps.news_blog import _unique_slug
    from apps.wafanyakazi.board import found, site

    now = timezone.localtime()
    empty = {'topics': [], 'post': None, 'kazi': None}
    if not force and not is_desk_day(now):
        return {**empty, 'skipped': f'si siku ya dawati ({now:%A})'}
    if not force and already_ran_today(now):
        return {**empty, 'skipped': 'tayari leo'}

    signals = gather_signals(feeds, parse=parse)
    if not signals:
        return {**empty, 'skipped': 'hakuna ishara (feeds zote zimeshindikana)'}
    titles = list(BlogPost.objects.order_by('-created_at').values_list('title', flat=True)[:120])
    topics = pick_topics(signals, titles, client=client)
    if not topics:
        return {**empty, 'skipped': 'AI haikuchagua mada'}

    post = None
    art = write_article(topics[0], client=client)
    if art:
        cat, _ = BlogCategory.objects.get_or_create(slug=CATEGORY_SLUG, defaults={'name': CATEGORY_NAME})
        post = BlogPost.objects.create(
            title=art['title'], slug=_unique_slug(BlogPost, art['slug']), category=cat,
            excerpt=art['excerpt'], body=art['body'] + '\n' + editor_block(topics[0]),
            meta_title=art['meta_title'], meta_description=art['meta_description'],
            focus_keyword=art['focus_keyword'], author_name='JamiiTek',
            status='draft', is_news=False,
            source_name=f"{KEY_PREFIX}{now.date().isoformat()}"[:120],
        )

    link = site(f'/admin/apps/blogpost/{post.pk}/change/') if post else ''
    detail = (_topic_lines(topics)
              + (f'\n\nRasimu ya mada ya 1: "{post.title}" — ikague, thibitisha hatua, futa sehemu '
                 'ya mhariri, kisha ichapishe. Grace ataandaa kionjo chake.' if post else
                 '\n\nRasimu haikuandikwa leo — chagua mada uiandike, au subiri zamu ijayo.'))
    kazi, _ = found('grace', f'grace:jamii:{now.date().isoformat()}', 'Mada 3 za jamii za kuandika',
                    priority=2, detail=detail[:2000], link=link)
    logger.info('Dawati la Jamii: mada %d, rasimu %s', len(topics), post.pk if post else '-')
    return {'topics': topics, 'post': post, 'kazi': kazi, 'skipped': None}
