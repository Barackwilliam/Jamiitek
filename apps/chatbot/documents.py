"""
Kuifundisha JamiiBot kwa link ya tovuti, faili au maandishi.

Mmiliki anabandika link (au anapakia PDF/Word/TXT/CSV), sisi tunasoma
maandishi na kuyahifadhi kwenye BotDocument. `brain.py` ndiyo inakata
vipande na kuchagua vinavyohusika na swali la mteja.

USALAMA WA LINK (SSRF)

Server yetu ndiyo inayofungua link, si kivinjari cha mmiliki. Link ya
"http://127.0.0.1/..." au "http://10.x.x.x/..." ingeifanya server isome
huduma za ndani za Render. Kwa hiyo:
  - http/https tu, port ya kawaida tu
  - kila anwani ya IP ya host lazima iwe ya mtandao wa umma
  - redirect zinafuatwa kwa mkono, na kila moja inakaguliwa upya
  - ukubwa na muda vina kikomo

Bado kuna pengo dogo (DNS kubadilika kati ya ukaguzi na kufungua);
hatari ni ndogo kwa sababu tunarudisha maandishi kwa mmiliki tu, si
kwa mtu yeyote mwingine.
"""
import io
import ipaddress
import logging
import re
import socket
import time
import zipfile
from urllib.parse import urljoin, urlsplit, urldefrag

import requests

logger = logging.getLogger(__name__)

MAX_DOCS = 10                    # nyaraka kwa bot moja
DOC_MAX_CHARS = 60_000           # maandishi ya nyaraka moja
TOTAL_MAX_CHARS = 200_000        # nyaraka zote za bot moja
FILE_MAX_BYTES = 5 * 1024 * 1024
PAGE_MAX_BYTES = 2 * 1024 * 1024
MAX_PAGES = 6                    # ukurasa wa kwanza + kurasa 5 za tovuti hiyo hiyo
TIME_BUDGET = 25                 # sekunde za kusoma tovuti nzima
MAX_REDIRECTS = 4
UA = 'JamiiBot/1.0 (+https://www.jamiitek.com/bot/)'

FILE_TYPES = ('.pdf', '.docx', '.txt', '.md', '.csv')

CHUNK_CHARS = 700

# Kila ukurasa wa tovuti unaanza na mstari huu ndani ya BotDocument.content,
# ili dashibodi imwonyeshe mmiliki kurasa zipi zilisomwa (bila kubadilisha DB).
PAGE_MARK = 'Ukurasa: '
THIN_CHARS = 400                 # chini ya hapa: mwonye mmiliki kwamba bot ilisoma kidogo sana
# Nyaraka iliyopangwa na AI (digest.py) inaanza na mstari huu: "Imepangwa kutoka herufi: 12345"
ORG_MARK = 'Imepangwa kutoka herufi: '
_MARK_LINE = re.compile(rf'(?m)^(?:{PAGE_MARK}\S+(?: · \d+)?|{ORG_MARK}\d+)$\n?')

# Kurasa za kuingia/kujisajili/kikapu hazina maelezo ya biashara — tunaziruka
SKIP_PATH = re.compile(
    r'(^|/)(login|logout|log-in|signin|sign-in|signup|sign-up|register|jisajili|ingia|'
    r'password|reset|forgot|admin|wp-admin|wp-login\.php|account|accounts|cart|checkout|'
    r'cdn-cgi|feed)(/|$|\.)', re.I)


class DocError(Exception):
    """Kosa la kumwonyesha mmiliki (kwa Kiingereza — portal iko kwa Kiingereza)."""


# ── Kukata vipande ───────────────────────────────────────────────

def chunks(text, size=CHUNK_CHARS):
    """Aya zinaunganishwa mpaka `size`; aya ndefu mno inakatwa kwenye sentensi."""
    paras = [p.strip() for p in re.split(r'\n\s*\n', text or '') if p.strip()]
    out, cur = [], ''
    for p in paras:
        while len(p) > size:
            cut = p.rfind('. ', 0, size)
            cut = cut + 1 if cut > size // 3 else size
            piece, p = p[:cut].strip(), p[cut:].strip()
            if cur:
                out.append(cur)
                cur = ''
            out.append(piece)
        if cur and len(cur) + len(p) + 2 > size:
            out.append(cur)
            cur = p
        else:
            cur = f"{cur}\n{p}" if cur else p
    if cur:
        out.append(cur)
    return out


