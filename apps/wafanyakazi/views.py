"""
Panel ya timu (/manage/wafanyakazi/), endpoint ya cron na API ya wILife.
"""
import json
import os
import secrets
from datetime import datetime, timedelta

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from apps.management_views import staff_required

from . import actions, facebook, kadi, maamuzi, mtihani, ofisi, runner, wilife
from .models import Alama, Kazi, Mtihani, Ripoti
from .team import TEAM, member
from .william import snapshot

def _when(value):
    try:
        return datetime.fromisoformat(value) if value else None
    except ValueError:
        return None


ACTIONS = {'tuma': actions.approve, 'kamilisha': actions.complete, 'achana': actions.dismiss}


# ══════════════════════════════════════════════════════════════
#  PANEL
# ══════════════════════════════════════════════════════════════

@staff_required
def dashboard(request):
    worker = request.GET.get('w', '')
    if worker not in TEAM:
        worker = ''
    view = request.GET.get('hali', 'hai')

    qs = Kazi.objects.all()
    if worker:
        qs = qs.filter(worker=worker)
    if view == 'zilizofungwa':
        qs = qs.exclude(status__in=Kazi.LIVE).order_by('-closed_at')
    else:
        view = 'hai'
        # 'awaiting' < 'open' kialfabeti: zinazosubiri idhini zinakaa juu
        qs = qs.filter(status__in=Kazi.LIVE).order_by('status', 'priority', '-created_at')

    def build_tasks():
        tasks = list(qs[:100])
        for kazi in tasks:
            kazi.who = member(kazi.worker)
            if kazi.channel == 'whatsapp' and kazi.recipient_phone:
                kazi.wa = actions.wa_link(kazi.recipient_phone, kazi.draft)
        return tasks

    # Data inakaa RAM hadi dakika 2 (apps/speed.py panel_cache): inafutika papo hapo
    # kazi/ripoti yoyote ikihifadhiwa au ukibonyeza kitufe chochote cha panel.
    from apps.speed import panel_cache, together
    # Ofisi kwanza: inaendeshwa kwenye thread hii, na maswali yake yenyewe yanaenda kwa pamoja
    office, tasks = together(
        lambda: panel_cache('timu:office', _office_data, warm=True),
        lambda: panel_cache(f'timu:tasks:{worker}:{view}', build_tasks),
    )
    team = office['team']

    return render(request, 'wafanyakazi/dashboard.html', dict(
        office,
        nav='wafanyakazi', title='Ofisi ya timu',
        lead=team[0], staff=team[1:],
        tasks=tasks, worker=worker, view=view,
        current=next((w for w in team if w['slug'] == worker), None),
        awaiting_total=office['counts']['awaiting'],
    ))


def _office_data():
    # Maswali ~18 yasiyotegemeana: yanaenda kwa pamoja (apps/speed.py together).
    # Awali moja baada ya jingine, ~3.4s kila baada ya kubonyeza kitufe (Des 22 2026).
    from apps.speed import together
    team, (says, says_report), feed, counts, reports, last_run, scores = together(
        lambda: ofisi.team(snapshot()),
        ofisi.william_says,
        ofisi.feed,
        ofisi.counts,
        lambda: list(Ripoti.objects.all()[:6]),
        lambda: Alama.get('run:last'),
        lambda: kadi.scores(timezone.now()),
    )
    return {
        'team': team,
        'feed': feed, 'counts': counts,
        'william_says': says, 'william_report': says_report,
        'reports': reports,
        'last_run': _when(last_run),
        'wilife_ready': wilife.is_configured(),
        'facebook_ready': facebook.is_configured(),
        'kadi': [r for r in scores if r['rasimu'] or r['zimekataliwa']],
    }


