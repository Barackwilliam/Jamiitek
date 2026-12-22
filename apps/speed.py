"""
Kasi ya maombi: kupima, na kupunguza safari za database (Oregon → Stockholm ~0.2s kila moja).

1. RequestTimingMiddleware — kila ombi linapimwa (muda wote, muda wa database,
   idadi ya maswali). Staff wanaona `Server-Timing` kwenye DevTools; ombi
   linalozidi SLOW_MS linaandikwa kwenye logs za Render kama "[slow]".
   Ombi la POST kwenye /manage/ au /admin/ linafuta cache ya panel (panel_cache).

2. Health check ya muunganisho wa database — Django ilikuwa inatuma `SELECT 1`
   mwanzoni mwa KILA ombi (CONN_HEALTH_CHECKS) kuhakikisha muunganisho bado uko
   hai: safari moja ya ziada kila ukurasa. Sasa inaruka hilo kama muunganisho
   ulitumika na kumaliza salama ndani ya sekunde HEALTH_SKIP_SECONDS zilizopita.
   Kosa likitokea, Django inaweka errors_occurred na ombi linalofuata linakagua tena.

3. panel_cache — data ya dashibodi za panel (/manage/, /manage/wafanyakazi/...)
   kwenye RAM. Staff akibonyeza kitufe (POST) au kitu anachohariri kikibadilika,
   inajengwa upya papo hapo; timu ya AI ikihifadhi kitu au sekunde
   PANEL_CACHE_SECONDS (120) zikipita, nakala iliyopo inaonyeshwa na mpya
   inajengwa nyuma (stale-while-revalidate).

4. Cache ya mtumiaji wa login (security.ThrottledModelBackend.get_user) —
   inafutika mtumiaji akihifadhiwa/kufutwa au makundi/ruhusa zake zikibadilika.
"""
import logging
import threading
import time

from django.conf import settings
from django.core.cache import caches
from django.core.signals import request_finished, request_started
from django.db import connections
from django.db.models.signals import m2m_changed, post_delete, post_save

log = logging.getLogger('apps.speed')

SLOW_MS = 800
STALE_MAX = 600              # panel: nakala ya zaidi ya dakika 10 inajengwa upya kabla ya kuonyeshwa
HEALTH_SKIP_SECONDS = 20
USER_TTL = 120

_local = threading.local()


# ── 1. Kupima ──────────────────────────────────────────────────────
class _DbTimer:
    def __init__(self):
        self.ms = 0.0
        self.n = 0

    def __call__(self, execute, sql, params, many, context):
        t = time.perf_counter()
        try:
            return execute(sql, params, many, context)
        finally:
            self.ms += (time.perf_counter() - t) * 1000
            self.n += 1


