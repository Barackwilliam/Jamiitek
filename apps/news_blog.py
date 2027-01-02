"""
AI Newsroom — kila siku inakagua habari za TEKNOLOJIA NA BIASHARA (Tanzania,
Afrika Mashariki, dunia), inachagua chache muhimu zaidi (default 5), kisha
inaandika RASIMU (status='draft'). Mhariri LAZIMA aandike sehemu ya
"What this means for Tanzanian businesses" kabla ya kuchapisha — hiyo ndiyo
thamani ya kipekee (original insight) ambayo Google Discover na sera ya Google
dhidi ya "scaled content" zinahitaji. Makala yenye alama EDITOR_MARKER
haiwezi kuchapishwa.

Njia:
  1. fetch_headlines()  — kusanya vichwa vya habari kutoka RSS (TZ + dunia)
  2. select_top()       — Groq inachagua matukio N makubwa kutoka kwenye orodha
  3. source_text()      — maandishi KAMILI ya habari (RSS content au ukurasa wenyewe)
  4. write_article()    — AI inaandika kutoka maandishi kamili tu, kisha check_facts()
                          inaorodhesha sentensi zisizo kwenye chanzo kwa mhariri
  5. unsplash_cover()   — picha inayohusiana kutoka Unsplash
  6. run()              — inaunganisha yote na kutengeneza BlogPost drafts

Usalama:
  • AI inaandika RASIMU tu — hakuna kinachochapishwa bila mmiliki kuthibitisha.
  • Anti-hallucination: AI inapewa habari KAMILI (si kichwa tu), habari yenye
    maandishi mafupi kuliko MIN_SOURCE_CHARS inarukwa, urefu unafuata ukweli
    uliopo, temperature ni ndogo, link ya chanzo inawekwa na code (si AI), na
    sentensi zisizo kwenye chanzo zinaonyeshwa kwa mhariri. (Des 14 2026 rasimu
    zilibuni "Geneva", mikataba na kanda maalum kwa sababu AI ilipewa kichwa tu.)
  • Kila hatua ina try/except — kushindwa kwa moja hakusimamishi vingine.
"""
import os
import re
import json
import logging
from datetime import timedelta
from html import unescape
from html.parser import HTMLParser

from django.utils import timezone
from django.utils.text import slugify as dj_slugify

logger = logging.getLogger(__name__)

TIMEOUT = 60
MODEL = os.getenv('GROQ_MODEL', 'llama-3.3-70b-versatile')

# ── Vyanzo vya RSS ────────────────────────────────────────
# Dawati kuu: teknolojia + biashara (eneo ambalo JamiiTek ina utaalamu).
# Mpangilio HAUPENDELEI chanzo: vichwa vinachukuliwa kwa zamu (fetch_headlines) na
# chanzo kimoja hakizidi MAX_PER_SOURCE kwa siku (select_top). Zamani TechCabal
# (ya kwanza hapa, huchapisha sana) ilijaza nafasi 40 zote na vingine havikufika kwa AI.
DESK_FEEDS = [
    'https://techcabal.com/feed/',                         # Africa tech & fintech
    'https://techpoint.africa/feed/',
    'https://disrupt-africa.com/feed/',                    # African startups
    'https://allafrica.com/tools/headlines/rdf/tanzania/headlines.rdf',
    'https://dailynews.co.tz/feed/',
    'https://www.mwananchi.co.tz/mw/rss',                  # Tanzania (Kiswahili)
    # The Citizen (Tanzania): link ya RSS inatafutwa kwenye ukurasa wao (discover_feeds),
    # kwa sababu hatuna link iliyothibitishwa na wanaweza kuibadilisha
    'discover:https://www.thecitizen.co.tz/tanzania/business',
    'discover:https://www.thecitizen.co.tz/tanzania',
    'https://feeds.bbci.co.uk/news/technology/rss.xml',
    'https://feeds.bbci.co.uk/news/business/rss.xml',
]
MAX_PER_SOURCE = int(os.getenv('NEWSROOM_MAX_PER_SOURCE', '2') or 2)   # habari za chanzo kimoja kwa siku
DAILY_COUNT = int(os.getenv('NEWSROOM_DAILY', '5') or 5)
DESK_LABEL = 'Tech & Business (Tanzania / East Africa focus)'

