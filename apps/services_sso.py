"""Manage → kuingia admin ya scan.jamiitek.co.tz na studio.jamiitek.co.tz (SSO).

Huduma hizo zinamleta mtu hapa ``/manage/sso/<scan|studio>/?state=...``. Hapa
anaingia kwa username + password + 2FA zake za kawaida za Manage (middleware ya
2FA inalinda ukurasa huu kama Manage yote). Akiwa superuser, tunamrudisha kwenye
huduma na token fupi (dakika 2) yenye sahihi ya HMAC-SHA256.

- Password hazitoki Manage. Token inabeba username na jina tu.
- Anwani ya kurudi inatoka settings (``*_ADMIN_URL``), si kwenye ombi, kwa hiyo
  hakuna "open redirect".
- Siri ni tofauti na ``*_ADMIN_KEY`` (API ya kusoma): ``LEADSCOUT_SSO_SECRET`` na
  ``STUDIO_SSO_SECRET`` hapa, thamani ile ile iwe ``MANAGE_SSO_SECRET`` huko.
  Siri ikiwa tupu ukurasa unajibu 404.
"""
import base64
import hashlib
import hmac
import json
import logging
import re
import secrets
import time
from urllib.parse import quote, urlencode

from django.conf import settings
from django.http import Http404, HttpResponse, HttpResponseBadRequest
from django.shortcuts import redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

log = logging.getLogger(__name__)

VERSION = 'v1'
ISSUER = 'jamiitek-manage'
TTL = 120  # sekunde
_STATE_RE = re.compile(r'^[A-Za-z0-9_-]{16,128}$')

SERVICES = {
    'scan': {'url_setting': 'LEADSCOUT_ADMIN_URL', 'secret_setting': 'LEADSCOUT_SSO_SECRET',
             'label': 'JamiiTek Scan'},
    'studio': {'url_setting': 'STUDIO_ADMIN_URL', 'secret_setting': 'STUDIO_SSO_SECRET',
               'label': 'JamiiTek Studio'},
}


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode()


def make_token(secret: str, audience: str, user, state: str, now: float | None = None) -> str:
    now = int(time.time() if now is None else now)
    payload = {
        'iss': ISSUER, 'aud': audience, 'sub': user.get_username(),
        'name': (user.get_full_name() or user.get_username())[:150],
        'superuser': bool(user.is_superuser), 'state': state,
        'iat': now, 'exp': now + TTL, 'jti': secrets.token_urlsafe(12),
    }
    body = _b64(json.dumps(payload, separators=(',', ':')).encode())
    signed = f'{VERSION}.{body}'
    sig = hmac.new(secret.encode(), signed.encode(), hashlib.sha256).digest()
    return f'{signed}.{_b64(sig)}'


def _denied():
    html = (
        '<!DOCTYPE html><html lang="sw"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<meta name="robots" content="noindex, nofollow"><title>Hairuhusiwi</title></head>'
        '<body><main><h1>Hairuhusiwi</h1>'
        '<p>Admin ya huduma hii inafunguliwa na akaunti ya superuser ya Manage pekee.</p>'
        '<p><a href="/manage/">Rudi Manage</a></p></main></body></html>'
    )
    return HttpResponse(html, status=403)


@never_cache
@require_GET
def services_sso(request, svc):
    cfg = SERVICES.get(svc)
    if cfg is None:
        raise Http404
    secret = getattr(settings, cfg['secret_setting'], '') or ''
    base = (getattr(settings, cfg['url_setting'], '') or '').rstrip('/')
    if not secret or not base.startswith('https://'):
        raise Http404
    state = request.GET.get('state', '')
    if not _STATE_RE.match(state):
        return HttpResponseBadRequest('Ombi si sahihi.')
    user = request.user
    if not user.is_authenticated:
        return redirect('/manage/login/?next=' + quote(request.get_full_path(), safe=''))
    if not user.is_superuser:
        log.warning('SSO %s: %s si superuser', svc, user.get_username())
        return _denied()
    token = make_token(secret, svc, user, state)
    log.info('SSO %s: %s ameingia', svc, user.get_username())
    return redirect(f'{base}/sso/manage/callback/?' + urlencode({'token': token}))