def tidy(text):
    """Nafasi nyingi -> moja, mistari mitupu mingi -> mmoja."""
    text = (text or '').replace('\r\n', '\n').replace('\r', '\n').replace('\xa0', ' ')
    lines = [re.sub(r'[ \t]+', ' ', ln).strip() for ln in text.split('\n')]
    text = '\n'.join(lines)
    return re.sub(r'\n{3,}', '\n\n', text).strip()


# ── Link ─────────────────────────────────────────────────────────

def _check_url(url):
    parts = urlsplit(url)
    if parts.scheme not in ('http', 'https') or not parts.hostname:
        raise DocError("Use a full link that starts with http:// or https://")
    if parts.username or parts.password:
        raise DocError("Links with a username or password aren't allowed.")
    if parts.port not in (None, 80, 443):
        raise DocError("Only normal website links are allowed.")
    try:
        infos = socket.getaddrinfo(parts.hostname, parts.port or 443, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        raise DocError("That website couldn't be found. Check the link.")
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split('%')[0])
        if not ip.is_global or ip.is_multicast:
            raise DocError("That link isn't a public website.")


def _get(url, deadline):
    """GET salama: inakagua kila redirect, inasoma mpaka PAGE_MAX_BYTES."""
    for _ in range(MAX_REDIRECTS + 1):
        _check_url(url)
        left = max(2.0, deadline - time.monotonic())
        resp = requests.get(url, headers={'User-Agent': UA, 'Accept': 'text/html,text/plain,application/pdf'},
                            timeout=(5, min(12.0, left)), allow_redirects=False, stream=True)
        if resp.status_code in (301, 302, 303, 307, 308) and resp.headers.get('Location'):
            url = urljoin(url, resp.headers['Location'])
            resp.close()
            continue
        if resp.status_code != 200:
            resp.close()
            raise DocError(f"The website answered with an error ({resp.status_code}).")
        body = b''
        for part in resp.iter_content(64 * 1024):
            body += part
            if len(body) > PAGE_MAX_BYTES:
                break
        resp.close()
        ctype = (resp.headers.get('Content-Type') or '').split(';')[0].strip().lower()
        return url, ctype, body[:PAGE_MAX_BYTES], resp.encoding
    raise DocError("That link redirects too many times.")


def html_to_text(html):
    """(kichwa, maandishi, links) kutoka HTML."""
    from lxml import html as lxml_html
    try:
        doc = lxml_html.fromstring(html)
    except Exception:
        return '', '', []
    for bad in doc.xpath('//script|//style|//noscript|//svg|//iframe|//template'):
        bad.drop_tree()
    title = (doc.findtext('.//title') or '').strip()
    # Tovuti za JavaScript mara nyingi zina maelezo kwenye meta tu
    meta = ''
    for xp in ('//meta[@name="description"]/@content', '//meta[@property="og:description"]/@content'):
        found = [m.strip() for m in doc.xpath(xp) if m and m.strip()]
        if found:
            meta = found[0]
            break
    links = [a.get('href') for a in doc.xpath('//a[@href]')]
    # Kila kipengele cha "block" kinaanza mstari mpya, ili aya zisigandane
    for el in doc.xpath('//p|//div|//li|//h1|//h2|//h3|//h4|//h5|//h6|//tr|//br|//section|//article'):
        el.tail = ('\n\n' + el.tail) if el.tail else '\n\n'
    for li in doc.xpath('//li'):
        li.text = '- ' + (li.text or '')
    body = doc.find('.//body')
    text = tidy((body if body is not None else doc).text_content())
    if meta and meta not in text:
        text = f"{meta}\n\n{text}" if text else meta
    return title, text, links


def _decode(body, encoding):
    for enc in (encoding, 'utf-8', 'latin-1'):
        if not enc:
            continue
        try:
            return body.decode(enc)
        except (LookupError, UnicodeDecodeError):
            continue
    return body.decode('utf-8', 'replace')