# (Feeds za zamani — bado zinapatikana kwa --tz/--world kama utazihitaji)
TZ_FEEDS = [
    'https://allafrica.com/tools/headlines/rdf/tanzania/headlines.rdf',
    'https://dailynews.co.tz/feed/',
    'https://www.mwananchi.co.tz/mw/rss',
    'https://feeds.bbci.co.uk/news/world/africa/rss.xml',
]
WORLD_FEEDS = [
    'https://feeds.bbci.co.uk/news/world/rss.xml',
    'https://www.aljazeera.com/xml/rss/all.xml',
    'https://www.theguardian.com/world/rss',
    'https://rss.dw.com/rdf/rss-en-world',
]

MAX_PER_REGION_TO_AI = 40   # vichwa vingapi tunampa AI kuchagua
MIN_SOURCE_CHARS = 700      # habari fupi kuliko hii haina ukweli wa kutosha → inarukwa
MAX_SOURCE_CHARS = 8000     # kiasi cha habari tunachompa AI


# ─────────────────────────────────────────────
# 1. FETCH HEADLINES (RSS)
# ─────────────────────────────────────────────
def fetch_headlines(feeds, hours=36, limit=MAX_PER_REGION_TO_AI):
    """Kusanya vichwa vya habari vya hivi karibuni kutoka RSS feeds."""
    try:
        import feedparser
    except ImportError:
        logger.error('feedparser haijafungwa — pip install feedparser')
        return []

    cutoff = timezone.now() - timedelta(hours=hours)
    per_feed, seen = [], set()
    LAST_SOURCE_COUNTS.clear()
    urls = expand_feeds(feeds)

    for url in urls:
        items = []
        per_feed.append(items)
        try:
            parsed = feedparser.parse(url)
        except Exception:
            logger.warning('RSS imeshindikana: %s', url)
            continue

        source = (parsed.feed.get('title') if getattr(parsed, 'feed', None) else '') or _domain(url)

        for e in getattr(parsed, 'entries', [])[:30]:
            title = (e.get('title') or '').strip()
            link = (e.get('link') or '').strip()
            if not title or not link or link in seen:
                continue

            # Chuja kwa muda kama tarehe ipo
            dt = None
            for k in ('published_parsed', 'updated_parsed'):
                if e.get(k):
                    try:
                        import calendar
                        from datetime import datetime, timezone as _tz
                        dt = datetime.fromtimestamp(calendar.timegm(e[k]), tz=_tz.utc)
                    except Exception:
                        dt = None
                    break
            if dt and dt < cutoff:
                continue

            summary = re.sub(r'<[^>]+>', '', e.get('summary', '') or '')[:400]
            full = ''
            content = e.get('content') or []
            if content:
                try:
                    full = _html_to_text(content[0].get('value', ''))
                except Exception:
                    full = ''
            seen.add(link)
            items.append({
                'title': title,
                'summary': summary.strip(),
                'full_text': full[:MAX_SOURCE_CHARS],
                'link': link,
                'source': source[:120],
            })

    for url, items in zip(urls, per_feed):
        LAST_SOURCE_COUNTS[_domain(url)] = LAST_SOURCE_COUNTS.get(_domain(url), 0) + len(items)
    logger.info('Newsroom vichwa kwa chanzo: %s', LAST_SOURCE_COUNTS)
    return interleave(per_feed, limit)


# Vichwa vingapi vimepatikana kutoka kila chanzo kwenye run ya mwisho (ripoti kwa mmiliki)
LAST_SOURCE_COUNTS = {}
_RSS_LINK = re.compile(r'<link\b[^>]*>', re.I)


