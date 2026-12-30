"""
Cache ya HTML kamili ya kurasa za umma kwa wageni (bila login).

KWA NINI

Seva iko Oregon (Render) na database iko Stockholm (Supabase). Kila swali la
database ni safari ya ~0.2s. Ukurasa wa blog, template au /proposals/ ulikuwa
na maswali kadhaa — sekunde 1.6–2.5 kutoka Tanzania. Ukurasa ukiwa kwenye RAM,
jibu linarudi bila kugusa database wala template: ~0.4s (umbali wa mtandao tu).

INAVYOFANYA KAZI

  - GET/HEAD tu, kwa njia zilizo kwenye PUBLIC_PREFIXES, bila ujumbe (messages).
    Ukurasa unaHIFADHIWA kutoka kwa mgeni bila login tu; aliye na login (staff)
    anapewa ukurasa ule ule wa umma, isipokuwa makala za blog.
  - Jibu linahifadhiwa tu likiwa 200 + text/html, bila Cache-Control ya
    private/no-store, na bila cookie yoyote isipokuwa csrftoken.
  - CSRF: token ya fomu (newsletter, maoni ya blog, contact...) haihifadhiwi.
    Inabadilishwa na alama, na kila mgeni anapewa token yake mpya pamoja na
    cookie yake — kazi ya CPU tu, bila database.
  - Upya: ufunguo una toleo la public_cache (admin akihifadhi maudhui, kurasa
    zote zinajengwa upya). Ukurasa ukizidi FRESH_SECONDS, mgeni anapewa wa
    zamani papo hapo na ukurasa unajengwa upya nyuma (thread) kwa ajili ya
    mgeni anayefuata. Hakuna mgeni anayesubiri ujenzi isipokuwa wa kwanza.
  - Hesabu za views (blog, funnel ya templates) zinaendelea kuhesabiwa hata
    ukurasa ukitoka kwenye cache (apps/deferred_counts.py).

Imezimwa kwenye tests za kawaida (PAGE_CACHE_ENABLED = False kwenye
test_settings); tests zake ziko apps/tests_speed.py.
"""
import logging
import re
import threading
import time
from urllib.parse import parse_qsl, urlencode

from django.conf import settings
from django.core.cache import caches
from django.core.handlers.wsgi import WSGIRequest
from django.http import HttpResponse
from django.middleware.csrf import CsrfViewMiddleware, _unmask_cipher_token, get_token

log = logging.getLogger(__name__)

# Njia za umma zinazoweza kuhifadhiwa. '/' ni ukurasa wa nyumbani tu (si kila kitu).
EXACT_PATHS = {'/', '/service/', '/About/', '/contact/', '/get-started/', '/bot/',
               '/company-profile/', '/proposals/', '/feedback/',
               '/fomu/chatbot-shule/'}
PUBLIC_PREFIXES = ('/portfolio/', '/templates/', '/blog/', '/services/', '/sw/huduma/')
# Ndani ya prefixes hizo, hizi hazihifadhiwi kamwe
NEVER = ('/blog/feed/', '/templates/promo.json')
NEVER_PARTS = ('/comment/', '/build-for-me/', '/raw/')

TRACKING_PARAMS = re.compile(r'^(utm_\w+|fbclid|gclid|msclkid|ref|_ga)$')
TOKEN_RE = re.compile(rb'[A-Za-z0-9]{64}')
PLACEHOLDER = b'__JT_CSRF_TOKEN__'
REFRESH_FLAG = 'jamiitek.page_cache_refresh'
KEPT_HEADERS = ('Content-Type', 'Content-Language', 'Cache-Control', 'Vary', 'X-Robots-Tag',
                'Link', 'Content-Security-Policy', 'X-Frame-Options', 'Referrer-Policy',
                'Permissions-Policy', 'X-Content-Type-Options', 'Cross-Origin-Opener-Policy')

_refreshing = set()
_refresh_lock = threading.Lock()

