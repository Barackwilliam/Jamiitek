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

3. panel_cache — data ya dashibodi za panel (/manage/, /manage/wafanyakazi/)
   kwenye RAM kwa sekunde PANEL_CACHE_SECONDS (120). Inafutika papo hapo kitu
   kikihifadhiwa (signals) au staff akibonyeza kitufe chochote (POST).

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
_PANEL_VERSION = 'panel:ver'


def _fast():
    return caches['fast']


def _panel_version():
    c = _fast()
    v = c.get(_PANEL_VERSION)
    if v is None:
        v = 1
        c.set(_PANEL_VERSION, v, None)
    return v


def bump_panel(*_args, **_kwargs):
    c = _fast()
    try:
        c.incr(_PANEL_VERSION)
    except ValueError:
        c.set(_PANEL_VERSION, 2, None)


def panel_cache(name, builder):
    """Data ya dashibodi (dict/list — si QuerySet). PANEL_CACHE_SECONDS = 0 inazima."""
    ttl = getattr(settings, 'PANEL_CACHE_SECONDS', 120)
    if not ttl:
        return builder()
    key = f'panel:{_panel_version()}:{name}'
    value = _fast().get(key)
    if value is None:
        value = builder()
        _fast().set(key, value, ttl)
    return value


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
        ('apps', ('ManagedWebsite', 'HostingPayment', 'ScheduledAction', 'ClientNotification', 'Client')),
        ('chatbot', ('BotConfig', 'SubscriptionPayment')),
        ('wafanyakazi', None),            # kila model ya timu
    ]
    for label, names in panel_models:
        try:
            config = django_apps.get_app_config(label)
        except LookupError:
            continue
        for model in config.get_models():
            if names is not None and model.__name__ not in names:
                continue
            post_save.connect(bump_panel, sender=model, dispatch_uid=f'jt_panel_save_{label}_{model.__name__}')
            post_delete.connect(bump_panel, sender=model, dispatch_uid=f'jt_panel_del_{label}_{model.__name__}')