def discover_feeds(page_url, limit=2):
    """Link za RSS ambazo ukurasa unatangaza (<link rel="alternate" type="application/rss+xml">).
    Zinakaa cache siku 1. Ikishindikana → [] (chanzo kinarukwa, vingine vinaendelea)."""
    from urllib.parse import urljoin
    from django.core.cache import cache
    key = 'newsroom:feeds:' + page_url
    found = cache.get(key)
    if found is not None:
        return found
    found = []
    try:
        import requests
        r = requests.get(page_url, timeout=TIMEOUT // 4,
                         headers={'User-Agent': 'Mozilla/5.0 (compatible; JamiiTekNewsroom/1.0)'})
        if r.status_code == 200:
            for tag in _RSS_LINK.findall(r.text[:300_000]):
                low = tag.lower()
                if 'alternate' in low and ('rss' in low or 'atom' in low):
                    m = re.search(r'href=["\']([^"\']+)', tag, re.I)
                    if m:
                        u = urljoin(page_url, unescape(m.group(1)))
                        if u not in found:
                            found.append(u)
    except Exception:
        logger.warning('Kutafuta RSS kumeshindikana: %s', page_url)
    found = found[:limit]
    if not found:
        logger.warning('Hakuna RSS iliyopatikana kwenye %s', page_url)
    cache.set(key, found, 86400 if found else 3600)
    return found


def expand_feeds(feeds):
    """'discover:<ukurasa>' → link za RSS za ukurasa huo; nyingine zinabaki kama zilivyo."""
    out = []
    for f in feeds:
        urls = discover_feeds(f[len('discover:'):]) if f.startswith('discover:') else [f]
        out.extend(u for u in urls if u not in out)
    return out


def interleave(per_feed, limit):
    """Vichwa kwa zamu: cha 1 cha kila chanzo, kisha cha 2... ili chanzo kinachochapisha
    sana kisijaze nafasi zote `limit` kabla vingine havijafika kwa AI."""
    out, i = [], 0
    while len(out) < limit and any(i < len(f) for f in per_feed):
        for f in per_feed:
            if i < len(f):
                out.append(f[i])
                if len(out) >= limit:
                    break
        i += 1
    return out


def cap_per_source(items, n, max_per_source=None):
    """Chagua `n` kwa mpangilio uliopo, chanzo kimoja kisizidi max_per_source.
    Kama hakuna vyanzo vya kutosha, nafasi zinazobaki zinajazwa na zilizorukwa."""
    cap = max_per_source or MAX_PER_SOURCE
    chosen, spare, count = [], [], {}
    for it in items:
        src = (it.get('source') or '').lower()
        if count.get(src, 0) < cap:
            chosen.append(it)
            count[src] = count.get(src, 0) + 1
        else:
            spare.append(it)
        if len(chosen) >= n:
            return chosen
    return (chosen + spare)[:n]


def _domain(url):
    m = re.search(r'https?://([^/]+)/', url + '/')
    return (m.group(1).replace('www.', '') if m else 'source')


# ─────────────────────────────────────────────
# 2. SELECT TOP N (Groq)
# ─────────────────────────────────────────────
_SELECT_SYS = """You are the senior editor of a Tanzanian technology & business
publication read by business owners and entrepreneurs. From a list of headlines
pick the N most important, distinct stories FOR THAT AUDIENCE: technology,
digital economy, mobile money & fintech, telecoms, startups & funding, e-commerce,
AI, cybersecurity, government policy/regulation or economic news that affects
businesses in Tanzania / East Africa. Strongly prefer Tanzania and East Africa;
include a global story only if it clearly affects local businesses.
Skip crime, celebrity, sport, opinion columns and editorials, awards and
ceremonies, tourism and travel news, and politics or diplomacy without a concrete
technology or business impact.
Avoid choosing two headlines about the same event.

Output ONLY valid JSON, no markdown, schema:
{"picks":[{"i": <index int>, "why": "<max 15 words why it's big>"}]}
Return exactly N picks, using the integer index shown for each headline."""


