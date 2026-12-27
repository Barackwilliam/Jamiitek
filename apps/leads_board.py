"""
Manage → Wateja: ubao wa leads kutoka scan.jamiitek.co.tz (LeadScout), Des 26 2026.

William: "Project zile 2 zitafanya kazi kama team in background na report kamili
itaonesha kwenye website ya JamiiTek ndani ya manage".

LeadScout inatafuta biashara (OpenStreetMap), inakagua tovuti, inaandika rasimu za
WhatsApp/email na kuomba posta kutoka Studio, yenyewe nyuma. Hapa tunasoma tu na
kutuma hatua za staff (Nimetuma, Amejibu, Tumepata kazi...). HAKUNA ujumbe
unaotumwa kutoka hapa: kitufe kinafungua WhatsApp/email ya staff, yeye ndiye anatuma.

Njia za LeadScout (header X-Admin-Key, key ile ile ya services_admin 'scan'):
  GET  /api/admin/pipeline/            ubao mzima (nakala ya RAM, kama services_admin)
  GET  /api/admin/leads/<id>/          ripoti kamili ya lead moja
  POST /api/admin/leads/<id>/action/   {"action": ..., "outreach_id": ...}
  POST /api/admin/pipeline/run/        anzisha hatua moja sasa
"""
import logging
import threading
import time

import requests
from django.conf import settings
from django.core.cache import caches

from . import services_admin as sa

log = logging.getLogger(__name__)

SVC = 'scan'
FRESH_SECONDS = 60
TIMEOUT = (10, 70)
KEEP_SECONDS = 7 * 24 * 3600
CACHE_KEY = 'leadsboard:overview'

_busy = threading.Lock()
_running = {'on': False}


def configured():
    return sa.configured(SVC)


def _headers():
    return {'X-Admin-Key': sa._key(SVC), 'Accept': 'application/json'}


def _call(method, path, payload=None, form=None, files=None, timeout=None):
    """Ombi moja kwa LeadScout. Inarudisha (data, kosa).

    `form`/`files` hutuma multipart (kupakia zip ya template)."""
    url = sa.base_url(SVC) + path
    timeout = timeout or TIMEOUT
    try:
        if method == 'POST' and (form is not None or files):
            r = requests.post(url, data=form or {}, files=files or None, timeout=timeout,
                              headers=_headers())
        elif method == 'POST':
            r = requests.post(url, json=payload or {}, timeout=timeout, headers=_headers())
        else:
            r = requests.get(url, timeout=timeout, headers=_headers())
    except requests.Timeout:
        return None, 'Scan haikujibu kwa wakati (huenda imelala na bado inaamka).'
    except requests.RequestException as exc:
        return None, f'Scan haifikiki ({exc.__class__.__name__}).'
    if r.status_code in (401, 403):
        return None, 'Scan imekataa ufunguo. Hakikisha key za pande zote mbili ni moja.'
    if r.status_code == 404:
        return None, 'Scan haina njia hii bado (deploy ya LeadScout mpya inahitajika) au haikupata lead.'
    try:
        data = r.json()
    except ValueError:
        return None, f'Scan imejibu kitu kisichoeleweka ({r.status_code}).'
    if r.status_code >= 400:
        return None, data.get('error') or f'Scan imejibu kosa {r.status_code}.'
    return data, ''


def _read():
    entry = caches['fast'].get(CACHE_KEY)
    if entry is None:
        try:
            entry = caches['default'].get(CACHE_KEY)
        except Exception:                      # pragma: no cover
            entry = None
        if entry is not None:
            caches['fast'].set(CACHE_KEY, entry, KEEP_SECONDS)
    return entry or {}


def _write(entry):
    caches['fast'].set(CACHE_KEY, entry, KEEP_SECONDS)
    try:
        caches['default'].set(CACHE_KEY, entry, KEEP_SECONDS)
    except Exception:                          # pragma: no cover
        log.warning('leadsboard: cache ya kudumu imeshindwa')


def refresh():
    data, error = _call('GET', '/api/admin/pipeline/')
    entry = dict(_read())
    entry['checked_at'] = time.time()
    if data is not None and 'stages' in data:
        entry.update(data=data, at=entry['checked_at'], error='')
    else:
        entry['error'] = error or 'Jibu si la ubao wa scan.'
    _write(entry)
    return entry


def _refresh_in_background():
    with _busy:
        if _running['on']:
            return
        _running['on'] = True

    def work():
        try:
            refresh()
        except Exception:                      # pragma: no cover
            log.exception('leadsboard refresh')
        finally:
            with _busy:
                _running['on'] = False

    if getattr(settings, 'PANEL_ASYNC', True):
        threading.Thread(target=work, name='leadsboard', daemon=True).start()
    else:
        work()


def is_refreshing():
    with _busy:
        return _running['on']


def state(force=False):
    if not configured():
        return {'configured': False, 'data': None, 'refreshing': False}
    entry = _read()
    if force or time.time() - (entry.get('checked_at') or 0) > FRESH_SECONDS:
        _refresh_in_background()
        entry = _read()
    return {
        'configured': True,
        'data': entry.get('data'),
        'at': entry.get('at'),
        'error': entry.get('error', ''),
        'refreshing': is_refreshing(),
    }


def lead_report(lead_id):
    return _call('GET', f'/api/admin/leads/{lead_id}/')


def lead_action(lead_id, action, outreach_id=None):
    data, error = _call('POST', f'/api/admin/leads/{lead_id}/action/',
                        {'action': action, 'outreach_id': outreach_id})
    if data is not None:
        _refresh_in_background()
    return data, error


def run_now():
    data, error = _call('POST', '/api/admin/pipeline/run/')
    return data is not None, error


# Templates za tovuti ya mfano (scan PR "templates API", Des 27 2026).
# William: "Iweke ndani ya Manage" - kupakia template kutoka Manage, sio admin ya scan.
UPLOAD_TIMEOUT = 60


def templates():
    return _call('GET', '/api/admin/templates/')


def template_save(form, zip_file=None, template_id=None):
    files = None
    if zip_file is not None:
        files = {'zip': (zip_file.name, zip_file.read(), 'application/zip')}
    path = f'/api/admin/templates/{template_id}/' if template_id else '/api/admin/templates/'
    return _call('POST', path, form=form, files=files, timeout=UPLOAD_TIMEOUT)


def template_delete(template_id):
    return _call('POST', f'/api/admin/templates/{template_id}/delete/', form={})


def lead_site_upload(lead_id, zip_file):
    """Code William made for this one business becomes its sample site (Des 27 2026)."""
    files = {'zip': (zip_file.name, zip_file.read(), 'application/zip')}
    data, error = _call('POST', f'/api/admin/leads/{lead_id}/site/', form={}, files=files,
                        timeout=UPLOAD_TIMEOUT)
    if data is not None:
        _refresh_in_background()
    return data, error
