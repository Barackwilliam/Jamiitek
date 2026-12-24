"""
Admin ya huduma zetu mbili zinazojitegemea ndani ya Manage (Des 24 2026).

William: "zote 2 admin yake nilitaka iwe ndani ya manage ya JamiiTek".

  • scan.jamiitek.co.tz  = LeadScout (repo leadscout, Render + Supabase zake)
  • studio.jamiitek.co.tz = JamiiTek AI Marketing Studio (repo jamiitek-studio)

Hakuna database ya pamoja: kila huduma ina `GET /api/admin/summary/` (read-only)
inayolindwa na header `X-Admin-Key`. Seva yetu peke yake ndiyo inaita (key
haifiki browser).

Kasi: Render ya bure inalala, na kuamka kunachukua hadi dakika 1. Kwa hiyo
ukurasa wa Manage HAUSUBIRI huduma kamwe: unaonyesha nakala ya mwisho kutoka RAM
(au cache ya kudumu baada ya deploy) papo hapo, na nakala mpya inaletwa kwenye
thread ya nyuma (timeout ndefu ya kuamsha huduma). Nakala nzuri ya mwisho
inabaki hata huduma ikishindwa, pamoja na kosa la mwisho.
"""
import logging
import threading
import time

import requests
from django.conf import settings
from django.core.cache import caches

log = logging.getLogger(__name__)

SERVICES = {
    'scan': {
        'name': 'Scan (LeadScout)',
        'url_setting': 'LEADSCOUT_ADMIN_URL',
        'key_setting': 'LEADSCOUT_ADMIN_KEY',
        'default_url': 'https://scan.jamiitek.co.tz',
        'answers_as': 'leadscout',
    },
    'studio': {
        'name': 'AI Studio',
        'url_setting': 'STUDIO_ADMIN_URL',
        'key_setting': 'STUDIO_ADMIN_KEY',
        'default_url': 'https://studio.jamiitek.co.tz',
        'answers_as': 'studio',
    },
}

PATH = '/api/admin/summary/'
FRESH_SECONDS = 120          # nakala changa kuliko hii haiombwi upya
TIMEOUT = (10, 70)           # (kuunganisha, kusoma): Render ya bure ikiamka
KEEP_SECONDS = 7 * 24 * 3600  # nakala nzuri ya mwisho inakaa wiki moja

_busy = set()
_busy_lock = threading.Lock()


def base_url(svc):
    s = SERVICES[svc]
    return (getattr(settings, s['url_setting'], '') or s['default_url']).rstrip('/')


def _key(svc):
    return getattr(settings, SERVICES[svc]['key_setting'], '') or ''


def configured(svc):
    return bool(_key(svc))


def _ck(svc):
    return f'svcadmin:{svc}'


def _read(svc):
    entry = caches['fast'].get(_ck(svc))
    if entry is None:
        try:
            entry = caches['default'].get(_ck(svc))
        except Exception:                      # pragma: no cover - cache ya DB ikishindwa
            entry = None
        if entry is not None:
            caches['fast'].set(_ck(svc), entry, KEEP_SECONDS)
    return entry or {}


def _write(svc, entry):
    caches['fast'].set(_ck(svc), entry, KEEP_SECONDS)
    try:
        caches['default'].set(_ck(svc), entry, KEEP_SECONDS)
    except Exception:                          # pragma: no cover
        log.warning('svcadmin: cache ya kudumu imeshindwa (%s)', svc)


def fetch(svc):
    """Ombi moja kwa huduma. Inarudisha (data, kosa) — kosa ni maandishi ya staff."""
    try:
        r = requests.get(base_url(svc) + PATH, timeout=TIMEOUT,
                         headers={'X-Admin-Key': _key(svc), 'Accept': 'application/json'})
    except requests.Timeout:
        return None, 'Huduma haikujibu kwa wakati (huenda imelala na bado inaamka).'
    except requests.RequestException as exc:
        return None, f'Huduma haifikiki ({exc.__class__.__name__}).'
    if r.status_code in (401, 403):
        return None, 'Huduma imekataa ufunguo. Hakikisha key za pande zote mbili ni moja.'
    if r.status_code == 404:
        return None, 'Huduma haina API ya admin bado, au JAMIITEK_ADMIN_KEY haijawekwa huko.'
    if r.status_code >= 400:
        return None, f'Huduma imejibu kosa {r.status_code}.'
    try:
        data = r.json()
    except ValueError:
        return None, 'Huduma imejibu kitu kisichoeleweka.'
    if data.get('service') != SERVICES[svc]['answers_as']:
        return None, 'Jibu si la huduma hii.'
    return data, ''


def refresh(svc):
    """Leta nakala mpya na uihifadhi. Inaitwa kwenye thread ya nyuma."""
    started = time.time()
    data, error = fetch(svc)
    entry = dict(_read(svc))
    entry['checked_at'] = time.time()
    entry['took'] = round(time.time() - started, 1)
    if data is not None:
        entry.update(data=data, at=entry['checked_at'], error='')
    else:
        entry['error'] = error
        log.info('svcadmin %s: %s', svc, error)
    _write(svc, entry)
    return entry


def _refresh_in_background(svc):
    with _busy_lock:
        if svc in _busy:
            return
        _busy.add(svc)

    def work():
        try:
            refresh(svc)
        except Exception:                      # pragma: no cover - logi tu
            log.exception('svcadmin refresh %s', svc)
        finally:
            with _busy_lock:
                _busy.discard(svc)

    if getattr(settings, 'PANEL_ASYNC', True):
        threading.Thread(target=work, name=f'svcadmin-{svc}', daemon=True).start()
    else:
        work()


def is_refreshing(svc):
    with _busy_lock:
        return svc in _busy


def state(svc, force=False):
    """
    Hali ya sasa bila kusubiri mtandao. Kama nakala ni ya zamani (au force),
    nakala mpya inaanzishwa nyuma. Rudisha dict yenye data / at / error / refreshing.
    """
    if not configured(svc):
        return {'configured': False, 'data': None, 'refreshing': False}
    entry = _read(svc)
    checked = entry.get('checked_at') or 0
    if force or time.time() - checked > FRESH_SECONDS:
        _refresh_in_background(svc)
        entry = _read(svc)
    age = int(time.time() - entry['at']) if entry.get('at') else None
    return {
        'configured': True,
        'data': entry.get('data'),
        'at': entry.get('at'),
        'age': age,
        'error': entry.get('error', ''),
        'took': entry.get('took'),
        'refreshing': is_refreshing(svc),
    }