@staff_required
@require_POST
def decisions_now(request):
    """Tuma orodha ya maamuzi kwenye WhatsApp yako sasa hivi."""
    result = maamuzi.send(timezone.now())
    if result == 'hakuna kinachosubiri':
        messages.success(request, 'Hakuna kinachosubiri uamuzi wako sasa hivi.')
    elif result == 'haikufika':
        messages.error(request, 'Orodha haikufika. Angalia kama JamiiBot imeunganishwa na WhatsApp.')
    else:
        messages.success(request, f'Orodha ya maamuzi imetumwa ({result}). Jibu kwenye WhatsApp, mfano "1 ndio 2 hapana".')
    return redirect('wafanyakazi_dashboard')


@staff_required
@require_POST
def task_action(request, pk, action):
    if action not in ACTIONS:
        return redirect('wafanyakazi_dashboard')
    kazi = get_object_or_404(Kazi, pk=pk)
    if action == 'tuma':
        ok, message = actions.approve(kazi.pk, draft=request.POST.get('draft'),
                                      photo=request.FILES.get('picha') if kazi.channel == 'social' else None)
    else:
        ok, message = ACTIONS[action](kazi.pk)
    (messages.success if ok else messages.error)(request, message)
    back = request.POST.get('next') or ''
    return redirect(back if back.startswith('/manage/wafanyakazi/') else 'wafanyakazi_dashboard')


@staff_required
@require_POST
def run_now(request):
    report = request.POST.get('ripoti') or None
    if report not in (None, 'asubuhi', 'jioni', 'wiki'):
        report = None
    runner.run_in_background(force_report=report)
    messages.success(request, 'Timu imeanza kazi — onyesha ukurasa upya baada ya dakika moja.'
                     + (' Ripoti itatumwa ikikamilika.' if report else ''))
    return redirect('wafanyakazi_dashboard')


@staff_required
def exam(request):
    """Mtihani wa umahiri: rasimu za mfano kwenye data halisi, bila kuhifadhi wala kutuma."""
    if request.method == 'POST':
        if Mtihani.objects.filter(status=Mtihani.RUNNING,
                                  created_at__gte=timezone.now() - timedelta(minutes=10)).exists():
            messages.error(request, 'Mtihani mmoja tayari unaendelea.')
        else:
            mtihani.run_in_background()
            messages.success(request, 'Mtihani umeanza — utachukua dakika 1–2. Ukurasa utajisasisha.')
        return redirect('wafanyakazi_exam')
    latest = Mtihani.objects.first()
    return render(request, 'wafanyakazi/mtihani.html', {
        'nav': 'wafanyakazi', 'title': 'Mtihani wa umahiri',
        'exam': latest, 'r': latest.result if latest else {},
        'history': Mtihani.objects.exclude(pk=getattr(latest, 'pk', None))[:5],
    })


def _trend(history):
    weeks = [{'week': h.week[5:], 'clicks': (h.totals or {}).get('clicks', 0)} for h in reversed(history)]
    top = max([w['clicks'] for w in weeks] + [1])
    for w in weeks:
        w['h'] = max(4, round(w['clicks'] / top * 76))   # px — nguzo ndefu zaidi = 76px
    return weeks