def select_top(headlines, n, region_label):
    """Groq inachagua matukio N makubwa. Rudisha orodha ya headlines dicts."""
    from apps.blog_ai import _client
    client = _client()
    if client is None or not headlines:
        # Fallback: chukua N za kwanza
        return cap_per_source(headlines, n)

    listing = '\n'.join(f'{i}. {h["title"]} — {h["source"]}' for i, h in enumerate(headlines))
    user = (f'Region: {region_label}\nN = {n * 2}\n\nHeadlines:\n{listing}\n\n'
            f'Pick the {n * 2} biggest distinct stories, best first. Prefer a mix of sources '
            f'and Tanzania / East Africa stories. Return ONLY the JSON.')
    try:
        raw = _chat(client, temperature=0.3, max_tokens=700,
                    messages=[{"role": "system", "content": _SELECT_SYS},
                              {"role": "user", "content": user}])
        data = _json(raw)
        picks = (data or {}).get('picks', [])
        chosen, used = [], set()
        for p in picks:
            i = p.get('i')
            if isinstance(i, int) and 0 <= i < len(headlines) and i not in used:
                used.add(i)
                item = dict(headlines[i])
                item['why'] = (p.get('why') or '')[:120]
                chosen.append(item)
            if len(chosen) >= n * 2:
                break
        # Chaguo la AI kwanza, kisha vichwa vingine kwa zamu (kama AI ilichagua chanzo kimoja tu)
        rest = [h for j, h in enumerate(headlines) if j not in used]
        return cap_per_source(chosen + rest, n)
    except Exception:
        logger.exception('select_top imeshindikana')
        return cap_per_source(headlines, n)


# ─────────────────────────────────────────────
# 3. WRITE ARTICLE (Groq)
# ─────────────────────────────────────────────
_WRITE_SYS = """You are a professional news writer for JamiiTek Insights, a
Tanzanian digital publication. Write an ORIGINAL, high-quality news article based
ONLY on the facts in the provided SOURCE TEXT (the full original article). This
is real journalism, not marketing.

STRICT RULES:
1. Output ONLY valid JSON, no markdown fences. Schema:
   {"title","excerpt","body","meta_title","meta_description","focus_keyword","tags","editor_questions"}
2. "body" = clean HTML using ONLY <h2>,<h3>,<p>,<ul>,<li>,<strong>,<blockquote>.
   NO <html>,<head>,<style>,<script>,<img>, no inline styles. 250-700 words:
   only as long as the facts in the source allow. Shorter is better than padding.
3. Every name, title, place, date, number and quote must appear in the SOURCE
   TEXT. Never add a place, date, event, agreement, figure or outcome that the
   source does not state, and never guess ("for example at a ceremony in ...").
   If a detail is not in the source, leave it out. Attribute to the source outlet
   by name in the body. Ignore reader comments if any appear in the source.
4. Write in clear, professional English. Neutral, factual news tone.
5. Structure: strong lead paragraph (who/what/where/why it matters), then
   context and analysis under <h2> subheadings, then what to watch next.
6. "title" = accurate, compelling headline, max 70 chars, include focus keyword.
7. "excerpt" = 1-2 sentence standfirst (max 300 chars).
8. "meta_title" max 60 chars. "meta_description" max 155 chars with keyword.
9. "focus_keyword" = the main search term for this story.
10. "tags" = array of 3-6 short topical tags.
11. Do NOT write analysis of what the story means for Tanzanian businesses —
    a human editor writes that section. Instead return "editor_questions":
    an array of 2-3 short, specific questions the editor could answer in that
    section (e.g. "Will this change mobile money fees for small shops?").
12. Do NOT add a source or "read more" line; it is added automatically.
"""


