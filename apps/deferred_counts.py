"""
Hesabu za views zinazoandikwa kwa makundi, si kila ombi.

Kila mtu aliposoma makala, ombi lilisubiri UPDATE ya database (~0.2s
Oregon → Stockholm) kabla ukurasa haujarudi; template ilisubiri maswali 2–3 ya
funnel. Sasa hesabu inaongezwa kwenye RAM na thread moja inaziandika zote
kila sekunde FLUSH_SECONDS (60). Matokeo kwenye admin ni yale yale, yanachelewa
dakika moja tu. Deploy ikitokea katikati, views za dakika hiyo zinaweza kupotea
— bei ndogo kwa ukurasa wa haraka.

Kwenye tests (DEFERRED_COUNTS = False) hesabu zinaandikwa papo hapo.
"""
import atexit
import logging
import threading
import time
from collections import Counter

from django.conf import settings
from django.utils import timezone

log = logging.getLogger(__name__)

FLUSH_SECONDS = 60

_lock = threading.Lock()
_blog = Counter()          # pk -> views
_funnel = Counter()        # (template_id, day) -> views
_flusher = None


def _deferred():
    return getattr(settings, 'DEFERRED_COUNTS', True)


def _ensure_flusher():
    global _flusher
    if _flusher is not None and _flusher.is_alive():
        return
    _flusher = threading.Thread(target=_loop, daemon=True, name='deferred-counts')
    _flusher.start()


def _loop():
    from django.db import connections
    while True:
        time.sleep(FLUSH_SECONDS)
        try:
            flush()
        except Exception:
            log.exception('deferred counts flush')
        finally:
            connections.close_all()


def flush():
    """Andika hesabu zote zilizokusanywa. Inarudisha idadi ya safu zilizoguswa."""
    from django.db.models import F

    from . import template_funnel
    from .models import BlogPost
    with _lock:
        blog, funnel = dict(_blog), dict(_funnel)
        _blog.clear()
        _funnel.clear()
    for pk, n in blog.items():
        try:
            BlogPost.objects.filter(pk=pk).update(views=F('views') + n)
        except Exception:
            log.exception('blog views %s', pk)
    for (tpl, day), n in funnel.items():
        template_funnel.count(tpl, 'views', n=n, day=day)
    return len(blog) + len(funnel)


def blog_view(request, pk):
    from . import page_cache
    page_cache.on_hit(request, 'blog', pk)
    if not page_cache.is_refresh(request):
        _add_blog(pk)


def template_view(request, pk):
    from . import page_cache, template_funnel
    page_cache.on_hit(request, 'template', pk)
    if not page_cache.is_refresh(request) and template_funnel.is_person(request):
        _add_template(pk)


def replay(request, kind, pk):
    """Ukurasa umetoka kwenye cache ya HTML — hesabu kama view ingeendeshwa."""
    from . import template_funnel
    if kind == 'blog':
        _add_blog(pk)
    elif kind == 'template' and template_funnel.is_person(request):
        _add_template(pk)


def _add_blog(pk):
    if not _deferred():
        from django.db.models import F

        from .models import BlogPost
        BlogPost.objects.filter(pk=pk).update(views=F('views') + 1)
        return
    with _lock:
        _blog[pk] += 1
    _ensure_flusher()


def _add_template(pk):
    from . import template_funnel
    if not _deferred():
        template_funnel.count(pk, 'views')
        return
    with _lock:
        _funnel[(pk, timezone.localdate())] += 1
    _ensure_flusher()


@atexit.register
def _flush_at_exit():
    if _blog or _funnel:
        try:
            flush()
        except Exception:
            pass