def read_url(url):
    """
    (kichwa, maandishi) ya ukurasa na kurasa chache za tovuti hiyo hiyo.

    Tunasoma kurasa za ndani (About, Services, Contact...) kwa sababu
    bei na mawasiliano mara nyingi haviko kwenye ukurasa wa kwanza.
    """
    url = (url or '').strip()
    if url and '://' not in url:
        url = 'https://' + url
    deadline = time.monotonic() + TIME_BUDGET

    try:
        url, ctype, body, enc = _get(url, deadline)
    except requests.RequestException:
        raise DocError("Couldn't open that link. Check it and try again.")

    if ctype == 'application/pdf' or body[:5] == b'%PDF-':
        return _short_title(url), read_pdf(body)
    if ctype == 'text/plain':
        return _short_title(url), tidy(_decode(body, enc))
    if ctype and 'html' not in ctype:
        raise DocError("That link isn't a web page or a PDF.")

    title, text, links = html_to_text(_decode(body, enc))
    pages = [f"{PAGE_MARK}{url}\n{text}"] if text else []
    host = urlsplit(url).hostname
    seen = {urldefrag(url)[0].rstrip('/')}
    for href in links:
        if len(pages) >= MAX_PAGES or time.monotonic() > deadline - 5:
            break
        nxt = urldefrag(urljoin(url, href or ''))[0]
        p = urlsplit(nxt)
        if p.scheme not in ('http', 'https') or p.hostname != host:
            continue
        if re.search(r'\.(jpe?g|png|gif|webp|svg|zip|mp4|mp3|css|js|xml|ico)$', p.path, re.I):
            continue
        if SKIP_PATH.search(p.path):
            continue
        # Ukurasa ule ule kwa lugha nyingine (?lang=sw) — maudhui yanajirudia
        if re.search(r'(?:^|&)(?:lang|language|locale|hl)=', p.query, re.I):
            continue
        key = nxt.rstrip('/')
        if key in seen:
            continue
        seen.add(key)
        try:
            _u, c, b, e = _get(nxt, deadline)
        except (DocError, requests.RequestException):
            continue
        if 'html' not in c:
            continue
        sub_title, sub_text, _ = html_to_text(_decode(b, e))
        if sub_text and not any(sub_text in pg for pg in pages):
            body_text = f"{sub_title}\n{sub_text}" if sub_title else sub_text
            pages.append(f"{PAGE_MARK}{_u}\n{body_text}")

    from .digest import clean_pages
    text = '\n\n'.join(p for p in clean_pages(pages) if p)
    if len(body_of(text)) < 40:
        raise DocError("That page has almost no text the bot can read.")
    return (title or _short_title(url))[:200], text


def _short_title(url):
    p = urlsplit(url)
    return (p.hostname or '') + (p.path if p.path not in ('', '/') else '')


# ── Faili ────────────────────────────────────────────────────────

def read_pdf(data):
    from pypdf import PdfReader
    try:
        reader = PdfReader(io.BytesIO(data))
        text = '\n\n'.join((page.extract_text() or '') for page in reader.pages[:80])
    except Exception:
        raise DocError("Couldn't read that PDF.")
    text = tidy(text)
    if len(text) < 40:
        raise DocError("That PDF has no text the bot can read (it may be scanned pictures).")
    return text


def read_docx(data):
    """Word (.docx) ni zip ya XML — hatuhitaji maktaba mpya."""
    from lxml import etree
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            info = z.getinfo('word/document.xml')
            if info.file_size > 20 * 1024 * 1024:
                raise DocError("That Word file is too large.")
            xml = z.read(info)
        root = etree.fromstring(xml, parser=etree.XMLParser(resolve_entities=False, no_network=True))
    except DocError:
        raise
    except Exception:
        raise DocError("Couldn't read that Word file.")
    w = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
    paras = []
    for p in root.iter(w + 'p'):
        paras.append(''.join(t.text or '' for t in p.iter(w + 't')))
    return tidy('\n\n'.join(paras))


def read_file(uploaded):
    """(kichwa, maandishi) kutoka faili lililopakiwa."""
    name = (uploaded.name or 'file').strip()
    low = name.lower()
    if not low.endswith(FILE_TYPES):
        raise DocError("Use a PDF, Word (.docx), TXT or CSV file.")
    if uploaded.size > FILE_MAX_BYTES:
        raise DocError("That file is bigger than 5 MB.")
    data = uploaded.read()
    if low.endswith('.pdf'):
        text = read_pdf(data)
    elif low.endswith('.docx'):
        text = read_docx(data)
    else:
        text = tidy(_decode(data, 'utf-8'))
    if len(text) < 20:
        raise DocError("That file has no text the bot can read.")
    title = re.sub(r'\.[a-z0-9]+$', '', name, flags=re.I)[:200] or name[:200]
    return title, text


# ── Kuhifadhi ────────────────────────────────────────────────────

def room_left(bot):
    used = sum(len(c) for c in bot.documents.values_list('content', flat=True))
    return max(0, TOTAL_MAX_CHARS - used)