def write_article(event, region_label, source=None):
    """Rudisha (ok, dict). dict ina title/slug/excerpt/body/meta_*/focus_keyword/tags.

    `source` = maandishi kamili ya habari (source_text). Bila hayo tunaacha:
    kichwa peke yake ndicho kilichofanya AI ibuni ukweli.
    """
    from apps.blog_ai import _client, _clean_html
    client = _client()
    if client is None:
        return False, 'No AI key (GEMINI_API_KEY or GROQ_API_KEY)'

    if source is None:
        source = source_text(event)
    if len(source) < MIN_SOURCE_CHARS:
        return False, f'chanzo kifupi mno ({len(source)} herufi): {event.get("title","")[:80]}'

    user = (
        f'Region focus: {region_label}\n'
        f'Source outlet: {event.get("source","")}\n'
        f'Headline: {event.get("title","")}\n\n'
        f'SOURCE TEXT (the only facts you may use):\n"""\n{source}\n"""\n\n'
        f'Write the news article now. Return ONLY the JSON object.'
    )
    try:
        raw = _chat(client, temperature=0.2, max_tokens=2200,
                    messages=[{"role": "system", "content": _WRITE_SYS},
                              {"role": "user", "content": user}])
        data = _json(raw)
    except Exception as e:
        logger.exception('write_article imeshindikana')
        return False, f'AI error ({type(e).__name__}: {str(e)[:120]})'

    if not data:
        return False, 'AI did not return valid JSON'
    title = (data.get('title') or '').strip()[:200]
    body = (data.get('body') or '').strip()
    if not title or not body:
        return False, 'AI response missing title/body'

    tags = data.get('tags') or []
    if isinstance(tags, list):
        tags = ', '.join(str(t) for t in tags[:6])

    qs = data.get('editor_questions') or []
    if not isinstance(qs, list):
        qs = [str(qs)]
    body = _clean_html(body)
    doubts = check_facts(client, body, source)
    body = (body + _source_line(event)
            + _editor_block([str(q)[:200] for q in qs[:3]], doubts))

    return True, {
        'title': title,
        'slug': _slug(title),
        'excerpt': (data.get('excerpt') or '').strip()[:320],
        'body': body,
        'meta_title': (data.get('meta_title') or '').strip()[:70],
        'meta_description': (data.get('meta_description') or '').strip()[:170],
        'focus_keyword': (data.get('focus_keyword') or title).strip()[:100],
        'tags': tags,
    }


# ─────────────────────────────────────────────
# 4. UNSPLASH COVER
# ─────────────────────────────────────────────
def unsplash_cover(query):
    """Rudisha URL ya picha kutoka Unsplash, au '' ikishindikana."""
    key = os.getenv('UNSPLASH_ACCESS_KEY', '')
    if not key or not query:
        return ''
    try:
        import requests
        r = requests.get(
            'https://api.unsplash.com/search/photos',
            params={'query': query, 'per_page': 1, 'orientation': 'landscape'},
            headers={'Authorization': f'Client-ID {key}'}, timeout=20)
        if r.status_code != 200:
            return ''
        results = r.json().get('results', [])
        if not results:
            return ''
        urls = results[0].get('urls', {})
        return urls.get('regular') or urls.get('full') or urls.get('small') or ''
    except Exception:
        logger.warning('Unsplash imeshindikana kwa: %s', query)
        return ''