@staff_required
def seo_report(request):
    """Ripoti ya SEO ya Grace (Google Search Console) — /manage/seo/."""
    from apps.seo import gsc

    from . import seo
    from .models import SeoRipoti

    if request.method == 'POST':
        if not gsc.is_configured():
            messages.error(request, 'Search Console bado haijaunganishwa — angalia hatua hapa chini.')
        else:
            import threading

            from django.db import connection

            def target():
                try:
                    seo.audit(timezone.localtime(), force=True)
                except Exception:
                    seo.logger.exception('[seo] ukaguzi wa mkono')
                finally:
                    connection.close()

            threading.Thread(target=target, name='jamiitek-seo', daemon=True).start()
            messages.success(request, 'Grace ameanza ukaguzi — onyesha ukurasa upya baada ya dakika moja.')
        return redirect('wafanyakazi_seo')

    history = list(SeoRipoti.objects.all()[:8])
    latest = history[0] if history else None
    change = {}
    if latest and latest.totals and latest.previous:
        for k in ('clicks', 'impressions', 'ctr', 'position'):
            now_v, old_v = latest.totals.get(k, 0), latest.previous.get(k, 0)
            change[k] = {'diff': round(now_v - old_v, 4 if k == 'ctr' else 1),
                         # asilimia ya 0→1056 (+105500%) haina maana — inaonyeshwa tu
                         # kipindi kilichopita kikiwa na data ya kutosha
                         'pct': (round((now_v - old_v) / old_v * 100)
                                 if k in ('clicks', 'impressions') and old_v >= 20 else None)}
        change['ctr']['pts'] = round(change['ctr']['diff'] * 100, 1)
    pending = (Kazi.objects.filter(channel='seo', status__in=Kazi.LIVE)
               .order_by('priority', '-created_at'))
    from .models import SeoBadiliko
    applied = list(SeoBadiliko.objects.all()[:12])
    for change in applied:
        change.state, change.note = change.verdict
        change.b_ctr = round((change.before or {}).get('ctr', 0) * 100, 1)
        change.a_ctr = round((change.after or {}).get('ctr', 0) * 100, 1)
    return render(request, 'wafanyakazi/seo.html', {
        'nav': 'seo', 'title': 'SEO ya Google',
        'configured': gsc.is_configured(), 'site_url': gsc.site_url(),
        'service_email': (gsc.credentials() or {}).get('client_email', ''),
        'r': latest, 'change': change, 'trend': _trend(history),
        'ctr_pct': round((latest.totals or {}).get('ctr', 0) * 100, 1) if latest else 0,
        'pending': pending, 'applied': applied,
        'grace': member('grace'), 'min_impressions': seo.MIN_IMPRESSIONS, 'days': seo.DAYS,
    })


# ══════════════════════════════════════════════════════════════
#  CRON  — /tasks/wafanyakazi/?token=TASKS_TOKEN
# ══════════════════════════════════════════════════════════════

@require_GET
def cron(request):
    expected = os.getenv('TASKS_TOKEN', '')
    if not expected:
        return JsonResponse({'ok': False, 'error': 'TASKS_TOKEN is not set.'}, status=503)
    given = request.GET.get('token') or request.headers.get('X-Tasks-Token', '')
    if not secrets.compare_digest(str(given), str(expected)):
        return JsonResponse({'ok': False, 'error': 'Invalid token.'}, status=403)
    runner.run_in_background()
    return JsonResponse({'ok': True, 'status': 'started'})


# ══════════════════════════════════════════════════════════════
#  API YA wILife  — header X-Workers-Token
# ══════════════════════════════════════════════════════════════

def _api_auth(request):
    expected = wilife.token()
    if not expected:
        return JsonResponse({'ok': False, 'error': 'WORKERS_API_TOKEN is not set.'}, status=503)
    given = request.headers.get('X-Workers-Token', '')
    if not secrets.compare_digest(str(given), str(expected)):
        return JsonResponse({'ok': False, 'error': 'forbidden'}, status=403)
    return None


def _task_json(kazi):
    return {
        'id': kazi.pk, 'worker': kazi.worker, 'worker_name': member(kazi.worker)['name'],
        'title': kazi.title, 'status': kazi.status, 'priority': kazi.priority,
        'channel': kazi.channel, 'recipient': kazi.recipient_email or kazi.recipient_phone,
        'recipient_name': kazi.recipient_name, 'draft': kazi.draft, 'link': kazi.link,
        'created_at': kazi.created_at.isoformat(timespec='minutes'),
        'wilife_code': kazi.wilife_code,
    }


@csrf_exempt
@require_GET
def api_status(request):
    denied = _api_auth(request)
    if denied:
        return denied
    latest = Ripoti.objects.first()
    awaiting = Kazi.objects.filter(status=Kazi.AWAITING).order_by('priority', 'created_at')[:20]
    return JsonResponse({
        'ok': True,
        'last_run': _when(Alama.get('run:last')),
        'team': [{k: w[k] for k in ('slug', 'name', 'role', 'open', 'awaiting', 'stale')}
                 for w in snapshot()],
        'awaiting': [_task_json(k) for k in awaiting],
        'report': {'kind': latest.kind, 'date': latest.date.isoformat(), 'text': latest.text}
        if latest else None,
    })


