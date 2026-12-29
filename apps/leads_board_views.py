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

from . import lead_prompt
from . import lead_site_styles
from . import leads_board as lb
from .management_views import staff_required
from .models import LeadPrompt

ACTIONS = ('sent', 'replied', 'negotiating', 'won', 'lost', 'skip', 'opt_out', 'redraft',
           'site_template', 'site_ai',   # tovuti ya mfano (scan PR #9, Des 26 2026)
           'not_whatsapp')               # namba si ya WhatsApp -> SMS (Des 28 2026)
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
    style_key = request.GET.get('mtindo', '')
    if style_key not in lead_site_styles.STYLE_BY_KEY:
        style_key = ''
    ctx = {
        'title': (report or {}).get('business_name') or 'Lead', 'nav': 'svc_leads',
        'lead': report, 'error': error, 'scores': scores, 'site': lb.sa.base_url(lb.SVC),
        'site_prompt': lead_prompt.for_lead(report, style_key) if report else '',
    }
    if report:   # mtindo wa tovuti ya mfano (Des 29 2026), mmiliki anaweza kubadilisha
        ind, style, palette = lead_site_styles.choose(report, style_key)
        ctx.update(site_industry=ind.label_sw, site_style=style, site_palette=palette[0],
                   site_styles=lead_site_styles.options_for(report, style_key))
    return render(request, 'management/lead_detail.html', ctx)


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


GROUP_LABELS = {
    'hotels': 'Hoteli na malazi', 'food': 'Chakula na vinywaji', 'health': 'Afya',
    'shops': 'Maduka', 'offices': 'Ofisi na huduma', 'schools': 'Shule na mafunzo',
    'trades': 'Mafundi na ujenzi',
}
ZIP_LIMIT = 15 * 1024 * 1024


@staff_required
def templates_page(request):
    """Manage → Wateja → Templates: orodha, kupakia zip, kuhakiki, kuwasha/kuzima."""
    if not lb.configured():
        return redirect('leads_board')
    data, error = lb.templates()
    items = (data or {}).get('templates', [])
    for t in items:
        groups = [g for g in (t.get('groups') or '').split(',') if g]
        t['group_names'] = ('Zote' if not groups or groups == ['zote']
                            else ', '.join(GROUP_LABELS.get(g, g) for g in groups))
    return render(request, 'management/lead_templates.html', {
        'title': 'Templates za tovuti', 'nav': 'svc_leads', 'templates': items,
        'error': error, 'groups': GROUP_LABELS.items(),
        'prompt_text': lead_prompt.current_text(), 'prompt_max': lead_prompt.MAX_CHARS,
        'prompt_is_default': not LeadPrompt.objects.exclude(text='').exists(),
    })


@staff_required
@require_POST
def template_save(request, template_id=None):
    form = {}
    if 'name' in request.POST:
        form['name'] = request.POST.get('name', '')
    if 'groups' in request.POST or template_id is None:
        form['groups'] = ','.join(request.POST.getlist('groups')) or 'zote'
    if 'active' in request.POST:
        form['active'] = request.POST.get('active')
    upload = request.FILES.get('zip')
    if upload is not None and upload.size > ZIP_LIMIT:
        messages.error(request, 'Zip ni kubwa kuliko MB 15.')
        return redirect('lead_templates')
    if template_id is None and upload is None:
        messages.error(request, 'Chagua zip ya template.')
        return redirect('lead_templates')
    data, error = lb.template_save(form, upload, template_id=template_id)
    if data is None:
        messages.error(request, error)
    elif template_id is None:
        messages.success(request, f"Template \"{data.get('name')}\" imepakiwa ({data.get('files')} faili). "
                                  "Bonyeza Hakiki uone inavyojazwa.")
    else:
        messages.success(request, f"Template \"{data.get('name')}\" imesasishwa.")
    return redirect('lead_templates')


@staff_required
@require_POST
def template_delete(request, template_id):
    data, error = lb.template_delete(template_id)
    if data is None:
        messages.error(request, error)
    else:
        messages.success(request, 'Template imefutwa. Tovuti zilizotumia template hii sasa zinaonyesha ukurasa wa msingi.')
    return redirect('lead_templates')


@staff_required
@require_POST
def lead_site_upload(request, lead_id):
    """Mmiliki, Des 27 2026: "nataka niwaandalie code na kuweka kwenye ile website ya
    sample". Zip ya biashara hii tu inakuwa tovuti yake ya mfano (link ile ile)."""
    upload = request.FILES.get('zip')
    if upload is None:
        messages.error(request, 'Chagua zip ya tovuti ya biashara hii.')
    elif upload.size > ZIP_LIMIT:
        messages.error(request, 'Zip ni kubwa kuliko MB 15.')
    else:
        data, error = lb.lead_site_upload(lead_id, upload)
        if data is None:
            messages.error(request, error)
        else:
            messages.success(request, f"{data.get('business_name') or 'Lead'}: tovuti yako imewekwa kwenye "
                                      "link ya mfano, na rasimu ambazo hazijatumwa zimeandikwa upya.")
    return redirect('lead_detail', lead_id=lead_id)


@staff_required
@require_POST
def prompt_save(request):
    """Hifadhi prompt ya mmiliki, au irudishe ya JamiiTek ('rudisha')."""
    row = LeadPrompt.objects.order_by('pk').first() or LeadPrompt()
    if request.POST.get('rudisha'):
        row.text = ''
        messages.success(request, 'Prompt imerudishwa kuwa ile ya JamiiTek.')
    else:
        text = (request.POST.get('text') or '').strip()
        if len(text) > lead_prompt.MAX_CHARS:
            messages.error(request, f'Prompt ni ndefu kuliko herufi {lead_prompt.MAX_CHARS:,}.')
            return redirect(reverse('lead_templates') + '#prompt')
        row.text = '' if text == lead_prompt.default_text().strip() else text
        messages.success(request, 'Prompt imehifadhiwa. Kitufe "Nakili prompt ya biashara hii" '
                                  'kwenye kila lead sasa kinaitumia.')
    row.updated_by = request.user
    row.save()
    return redirect(reverse('lead_templates') + '#prompt')