# ─────────────────────────────────────────────
# 5. ORCHESTRATE
# ─────────────────────────────────────────────
def run(count=None, tz_count=None, world_count=None):
    """
    Tengeneza rasimu za habari. Rudisha dict:
      {'created': [BlogPost,...], 'skipped': int, 'errors': [str,...]}

    Default: dawati moja la Tech & Business, rasimu `NEWSROOM_DAILY` (5).
    tz_count/world_count (hiari) = mtindo wa zamani wa Tanzania + World News.
    """
    from apps.models import BlogPost, BlogCategory

    created, errors = [], []
    skipped = 0

    if tz_count or world_count:
        tz_cat, _ = BlogCategory.objects.get_or_create(
            slug='tanzania-news', defaults={'name': 'Tanzania News'})
        world_cat, _ = BlogCategory.objects.get_or_create(
            slug='world-news', defaults={'name': 'World News'})
        plan = [
            ('Tanzania', tz_count or 0, tz_cat, TZ_FEEDS),
            ('International', world_count or 0, world_cat, WORLD_FEEDS),
        ]
    else:
        desk_cat, _ = BlogCategory.objects.get_or_create(
            slug='tech-business', defaults={'name': 'Tech & Business'})
        plan = [(DESK_LABEL, count or DAILY_COUNT, desk_cat, DESK_FEEDS)]
    plan = [p for p in plan if p[1] > 0]

    recent_titles = set(
        BlogPost.objects.filter(created_at__gte=timezone.now() - timedelta(days=7))
        .values_list('title', flat=True))

    for label, count, cat, feeds in plan:
        headlines = fetch_headlines(feeds)
        if not headlines:
            errors.append(f'{label}: hakuna vichwa vilivyopatikana')
            continue
        events = select_top(headlines, count, label)

        for ev in events:
            link = ev.get('link', '')
            # Dedup: chanzo kileile au tayari kimeandikwa
            if link and BlogPost.objects.filter(source_url=link).exists():
                skipped += 1
                continue

            ok, art = write_article(ev, label)
            import time as _t; _t.sleep(2)   # pumzi fupi — kikomo cha Groq kwa dakika
            if not ok:
                errors.append(f'{label}: {art}')
                continue
            if art['title'] in recent_titles:
                skipped += 1
                continue

            slug = _unique_slug(BlogPost, art['slug'])
            cover = unsplash_cover(art['focus_keyword'] or art['title'])

            try:
                post = BlogPost.objects.create(
                    title=art['title'], slug=slug, category=cat,
                    excerpt=art['excerpt'], body=art['body'],
                    cover_image=cover,
                    meta_title=art['meta_title'], meta_description=art['meta_description'],
                    focus_keyword=art['focus_keyword'],
                    author_name='JamiiTek Newsroom',
                    status='draft', is_news=True,
                    source_url=link, source_name=ev.get('source', '')[:120],
                )
                created.append(post)
                recent_titles.add(art['title'])
            except Exception as e:
                errors.append(f'{label}: kuunda post kumeshindikana ({type(e).__name__})')

    return {'created': created, 'skipped': skipped, 'errors': errors,
            'sources': dict(LAST_SOURCE_COUNTS)}


def run_and_notify(count=None, tz_count=None, world_count=None):
    """
    Endesha newsroom kisha mjulishe mmiliki KWA VYOVYOTE:
      • zikiandaliwa → email ya kukagua rasimu
      • zisipoandaliwa → email ya ripoti yenye sababu (ili ujue kwa nini)
    Inatumiwa na cron endpoint, management command, na kitufe cha admin.
    """
    from apps.utils import email_notifications as en
    try:
        result = run(count=count, tz_count=tz_count, world_count=world_count)
    except Exception as e:
        logger.exception('AI newsroom run failed')
        result = {'created': [], 'skipped': 0, 'errors': [f'Crash: {type(e).__name__}: {e}']}

    try:
        if result['created']:
            en.send_blog_review_reminder(result['created'])
        else:
            en.send_news_run_report(result)
    except Exception:
        logger.exception('AI newsroom notification failed')

    logger.info('AI newsroom: created=%d skipped=%d errors=%d',
                len(result['created']), result['skipped'], len(result['errors']))
    return result


# ── helpers ───────────────────────────────────
def _editor_block(questions, doubts=None):
    """Sehemu ambayo mhariri LAZIMA aijaze kabla ya kuchapisha.

    `doubts` = sentensi ambazo check_facts() haikuziona kwenye chanzo: mhariri
    azikague au azifute kabla ya kuchapisha.
    """
    from django.utils.html import escape
    from apps.models import EDITOR_MARKER
    items = ''.join(f'<li>{escape(q)}</li>' for q in questions if q.strip())
    warn = ''
    doubts = [d for d in (doubts or []) if str(d).strip()]
    if doubts:
        warn = ('<p><strong>Check before publishing:</strong> these statements may not be '
                'in the source. Fix or delete them, then delete this list.</p>\n<ul>'
                + ''.join(f'<li>{escape(str(d)[:300])}</li>' for d in doubts[:8])
                + '</ul>\n')
    return (
        '<h2>What this means for Tanzanian businesses</h2>\n'
        f'<p>{EDITOR_MARKER} Replace this paragraph with your own analysis: the local '
        'impact, numbers you know, advice for business owners, or your expert view. '
        'Delete this note and the questions below when done.</p>\n'
        + (f'<ul>{items}</ul>\n' if items else '')
        + warn
    )