def _body(request):
    try:
        return json.loads(request.body or b'{}')
    except ValueError:
        return {}


@csrf_exempt
@require_POST
def api_approve(request, pk):
    denied = _api_auth(request)
    if denied:
        return denied
    ok, message = actions.approve(pk, draft=_body(request).get('draft'))
    return JsonResponse({'ok': ok, 'message': message})


@csrf_exempt
@require_POST
def api_reject(request, pk):
    denied = _api_auth(request)
    if denied:
        return denied
    ok, message = actions.dismiss(pk, 'Umekataa kupitia wILife.')
    return JsonResponse({'ok': ok, 'message': message})


@csrf_exempt
@require_POST
def api_run(request):
    denied = _api_auth(request)
    if denied:
        return denied
    report = _body(request).get('ripoti')
    runner.run_in_background(force_report=report if report in ('asubuhi', 'jioni') else None)
    return JsonResponse({'ok': True, 'status': 'started'})


# ══════════════════════════════════════════════════════════════
#  KITABU CHA UKWELI · MIRADI · MASOMO  — ndani ya panel ya timu
#  (bila kupelekwa kwenye Django admin)
# ══════════════════════════════════════════════════════════════

def _sync_jamiibot(request):
    from .ukweli import sync_jamiibot
    try:
        if sync_jamiibot():
            messages.success(request, 'JamiiBot imesasishwa na taarifa hizi.')
    except Exception as exc:  # pragma: no cover - inategemea chatbot
        messages.warning(request, f'Kitabu kimehifadhiwa, ila JamiiBot haikusasishwa: {exc}')


@staff_required
def kitabu(request):
    """Kitabu cha ukweli: bei, namba na saa ambazo timu nzima na JamiiBot hutumia."""
    from django.utils.text import slugify

    from .models import Ukweli

    if request.method == 'POST':
        futa = request.POST.get('futa')
        if futa:
            Ukweli.objects.filter(pk=futa).delete()
            messages.success(request, 'Taarifa imefutwa kwenye kitabu.')
            _sync_jamiibot(request)
            return redirect('wafanyakazi_kitabu')
        changed = 0
        for u in Ukweli.objects.all():
            value = (request.POST.get(f'u{u.pk}') or '').strip()[:400]
            if value and value != u.thamani:
                u.thamani = value
                u.save(update_fields=['thamani', 'updated_at'])
                changed += 1
        jina = (request.POST.get('jina') or '').strip()[:120]
        thamani = (request.POST.get('thamani') or '').strip()[:400]
        if jina and thamani:
            base = slugify(jina)[:50] or 'ukweli'
            key, n = base, 2
            while Ukweli.objects.filter(key=key).exists():
                key, n = f'{base}-{n}', n + 1
            Ukweli.objects.create(key=key, jina=jina, thamani=thamani,
                                  kundi=(request.POST.get('kundi') or 'Jumla').strip()[:40] or 'Jumla',
                                  order=Ukweli.objects.count() + 1)
            changed += 1
        if changed:
            messages.success(request, f'Kitabu kimehifadhiwa ({changed} {"badiliko" if changed == 1 else "mabadiliko"}).')
            _sync_jamiibot(request)
        else:
            messages.info(request, 'Hakuna kilichobadilika.')
        return redirect('wafanyakazi_kitabu')

    groups = {}
    for u in Ukweli.objects.all():
        groups.setdefault(u.kundi or 'Jumla', []).append(u)
    return render(request, 'wafanyakazi/kitabu.html', {
        'nav': 'wafanyakazi', 'title': 'Kitabu cha ukweli',
        'groups': groups.items(), 'kundi_list': sorted(groups),
    })


