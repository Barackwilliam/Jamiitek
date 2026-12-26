"""Manage → Huduma: admin ya scan.jamiitek.co.tz na studio.jamiitek.co.tz (read-only).

Data inatoka `apps/services_admin.py` (API ya kila huduma, nakala ya RAM). Ukurasa
haugusi database wala mtandao wakati wa ombi, kwa hiyo unabaki wa haraka hata
huduma ikiwa imelala.
"""
from urllib.parse import urlsplit

from django.http import Http404, JsonResponse
from django.shortcuts import render
from django.template.loader import render_to_string
from django.utils.dateparse import parse_datetime
from django.views.decorators.cache import never_cache

from . import services_admin as sa
from .management_views import staff_required

LEAD_STATUS_SW = {
    'discovered': 'Imegunduliwa', 'audited': 'Imekaguliwa', 'preview_ready': 'Preview tayari',
    'contacted': 'Imewasiliana', 'replied': 'Amejibu', 'negotiating': 'Mazungumzo',
    'won': 'Tumepata kazi', 'lost': 'Tumeikosa', 'rejected': 'Haifai',
}
LEAD_SOURCE_SW = {
    'self_scan': 'Alijiscan mwenyewe', 'manual': 'Kwa mkono', 'maps': 'Google Maps',
    'directory': 'Directory',
}
STATUS_SW = {
    'queued': 'Inasubiri', 'running': 'Inaendelea', 'completed': 'Imekamilika',
    'partial': 'Nusu', 'failed': 'Imeshindwa',
}
WORKER_SW = {'ok': 'Worker anafanya kazi', 'stale': 'Worker hajaonekana dakika 2+',
             'not_seen': 'Worker hajawahi kuanza', 'unknown': 'Hali ya worker haijulikani'}

# Njia ya mteja, kwa mpangilio, kama inavyoonyeshwa juu ya ukurasa wa Scan.
FLOW = ('discovered', 'audited', 'preview_ready', 'contacted', 'replied', 'negotiating', 'won')

DATE_KEYS = ('created_at', 'updated_at', 'finished_at', 'date_joined', 'last_login',
             'last_project_at', 'generated_at')


def _dates(value):
    """Tarehe za ISO kutoka API → datetime (kwa |timesince na |date)."""
    if isinstance(value, list):
        return [_dates(v) for v in value]
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if k in DATE_KEYS and isinstance(v, str):
                out[k] = parse_datetime(v) or v
            else:
                out[k] = _dates(v)
        return out
    return value


def _host(url):
    """https://www.duka.co.tz/ → duka.co.tz (fupi kwenye orodha)."""
    if not isinstance(url, str) or not url:
        return ''
    host = urlsplit(url if '//' in url else '//' + url).hostname or url
    return host[4:] if host.startswith('www.') else host


def _labels(svc, data):
    if not data:
        return data
    if svc == 'scan':
        for group in ('leads_with_contact', 'top_leads'):
            for lead in data.get(group, []):
                lead['status_sw'] = LEAD_STATUS_SW.get(lead.get('status'), lead.get('status'))
                lead['source_sw'] = LEAD_SOURCE_SW.get(lead.get('source'), lead.get('source'))
                lead['host'] = _host(lead.get('website'))
        for a in data.get('recent_audits', []):
            a['host'] = _host(a.get('url'))
        stats = data.get('stats', {})
        by_status = stats.get('by_status') or {}
        stats['flow'] = [{'key': k, 'label': LEAD_STATUS_SW[k], 'n': by_status.get(k, 0)} for k in FLOW]
    else:
        for a in data.get('recent_analyses', []):
            a['status_sw'] = STATUS_SW.get(a.get('status'), a.get('status'))
            a['host'] = _host(a.get('url'))
        data['worker_sw'] = WORKER_SW.get(data.get('worker'), data.get('worker'))
    return data


def _context(svc, force=False):
    if svc not in sa.SERVICES:
        raise Http404
    st = sa.state(svc, force=force)
    st['data'] = _labels(svc, _dates(st.get('data')))
    return {
        'svc': svc,
        'service': sa.SERVICES[svc],
        'site': sa.base_url(svc),
        'key_setting': sa.SERVICES[svc]['key_setting'],
        'st': st,
    }


@staff_required
def services_page(request, svc):
    ctx = _context(svc, force=request.GET.get('upya') == '1')
    from django.conf import settings
    from .services_sso import SERVICES as SSO
    ctx.update(title=ctx['service']['name'], nav=f'svc_{svc}',
               # Kitufe kinaanzisha kuingia kwa akaunti ya Manage (apps/services_sso.py)
               sso_ready=bool(getattr(settings, SSO[svc]['secret_setting'], '')))
    return render(request, 'management/services_admin.html', ctx)


@staff_required
@never_cache
def services_state(request, svc):
    """JSON kwa JS ya ukurasa: sehemu ya kati iliyochorwa upya + kama bado inaleta."""
    ctx = _context(svc)
    return JsonResponse({
        'refreshing': ctx['st']['refreshing'],
        'html': render_to_string('management/_services_body.html', ctx, request=request),
    })