def _source_line(event):
    """Link ya chanzo — inawekwa na code ili isikosekane wala kubuniwa."""
    from django.utils.html import escape
    link = (event.get('link') or '').strip()
    if not link.startswith(('http://', 'https://')):
        return ''
    name = escape(event.get('source') or _domain(link))
    return (f'<p><strong>Source:</strong> <a href="{escape(link)}" target="_blank" '
            f'rel="noopener">{name}</a></p>\n')


class _PText(HTMLParser):
    """Kusanya maandishi ya <p> (na <article> kama ipo) bila maktaba mpya.

    Inaruka script/style/nav/footer/aside/form/header na kila kipengele chenye
    "comment" kwenye class/id (maoni ya wasomaji si ukweli wa habari).
    """
    SKIP = {'script', 'style', 'nav', 'footer', 'aside', 'form', 'header'}
    VOID = {'br', 'img', 'hr', 'meta', 'link', 'input', 'source', 'wbr', 'col', 'area', 'embed'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.paras, self.article_paras = [], []
        self._stack = []          # [(tag, skip, article)]
        self._buf, self._in_p = [], False

    def _skipping(self):
        return any(x[1] for x in self._stack)

    def _in_article(self):
        return any(x[2] for x in self._stack)

    def handle_starttag(self, tag, attrs):
        if tag in self.VOID:
            return
        cls = ' '.join(v or '' for k, v in attrs if k in ('class', 'id')).lower()
        if tag == 'p':
            self._close_p()
            self._in_p, self._buf = True, []
        self._stack.append((tag, tag in self.SKIP or 'comment' in cls, tag == 'article'))

    def handle_endtag(self, tag):
        if tag == 'p':
            self._close_p()
        if any(x[0] == tag for x in self._stack):
            while self._stack:
                if self._stack.pop()[0] == tag:
                    break

    def _close_p(self):
        if not self._in_p:
            return
        self._in_p = False
        text = re.sub(r'\s+', ' ', ''.join(self._buf)).strip()
        if len(text) >= 40 and not self._skipping():
            self.paras.append(text)
            if self._in_article():
                self.article_paras.append(text)

    def handle_data(self, data):
        if self._in_p and not self._skipping():
            self._buf.append(data)


def _html_to_text(html):
    """HTML ya habari → maandishi safi (aya kwa mstari)."""
    parser = _PText()
    parser.feed(html or '')
    paras = parser.article_paras or parser.paras
    if not paras:      # RSS content isiyo na <p>
        text = re.sub(r'<[^>]+>', ' ', html or '')
        return re.sub(r'\s+', ' ', unescape(text)).strip()
    return '\n'.join(paras)


def fetch_article_text(url):
    """Pakua ukurasa wa habari na urudishe maandishi yake ('' ikishindikana)."""
    if not (url or '').startswith(('http://', 'https://')):
        return ''
    try:
        import requests
        r = requests.get(url, timeout=TIMEOUT // 4,
                         headers={'User-Agent': 'Mozilla/5.0 (compatible; JamiiTekNewsroom/1.0)'})
        if r.status_code != 200 or 'html' not in r.headers.get('Content-Type', 'text/html'):
            return ''
        return _html_to_text(r.text[:600_000])
    except Exception:
        logger.warning('Kupakua habari kumeshindikana: %s', url)
        return ''


def source_text(event):
    """Maandishi kamili ya habari: RSS content kwanza, kisha ukurasa wenyewe."""
    text = (event.get('full_text') or '').strip()
    if len(text) < MIN_SOURCE_CHARS:
        page = fetch_article_text(event.get('link', ''))
        if len(page) > len(text):
            text = page
    if len(text) < MIN_SOURCE_CHARS and event.get('summary'):
        text = text or event['summary']
    return text[:MAX_SOURCE_CHARS]


_CHECK_SYS = """You are a strict fact-checker. Compare ARTICLE with SOURCE.
List every statement in ARTICLE that contains a name, title, place, date, number,
agreement, quote or outcome that is NOT stated in SOURCE. Ignore general wording
and headings. Output ONLY JSON: {"unsupported": ["<short quote from ARTICLE>", ...]}
Return an empty list if everything is supported."""


def check_facts(client, body_html, source):
    """Orodha ya sentensi zisizo kwenye chanzo. Ikishindikana → [] (rasimu bado ni draft)."""
    article = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', body_html or '')).strip()
    if not article or not source:
        return []
    try:
        raw = _chat(client, temperature=0.0, max_tokens=700,
                    messages=[{"role": "system", "content": _CHECK_SYS},
                              {"role": "user", "content":
                               f'SOURCE:\n"""\n{source}\n"""\n\nARTICLE:\n"""\n{article}\n"""'}])
        data = _json(raw) or {}
        found = data.get('unsupported') or []
        return [str(x).strip() for x in found if str(x).strip()][:8]
    except Exception:
        logger.warning('check_facts imeshindikana')
        return []


FALLBACK_MODELS = ['llama-3.3-70b-versatile', 'openai/gpt-oss-120b', 'llama-3.1-8b-instant']


def _chat(client, messages, temperature=0.5, max_tokens=1500, attempts=4):
    """
    Groq chat yenye uimara:
      • 429 (kikomo cha tokens/dakika) → subiri kisha jaribu tena
      • model imeondolewa/haipo → jaribu model mbadala
    Groq free tier ina kikomo cha tokens kwa dakika; makala 10 mfululizo
    zingeigonga bila hii.
    """
    import time
    models = [MODEL] + [m for m in FALLBACK_MODELS if m != MODEL]
    last = None
    for model in models:
        for attempt in range(attempts):
            try:
                resp = client.chat.completions.create(
                    model=model, temperature=temperature, max_tokens=max_tokens,
                    messages=messages, timeout=TIMEOUT)
                return resp.choices[0].message.content
            except Exception as e:
                last = e
                status = getattr(e, 'status_code', None)
                text = str(e).lower()
                if status == 429 or 'rate limit' in text or 'rate_limit' in text:
                    wait = 20 * (attempt + 1)
                    try:
                        ra = e.response.headers.get('retry-after')
                        if ra:
                            wait = min(90, max(wait, int(float(ra)) + 1))
                    except Exception:
                        pass
                    logger.warning('Groq 429 (%s) — nasubiri %ss', model, wait)
                    time.sleep(wait)
                    continue
                if status in (400, 404) and ('model' in text and
                                             ('decommission' in text or 'not found' in text
                                              or 'does not exist' in text)):
                    logger.warning('Groq model %s haipatikani — najaribu nyingine', model)
                    break           # nenda model inayofuata
                raise
    raise last or RuntimeError('Groq call failed')


def _json(raw):
    raw = (raw or '').strip()
    if raw.startswith('```'):
        raw = re.sub(r'^```[a-z]*\n?', '', raw)
        raw = re.sub(r'\n?```$', '', raw).strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r'\{.*\}', raw, re.DOTALL)
        if not m:
            return None
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            return None


def _slug(text):
    s = dj_slugify(text)[:200]
    return s or 'habari'


def _unique_slug(model, base):
    slug = base
    i = 2
    while model.objects.filter(slug=slug).exists():
        suffix = f'-{i}'
        slug = base[:200 - len(suffix)] + suffix
        i += 1
    return slug