# Kila ujenzi wa nyuma ni thread yenye muunganisho wake wa database. Crawler
# ilipopita kurasa nyingi za zamani kwa sekunde chache (Des 22 na 23 2026),
# kila moja ilianzisha thread yake, Supabase ikafika kikomo cha miunganisho 15
# na wageni wakaona 500. Sasa zinajengwa chache tu kwa wakati mmoja; nyingine
# zinaendelea kutolewa za zamani hadi mgeni anayefuata.
MAX_REFRESHES = 2


def _max_refreshes():
    return getattr(settings, 'PAGE_CACHE_MAX_REFRESHES', MAX_REFRESHES)


def _cache():
    return caches['pages']


def _enabled():
    return getattr(settings, 'PAGE_CACHE_ENABLED', True)


def _fresh_seconds():
    return getattr(settings, 'PAGE_CACHE_FRESH_SECONDS', 120)


def _max_age():
    return getattr(settings, 'PAGE_CACHE_MAX_AGE', 24 * 3600)


def path_is_public(path):
    if path in EXACT_PATHS:
        return True
    if not path.startswith(PUBLIC_PREFIXES) or path.startswith(NEVER):
        return False
    return not any(part in path for part in NEVER_PARTS)


def cache_key(request):
    from .public_cache import _version
    params = [(k, v) for k, v in parse_qsl(request.META.get('QUERY_STRING', ''), keep_blank_values=True)
              if not TRACKING_PARAMS.match(k)]
    query = urlencode(sorted(params))
    host = request.get_host().lower()
    return f'page:{_version()}:{host}:{request.path}?{query}'


def has_session(request):
    return bool(request.COOKIES.get(settings.SESSION_COOKIE_NAME))


def request_is_cacheable(request):
    """Je, ukurasa huu unaweza KUTOLEWA kutoka cache? (Kuhifadhi kunahitaji pia mgeni bila login.)

    Aliye na login (staff, mteja) anapewa ukurasa ule ule wa umma: kurasa hizi
    hazina chochote cha mtumiaji (zimekaguliwa — templates za umma hazisomi
    `user`). Isipokuwa makala za blog, ambako fomu ya maoni inamtambua staff.
    """
    if not _enabled() or request.method not in ('GET', 'HEAD'):
        return False
    if request.COOKIES.get('messages'):
        return False
    if has_session(request) and request.path.startswith('/blog/') and request.path.count('/') > 2:
        return False
    if len(request.META.get('QUERY_STRING', '')) > 200:
        return False
    try:
        host = request.get_host().split(':')[0].lower()
    except Exception:          # DisallowedHost — njia ya kawaida itajibu 400
        return False
    if host not in getattr(settings, 'PAGE_CACHE_HOSTS', ()):
        return False
    return path_is_public(request.path)


def _strip_tokens(body, secret):
    """Badilisha kila CSRF token ya mgeni huyu na alama. None kama haiwezekani."""
    if not secret or not isinstance(secret, str):
        return body
    out, found = body, False
    for raw in set(TOKEN_RE.findall(body)):
        try:
            if _unmask_cipher_token(raw.decode()) == secret:
                out = out.replace(raw, PLACEHOLDER)
                found = True
        except Exception:
            continue
    if not found and secret.encode() in body:
        return None            # secret yenyewe iko kwenye HTML — usihifadhi
    return out


def response_is_storable(response):
    if response.status_code != 200 or getattr(response, 'streaming', False):
        return False
    if not response.get('Content-Type', '').startswith('text/html'):
        return False
    cc = response.get('Cache-Control', '').lower()
    if any(word in cc for word in ('private', 'no-store', 'no-cache')):
        return False
    if response.has_header('Content-Encoding'):
        return False
    return set(response.cookies.keys()) <= {settings.CSRF_COOKIE_NAME}


def build_entry(request, response):
    if not response_is_storable(response):
        return None
    body = _strip_tokens(response.content, request.META.get('CSRF_COOKIE'))
    if body is None:
        return None
    headers = {h: response[h] for h in KEPT_HEADERS if response.has_header(h)}
    return {'body': body, 'headers': headers, 'stored': time.time(),
            'hooks': list(getattr(request, '_page_cache_hooks', []))}