def save(bot, kind, title, source, text):
    """Inahifadhi BotDocument baada ya kukagua vikomo. Inarudisha (doc, ilikatwa?)."""
    from .models import BotDocument
    if bot.documents.count() >= MAX_DOCS:
        raise DocError(f"You can add up to {MAX_DOCS} sources. Remove one first.")
    text = tidy(text)
    if not text:
        raise DocError("There's no text to save.")
    limit = min(DOC_MAX_CHARS, room_left(bot))
    if limit < 200:
        raise DocError("Your bot's reading space is full. Remove a source first.")
    cut = len(text) > limit
    doc = BotDocument.objects.create(bot=bot, kind=kind, title=(title or 'Untitled')[:200],
                                     source=(source or '')[:500], content=text[:limit])
    return doc, cut


# ── Kumwonyesha mmiliki kilichosomwa ─────────────────────────────

def body_of(content):
    """Maandishi bila mistari ya alama (Ukurasa:, Imepangwa...) — ndiyo bot inayasoma."""
    return _MARK_LINE.sub('', content or '').strip()


def organized_from(doc):
    """Idadi ya herufi zilizosomwa kabla ya kupangwa, au None kama haijapangwa na AI."""
    m = re.search(rf'(?m)^{ORG_MARK}(\d+)$', doc.content or '')
    return int(m.group(1)) if m else None


def pages_of(doc):
    """[(link, herufi)] za kurasa zilizosomwa. Nyaraka za zamani (bila alama) = chanzo kimoja."""
    content = doc.content or ''
    listed = re.findall(rf'(?m)^{PAGE_MARK}(\S+) · (\d+)$', content)
    if listed:
        return [(u, int(n)) for u, n in listed]
    parts = re.split(rf'(?m)^{PAGE_MARK}(\S+)$', content)
    if len(parts) < 3:
        return [(doc.source or doc.title, len(body_of(content)))]
    out = []
    for i in range(1, len(parts) - 1, 2):
        out.append((parts[i], len(parts[i + 1].strip())))
    return out


def _raw_pages(raw):
    parts = re.split(rf'(?m)^{PAGE_MARK}(\S+)$', raw or '')
    return [(parts[i], len(parts[i + 1].strip())) for i in range(1, len(parts) - 1, 2)]


def prepare(bot, kind, title, raw):
    """
    Maandishi yaliyosomwa -> (content ya kuhifadhi, hali, sababu AI ikishindwa).
    Link na faili zinachambuliwa na kupangwa na AI (digest.organize); maandishi
    aliyobandika mmiliki mwenyewe yanabaki kama yalivyo. hali: ok | raw | pasted.
    """
    from .digest import organize
    raw = tidy(raw)
    if kind == 'text':
        return raw, 'pasted', ''
    organized, state, why = organize(bot, kind, title, body_of(raw))
    if state == 'nothing':
        raise DocError("We read it, but found no business information your bot can use "
                       "(only menus, buttons or sign-in text). Paste your details in the "
                       "Paste text tab instead.")
    if state == 'raw':
        return raw, 'raw', why
    head = [f"{ORG_MARK}{len(body_of(raw))}"]
    head += [f"{PAGE_MARK}{u} · {n}" for u, n in _raw_pages(raw)]
    return '\n'.join(head) + '\n\n' + organized, 'ok', ''


def warnings(doc):
    """Maonyo kwa mmiliki: bot ilisoma kidogo mno."""
    out = []
    text = body_of(doc.content)
    if len(text) < THIN_CHARS and organized_from(doc) is None:
        out.append(f"Only {len(text)} characters were read. The page may load its text "
                   "with JavaScript or show a sign-in form. Check what was read below, and "
                   "if it's missing your details, paste them in the Paste text tab.")
    return out


def refresh(doc):
    """Inasoma link upya, inapanga upya na kubadilisha maandishi. Inarudisha (doc, ilikatwa?, hali, sababu)."""
    if doc.kind != 'url' or not doc.source:
        raise DocError("Only website links can be read again.")
    title, text = read_url(doc.source)
    content, state, why = prepare(doc.bot, 'url', title, text)
    room = room_left(doc.bot) + len(doc.content or '')
    limit = min(DOC_MAX_CHARS, room)
    cut = len(content) > limit
    doc.title = (title or doc.title)[:200]
    doc.content = content[:limit]
    doc.save(update_fields=['title', 'content', 'updated_at'])
    return doc, cut, state, why