def _mradi_form():
    from django import forms

    from .models import Mradi

    class MradiForm(forms.ModelForm):
        class Meta:
            model = Mradi
            fields = ('jina', 'aina', 'mteja', 'simu', 'email', 'status', 'asilimia', 'deadline',
                      'live_url', 'kilichofanyika', 'kinachofuata')
            labels = {'jina': 'Jina la mradi', 'aina': 'Aina', 'mteja': 'Mteja', 'simu': 'Simu ya mteja',
                      'email': 'Email ya mteja', 'status': 'Hali', 'asilimia': 'Maendeleo (%)',
                      'deadline': 'Tarehe ya kukabidhi', 'live_url': 'Link ya mradi (ukiwa hewani)',
                      'kilichofanyika': 'Kilichofanyika wiki hii', 'kinachofuata': 'Kinachofuata'}
            widgets = {'deadline': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
                       'kilichofanyika': forms.Textarea(attrs={'rows': 3}),
                       'kinachofuata': forms.Textarea(attrs={'rows': 2})}

        def clean_asilimia(self):
            return min(max(self.cleaned_data.get('asilimia') or 0, 0), 100)

    return MradiForm


@staff_required
def miradi(request):
    """Miradi ya wateja: hali, asilimia na ripoti za Ijumaa."""
    from .models import Mradi

    hali = request.GET.get('hali', 'hai')
    qs = Mradi.objects.all().order_by('-updated_at')
    if hali == 'hai':
        qs = qs.exclude(status=Mradi.HANDED)
    elif hali == 'zilizokabidhiwa':
        qs = qs.filter(status=Mradi.HANDED)
    else:
        hali = 'zote'
    stale = timezone.now() - timedelta(days=7)
    rows = list(qs[:200])
    for m in rows:
        m.stale = m.status == Mradi.ACTIVE and m.updated_at < stale
    return render(request, 'wafanyakazi/miradi.html', {
        'nav': 'wafanyakazi', 'title': 'Miradi', 'miradi': rows, 'hali': hali,
    })


@staff_required
def mradi(request, pk=None):
    """Ongeza au badilisha mradi."""
    from .models import Mradi

    obj = get_object_or_404(Mradi, pk=pk) if pk else None
    Form = _mradi_form()
    if request.method == 'POST':
        if obj and request.POST.get('futa'):
            obj.delete()
            messages.success(request, 'Mradi umefutwa.')
            return redirect('wafanyakazi_miradi')
        form = Form(request.POST, instance=obj)
        if form.is_valid():
            saved = form.save()
            messages.success(request, f'Mradi "{saved.jina}" umehifadhiwa.'
                             + (' Timu itaandaa makabidhiano, ombi la review na kesi ya mafanikio.'
                                if saved.status == Mradi.HANDED and not saved.handed_at else ''))
            return redirect('wafanyakazi_miradi')
    else:
        form = Form(instance=obj)
    return render(request, 'wafanyakazi/mradi.html', {
        'nav': 'wafanyakazi', 'title': obj.jina if obj else 'Mradi mpya', 'form': form, 'obj': obj,
    })


@staff_required
def masomo(request):
    """Timu imejifunza nini kutoka kwa marekebisho yako. Futa somo lisilofaa."""
    from .models import Somo

    if request.method == 'POST' and request.POST.get('futa'):
        Somo.objects.filter(pk=request.POST['futa']).delete()
        messages.success(request, 'Somo limefutwa. Timu haitalitumia tena.')
        back = request.POST.get('next') or ''
        return redirect(back if back.startswith('/manage/wafanyakazi/') else 'wafanyakazi_masomo')
    worker = request.GET.get('w', '')
    qs = Somo.objects.select_related('kazi')
    if worker in TEAM:
        qs = qs.filter(worker=worker)
    else:
        worker = ''
    rows = list(qs[:150])
    for s in rows:
        s.who = member(s.worker)
    return render(request, 'wafanyakazi/masomo.html', {
        'nav': 'wafanyakazi', 'title': 'Masomo ya timu', 'masomo': rows, 'worker': worker,
        'team': [dict(TEAM[s], slug=s) for s in TEAM if s != 'william'],
    })