def run_hooks(request, entry):
    from . import deferred_counts
    for kind, pk in entry.get('hooks', ()):
        try:
            deferred_counts.replay(request, kind, pk)
        except Exception:
            log.exception('page cache hook %s %s', kind, pk)


def serve(request, entry):
    """Jibu kutoka cache, na CSRF token mpya ya mgeni huyu kama ukurasa una fomu."""
    def respond(req):
        body = entry['body']
        if PLACEHOLDER in body:
            body = body.replace(PLACEHOLDER, get_token(req).encode())
        resp = HttpResponse(body)          # HEAD: seva (gunicorn) inaondoa body yenyewe
        for name, value in entry['headers'].items():
            resp[name] = value
        resp['X-Page-Cache'] = 'HIT'
        return resp

    if PLACEHOLDER in entry['body']:
        return CsrfViewMiddleware(respond)(request)
    return respond(request)


def _refresh(middleware, environ, key, own_thread=True):
    from django.db import close_old_connections, connections
    try:
        if own_thread:
            close_old_connections()
        request = WSGIRequest(environ)
        response = middleware.get_response(request)
        entry = build_entry(request, response)
        if entry:
            _cache().set(key, entry, _max_age())
    except Exception:
        log.exception('page cache refresh %s', key)
    finally:
        with _refresh_lock:
            _refreshing.discard(key)
        if own_thread:                  # muunganisho wa thread hii usibaki wazi
            connections.close_all()


def _refresh_environ(request):
    import io
    environ = {k: v for k, v in request.META.items()
               if isinstance(v, str) and k not in ('HTTP_COOKIE', 'CSRF_COOKIE')}
    environ.update({'REQUEST_METHOD': 'GET', 'wsgi.input': io.BytesIO(b''),
                    'wsgi.url_scheme': request.META.get('wsgi.url_scheme', 'https'),
                    'wsgi.errors': request.META.get('wsgi.errors'),
                    'CONTENT_LENGTH': '0', 'HTTP_USER_AGENT': 'JamiiTek-cachebot/1.0',
                    REFRESH_FLAG: '1'})
    return environ


def is_refresh(request):
    return bool(request.META.get(REFRESH_FLAG))


def on_hit(request, kind, pk):
    """Views zinaandikisha kazi ndogo inayofanyika kila mara ukurasa ukitoka cache."""
    hooks = getattr(request, '_page_cache_hooks', None)
    if hooks is None:
        hooks = request._page_cache_hooks = []
    hooks.append((kind, pk))


class AnonPageCacheMiddleware:
    """Iko baada ya GZipMiddleware na kabla ya SessionMiddleware (settings.MIDDLEWARE)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request_is_cacheable(request):
            return self.get_response(request)

        key = cache_key(request)
        entry = _cache().get(key)
        if entry is not None:
            if time.time() - entry['stored'] > _fresh_seconds():
                self._refresh_later(request, key)
            if not has_session(request):   # staff hawahesabiwi kama wateja
                run_hooks(request, entry)
            return serve(request, entry)

        response = self.get_response(request)
        if has_session(request):          # ukurasa wa aliye na login hauhifadhiwi kamwe
            return response
        entry = build_entry(request, response)
        if entry:
            _cache().set(key, entry, _max_age())
            response['X-Page-Cache'] = 'MISS'
        return response

    def _refresh_later(self, request, key):
        with _refresh_lock:
            if key in _refreshing or len(_refreshing) >= _max_refreshes():
                return
            _refreshing.add(key)
        environ = _refresh_environ(request)
        if getattr(settings, 'PAGE_CACHE_REFRESH_SYNC', False):      # tests
            _refresh(self, environ, key, own_thread=False)
            return
        threading.Thread(target=_refresh, args=(self, environ, key), daemon=True,
                         name='page-cache-refresh').start()
