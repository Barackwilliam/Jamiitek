"""
Ukurasa wa kosa la CSRF (settings.CSRF_FAILURE_VIEW).

KWA NINI

Des 15 2026 mteja alibonyeza "Sign in" mara mbili kwenye /portal/login/.
Ombi la kwanza lilimwingiza; `login()` ya Django inabadilisha CSRF token,
kwa hiyo ombi la pili (token ya zamani) likarudisha ukurasa mtupu wa Django
"Forbidden (403) CSRF verification failed" — ingawa alikuwa ameshaingia.
Inatokea pia mtu akirudi nyuma kwenye ukurasa wa login uliokaa muda.

  - Fomu ya login ikirudiwa na mtu ALIYESHAINGIA → anapelekwa alikokuwa
    anaenda (next salama) au kwenye ukurasa wa login, ambao unampeleka
    kwenye dashboard yake. Hakuna kinga inayolegezwa: hakuna kitendo
    kinachofanyika kwa ombi hilo, ni redirect ya GET tu.
  - Kwingine kote → ukurasa wa 403 unaoeleweka (EN + SW) wenye kitufe cha
    kufungua ukurasa upya (token mpya) badala ya ujumbe wa kiufundi.
"""
import logging

from django.shortcuts import redirect, render
from django.urls import Resolver404, resolve
from django.utils.http import url_has_allowed_host_and_scheme

log = logging.getLogger(__name__)

LOGIN_VIEWS = {'portal_login', 'management_login', 'chatbot_login', 'builder:login', 'admin:login'}


def _is_login(request):
    try:
        return resolve(request.path_info).view_name in LOGIN_VIEWS
    except Resolver404:
        return False


def _safe_next(request):
    nxt = request.POST.get('next') or request.GET.get('next') or ''
    if nxt.startswith('/') and url_has_allowed_host_and_scheme(
            nxt, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return nxt
    return ''


def csrf_failure(request, reason=''):
    user = getattr(request, 'user', None)
    if request.method == 'POST' and user is not None and user.is_authenticated and _is_login(request):
        log.info('CSRF: fomu ya login imerudiwa na %s aliyeshaingia → redirect', request.path)
        return redirect(_safe_next(request) or request.get_full_path())

    retry = request.get_full_path()
    if not retry.startswith('/') or retry.startswith('//'):   # "//host" ingekuwa link ya nje
        retry = '/'
    return render(request, '403_csrf.html', {'retry_url': retry}, status=403)
