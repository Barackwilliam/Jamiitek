"""Manage → Wateja: ubao wa leads wa LeadScout na ripoti kamili ya kila lead.

Data inatoka `apps/leads_board.py`. Ubao unasomwa kutoka RAM (haungoji scan);
ripoti ya lead moja inaletwa moja kwa moja. Hatua (Nimetuma, Amejibu...) ni za
staff tu, na hakuna ujumbe unaotumwa kutoka seva yetu.
"""
from django.contrib import messages
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.dateparse import parse_datetime
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from . import leads_board as lb
from .management_views import staff_required

ACTIONS = ('sent', 'replied', 'negotiating', 'won', 'lost', 'skip', 'opt_out', 'redraft',
           'site_template', 'site_ai')   # tovuti ya mfano (scan PR #9, Des 26 2026)
DATE_KEYS = ('updated_at', 'created_at', 'sent_at', 'last_step_at')
SCORE_LABELS = {'design': 'Muonekano', 'mobile': 'Simu', 'speed': 'Kasi',
                'seo': 'Google (SEO)', 'trust': 'Uaminifu'}


def _dates(value):
    if isinstance(value, list):
        return [_dates(v) for v in value]
    if isinstance(value, dict):
        return {k: (parse_datetime(v) or v) if k in DATE_KEYS and isinstance(v, str) else _dates(v)
                for k, v in value.items()}
    return value


def _ctx(force=False):
    st = lb.state(force=force)
    st['data'] = _dates(st.get('data'))
    return {'st': st, 'site': lb.sa.base_url(lb.SVC), 'key_setting': 'LEADSCOUT_ADMIN_KEY'}


@staff_required
def board(request):
    ctx = _ctx(force=request.GET.get('upya') == '1')
    ctx.update(title='Wateja (leads)', nav='svc_leads')
    return render(request, 'management/leads_board.html', ctx)


@staff_required
@never_cache
def board_state(request):
    ctx = _ctx()
    return JsonResponse({
        'refreshing': ctx['st']['refreshing'],
        'html': render_to_string('management/_leads_board_body.html', ctx, request=request),
    })


@staff_required
@require_POST
def run_now(request):
    ok, error = lb.run_now()
    if ok:
        messages.success(request, 'Hatua moja ya mfumo imeanza kwenye scan. Ubao utajisasisha baada ya dakika moja.')
    else:
        messages.error(request, error)
    return redirect('leads_board')


@staff_required
def lead_detail(request, lead_id):
    if not lb.configured():
        return redirect('leads_board')
    report, error = lb.lead_report(lead_id)
    report = _dates(report) if report else None
    scores = []
    if report and report.get('audit') and report['audit'].get('scores'):
        scores = [(SCORE_LABELS.get(k, k), v) for k, v in report['audit']['scores'].items()]
    return render(request, 'management/lead_detail.html', {
        'title': (report or {}).get('business_name') or 'Lead', 'nav': 'svc_leads',
        'lead': report, 'error': error, 'scores': scores, 'site': lb.sa.base_url(lb.SVC),
    })


@staff_required
@require_POST
def lead_action(request, lead_id):
    action = request.POST.get('action', '')
    if action not in ACTIONS:
        raise Http404
    outreach_id = request.POST.get('outreach_id') or None
    data, error = lb.lead_action(lead_id, action, outreach_id=outreach_id)
    if data is None:
        messages.error(request, error)
    elif action == 'site_ai':
        messages.success(request, f"{data.get('business_name') or 'Lead'}: AI inaandaa tovuti ya mfano. "
                                  "Fungua ukurasa huu tena baada ya dakika moja.")
    else:
        messages.success(request, f"{data.get('business_name') or 'Lead'}: {data.get('status_sw', 'imesasishwa')}")
    if request.POST.get('next') == 'board':
        return redirect(reverse('leads_board') + f'#lead-{lead_id}')
    return redirect('lead_detail', lead_id=lead_id)