class RequestTimingMiddleware:
    """Ya kwanza kabisa kwenye MIDDLEWARE ili ipime kila kitu."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = time.perf_counter()
        timer = _DbTimer()
        with connections['default'].execute_wrapper(timer):
            response = self.get_response(request)
        total = (time.perf_counter() - start) * 1000

        if request.method == 'POST' and request.path.startswith(('/manage/', '/admin/')):
            bump_panel()
        elif not _warmed['done'] and request.path.startswith('/manage/'):
            warm_panel()

        user = getattr(request, 'user', None)
        if user is not None and getattr(user, 'is_staff', False):
            response['Server-Timing'] = (f'app;dur={total:.0f}, '
                                         f'db;dur={timer.ms:.0f};desc="{timer.n} queries"')
        if total > SLOW_MS and not request.path.startswith(('/static/', '/media/')):
            log.warning('[slow] %s %s %dms db=%dms q=%d cache=%s', request.method, request.path,
                        total, timer.ms, timer.n, response.get('X-Page-Cache', '-'))
        return response


# ── 2. Health check ya database ────────────────────────────────────
def _skip_recent_health_check(**_kwargs):
    """Inaitwa BAADA ya close_old_connections ya Django (signal ile ile, imeunganishwa baadaye)."""
    now = time.monotonic()
    for conn in connections.all(initialized_only=True):
        last = getattr(conn, '_jt_finished_at', None)
        if (conn.connection is not None and last is not None and not conn.errors_occurred
                and now - last < HEALTH_SKIP_SECONDS):
            conn.health_check_done = True


def _mark_finished(**_kwargs):
    now = time.monotonic()
    for conn in connections.all(initialized_only=True):
        if conn.connection is not None and not conn.errors_occurred:
            conn._jt_finished_at = now
        else:
            conn._jt_finished_at = None


# ── 3. Cache ya panel ──────────────────────────────────────────────
# Matoleo mawili:
#  - "ngumu" (panel:ver): staff amebonyeza kitufe (POST) au kitu anachohariri
#    kimebadilika (mteja, website, malipo...). Ukurasa unaofuata unajengwa upya
#    PAPO HAPO, ili aone badiliko lake.
#  - "laini" (panel:soft): timu ya AI imehifadhi kitu chake nyuma (inafanya hivyo
#    kila dakika chache) au dakika 2 zimepita. Hapa staff anapewa nakala iliyopo
#    mara moja (~0 maswali) na nakala mpya inajengwa nyuma kwenye thread.
# Kabla ya hili, kila hifadhi ya timu ya AI ilifuta cache, kwa hiyo /manage/
# ilikuwa inauliza database mara 10-11 kila mara (2.4-2.9s, Des 2026).
_PANEL_VERSION = 'panel:ver'
_PANEL_SOFT = 'panel:soft'
_building = set()
_building_lock = threading.Lock()
_warm = {}                    # jina -> builder: zinajengwa nyuma mara staff anapofika
_warmed = {'done': False}


def _fast():
    return caches['fast']


def _counter(key):
    c = _fast()
    v = c.get(key)
    if v is None:
        v = 1
        c.set(key, v, None)
    return v


def _panel_version():
    return _counter(_PANEL_VERSION)


def _bump(key):
    c = _fast()
    try:
        c.incr(key)
    except ValueError:
        c.set(key, 2, None)


def bump_panel(*_args, **_kwargs):
    """Badiliko la staff: ukurasa unaofuata unajengwa upya papo hapo."""
    _bump(_PANEL_VERSION)


def soften_panel(*_args, **_kwargs):
    """Badiliko la nyuma (timu ya AI): nakala iliyopo inaonyeshwa, mpya inajengwa nyuma."""
    _bump(_PANEL_SOFT)


def _store(name, value, hard, soft):
    _fast().set(f'panel:{name}', (hard, soft, time.monotonic(), value), 24 * 3600)


def _rebuild_in_background(name, builder, hard, soft):
    with _building_lock:
        if name in _building:
            return
        _building.add(name)

    def work():
        try:
            _store(name, builder(), hard, soft)
        except Exception:                              # pragma: no cover - logi tu
            log.exception('panel refresh %s', name)
        finally:
            with _building_lock:
                _building.discard(name)
            connections.close_all()

    if getattr(settings, 'PANEL_ASYNC', True):
        threading.Thread(target=work, name=f'panel-{name}', daemon=True).start()
    else:
        work()


def panel_cache(name, builder, warm=False):
    """
    Data ya dashibodi (dict/list — si QuerySet). PANEL_CACHE_SECONDS = 0 inazima.
    warm=True: builder haina hali ya ombi, kwa hiyo inaweza kujengwa mapema
    (mara ya kwanza staff anapofungua panel baada ya deploy).
    """
    ttl = getattr(settings, 'PANEL_CACHE_SECONDS', 120)
    if not ttl:
        return builder()
    if warm:
        _warm[name] = builder
    hard, soft = _panel_version(), _counter(_PANEL_SOFT)
    entry = _fast().get(f'panel:{name}')
    # Nakala ya zamani mno (hakuna aliyefungua kwa muda mrefu) haionyeshwi
    if entry is not None and entry[0] == hard and time.monotonic() - entry[2] < STALE_MAX:
        _h, built_soft, built_at, value = entry
        if built_soft != soft or time.monotonic() - built_at > ttl:
            _rebuild_in_background(name, builder, hard, soft)
        return value
    value = builder()
    _store(name, value, hard, soft)
    return value


def warm_panel():
    """Mara ya kwanza mtu anafungua /manage/ baada ya kuanza: jenga dashibodi nyuma."""
    if _warmed['done'] or not getattr(settings, 'PANEL_CACHE_SECONDS', 120):
        return
    _warmed['done'] = True
    hard, soft = _panel_version(), _counter(_PANEL_SOFT)
    for name, builder in list(_warm.items()):
        if _fast().get(f'panel:{name}') is None:
            _rebuild_in_background(name, builder, hard, soft)


# ── 3b. Maswali kwa pamoja ─────────────────────────────────────────
# Kila swali ni safari ya Oregon -> Stockholm (~0.17s). Dashibodi zenye maswali
# 10-18 yasiyotegemeana zilikuwa zinasubiri moja baada ya jingine (2.6-3.5s,
# Des 22 2026). together() inayaendesha kwenye thread chache, kila moja na
# muunganisho wake wa database unaobaki hai (CONN_MAX_AGE), kwa hiyo muda ni wa
# kundi refu zaidi tu. Kosa lolote: yanaendeshwa tena moja moja, kama zamani.
PARALLEL_WORKERS = 3
_pool = {'ex': None}
_pool_lock = threading.Lock()


def _executor():
    with _pool_lock:
        if _pool['ex'] is None:
            from concurrent.futures import ThreadPoolExecutor
            _pool['ex'] = ThreadPoolExecutor(max_workers=PARALLEL_WORKERS, thread_name_prefix='jt-pamoja')
        return _pool['ex']


def _parallel_ok():
    if not getattr(settings, 'PANEL_PARALLEL', True) or getattr(_local, 'in_pool', False):
        return False
    conn = connections['default']
    # SQLite (tests) haina muunganisho wa kushirikiana kati ya threads; ndani ya
    # transaction thread nyingine isingeona data ambayo haijahifadhiwa.
    return conn.vendor == 'postgresql' and not conn.in_atomic_block


def _job(fn):
    from django.db import close_old_connections
    _local.in_pool = True
    close_old_connections()            # kama mwanzoni mwa ombi: wa zamani/wenye kosa unafungwa
    _skip_recent_health_check()        # ...na SELECT 1 inarukwa kama ulitumika sasa hivi
    try:
        return fn()
    except Exception:
        for conn in connections.all(initialized_only=True):
            conn.close()
        raise
    finally:
        _mark_finished()
        _local.in_pool = False


def together(*fns):
    """Inaendesha kazi (bila hoja) kwa pamoja; inarudisha matokeo kwa mpangilio wake.
    Ya kwanza inaendeshwa kwenye thread hii (muunganisho wake uko tayari)."""
    if len(fns) < 2 or not _parallel_ok():
        return [fn() for fn in fns]
    try:
        ex = _executor()
        futures = [ex.submit(_job, fn) for fn in fns[1:]]
    except RuntimeError:               # pragma: no cover - mfumo unazima
        return [fn() for fn in fns]
    first = fns[0]()
    try:
        return [first] + [f.result(timeout=30) for f in futures]
    except Exception:
        log.exception('together: kwa pamoja imeshindwa, moja moja sasa')
        return [first] + [fn() for fn in fns[1:]]


# ── 4. Cache ya mtumiaji ───────────────────────────────────────────
def user_key(user_id):
    return f'authuser:{user_id}'


def forget_user(sender=None, instance=None, **_kwargs):
    if instance is not None and getattr(instance, 'pk', None) is not None:
        _fast().delete(user_key(instance.pk))


def connect():
    """Inaitwa kutoka AppConfig.ready()."""
    from django.contrib.auth import get_user_model
    User = get_user_model()

    request_started.connect(_skip_recent_health_check, dispatch_uid='jt_skip_health_check')
    request_finished.connect(_mark_finished, dispatch_uid='jt_mark_conn_finished')

    post_save.connect(forget_user, sender=User, dispatch_uid='jt_forget_user_save')
    post_delete.connect(forget_user, sender=User, dispatch_uid='jt_forget_user_del')
    for through in (User.groups.through, User.user_permissions.through):
        m2m_changed.connect(forget_user, sender=through, dispatch_uid=f'jt_forget_user_{through.__name__}')

    from django.apps import apps as django_apps
    panel_models = [
        ('apps', ('ManagedWebsite', 'HostingPayment', 'ScheduledAction', 'ClientNotification', 'Client'), bump_panel),
        ('chatbot', ('BotConfig', 'SubscriptionPayment'), bump_panel),
        # Timu ya AI inahifadhi vitu vyake kila dakika chache: badiliko "laini"
        ('wafanyakazi', None, soften_panel),
    ]
    for label, names, handler in panel_models:
        try:
            config = django_apps.get_app_config(label)
        except LookupError:
            continue
        for model in config.get_models():
            if names is not None and model.__name__ not in names:
                continue
            post_save.connect(handler, sender=model, dispatch_uid=f'jt_panel_save_{label}_{model.__name__}')
            post_delete.connect(handler, sender=model, dispatch_uid=f'jt_panel_del_{label}_{model.__name__}')
