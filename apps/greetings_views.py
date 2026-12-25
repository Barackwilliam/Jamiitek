"""Manage -> Salamu za sikukuu, na ukurasa wa umma wa kujiondoa (apps/greetings.py)."""
from datetime import date, timedelta

from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.decorators.csrf import csrf_exempt

from . import greetings, holidays
from .management_views import staff_required
from .models import GreetingContact, GreetingDelivery, GreetingOptOut, GreetingSettings, HolidayGreeting

_EMAIL_RE = __import__('re').compile(r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}')


def parse_contacts(text):
    """Mistari ya 'email', 'Jina, email', 'Jina <email>' au CSV -> [(email, jina)] bila marudio."""
    out, seen = [], set()
    for line in (text or '').splitlines():
        m = _EMAIL_RE.search(line)
        if not m:
            continue                                  # kichwa cha CSV au mstari usio na email
        email = greetings._usable(m.group(0))
        if not email or email in seen:
            continue
        seen.add(email)
        rest = (line[:m.start()] + ' ' + line[m.end():])
        name = __import__('re').sub(r'[<>"\';,\t|]+', ' ', rest)
        name = ' '.join(name.split())[:120]
        out.append((email, name))
    return out


def _greeting_for(code):
    """Salamu iliyopo, au mpya kutoka kalendani (maandishi yaliyoandikwa, bila AI)."""
    g = HolidayGreeting.objects.filter(code=code).first()
    if g:
        return g
    occ = holidays.find(code)
    if not occ:
        raise Http404
    return HolidayGreeting.objects.create(code=occ.code, occasion_key=occ.key, name=occ.name, kind=occ.kind,
                                          date=occ.when, copy_source='written', **greetings.written_copy(occ))


@staff_required
@never_cache
def greetings_home(request):
    cfg = GreetingSettings.load()
    action = request.POST.get('action') if request.method == 'POST' else ''
    if action == 'add_contacts':
        text = request.POST.get('emails', '')
        upload = request.FILES.get('file')
        if upload:
            if upload.size > 2 * 1024 * 1024:
                messages.error(request, 'Faili ni kubwa mno (kikomo 2 MB).')
                return redirect('greetings_home')
            text += '\n' + upload.read().decode('utf-8-sig', errors='ignore')
        items = parse_contacts(text)[:5000]
        added = updated = 0
        for email, name in items:
            obj, created = GreetingContact.objects.get_or_create(
                email=email, defaults={'name': name, 'added_by': request.user})
            if created:
                added += 1
            elif (name and not obj.name) or not obj.is_active:
                obj.name = obj.name or name
                obj.is_active = True
                obj.save(update_fields=['name', 'is_active'])
                updated += 1
        if items:
            messages.success(request, f'Email {added} mpya zimeongezwa'
                                      + (f', {updated} zimesasishwa' if updated else '')
                                      + f' ({len(items) - added - updated} zilikuwepo tayari).')
        else:
            messages.error(request, 'Sikupata email yoyote sahihi.')
        return redirect('greetings_home')
    if action in ('save_contact', 'remove_contact'):
        c = GreetingContact.objects.filter(pk=request.POST.get('id') or 0).first()
        if c and action == 'remove_contact':
            c.delete()
            messages.success(request, f'{c.email} ameondolewa kwenye orodha.')
        elif c:
            c.name = (request.POST.get('name') or '').strip()[:120]
            c.save(update_fields=['name'])
            messages.success(request, 'Jina limehifadhiwa.')
        return redirect('greetings_home')
    if action == 'settings':
        mode = request.POST.get('mode')
        if mode in dict(GreetingSettings.MODES):
            cfg.mode = mode
        promo = request.POST.get('promo')
        if promo in dict(GreetingSettings.PROMOS):
            cfg.promo = promo
        cfg.paused = request.POST.get('paused') == '1'
        try:
            cfg.daily_cap = max(0, min(280, int(request.POST.get('daily_cap') or cfg.daily_cap)))
            cfg.batch_size = max(1, min(100, int(request.POST.get('batch_size') or cfg.batch_size)))
        except ValueError:
            messages.error(request, 'Namba si sahihi.')
        cfg.save()
        messages.success(request, 'Mpangilio umehifadhiwa.')
        return redirect('greetings_home')

    today = timezone.localdate()
    saved = {g.code: g for g in HolidayGreeting.objects.filter(date__gte=today - timedelta(days=30))}
    rows = []
    for occ in holidays.upcoming(today - timedelta(days=greetings.GRACE_DAYS), 365):
        rows.append({'occ': occ, 'g': saved.pop(occ.code, None), 'days': (occ.when - today).days})
    for g in saved.values():                      # salamu zilizobadilishiwa tarehe au za nyuma
        rows.append({'occ': holidays.find(g.code), 'g': g, 'days': (g.date - today).days})
    rows.sort(key=lambda r: (r['g'].date if r['g'] else r['occ'].when))

    people = greetings.recipients()
    q = (request.GET.get('q') or '').strip()
    contacts = GreetingContact.objects.all()
    if q:
        contacts = contacts.filter(email__icontains=q) | contacts.filter(name__icontains=q)
    return render(request, 'management/greetings.html', {
        'contacts': contacts[:200], 'contacts_total': GreetingContact.objects.count(), 'q': q,
        'title': 'Salamu za sikukuu', 'nav': 'greetings', 'cfg': cfg, 'rows': rows,
        'total': len(people), 'by_source': sorted(greetings.counts_by_source(people).items()),
        'optouts': GreetingOptOut.objects.count(), 'room': greetings.room_now(cfg),
        'sent_today': greetings._sent_today(),
        'failures': GreetingDelivery.objects.filter(status='failed').select_related('greeting')[:20],
    })


@staff_required
@never_cache
def greeting_detail(request, code):
    g = _greeting_for(code)
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'save' and g.status in ('draft', 'approved'):
            for f in ('subject', 'preheader', 'headline', 'subline', 'body', 'wish'):
                val = (request.POST.get(f) or '').strip()
                if val or f in ('preheader', 'subline', 'wish'):
                    setattr(g, f, val[:HolidayGreeting._meta.get_field(f).max_length or 5000])
            try:
                g.date = date.fromisoformat(request.POST.get('date') or g.date.isoformat())
            except ValueError:
                messages.error(request, 'Tarehe si sahihi.')
            g.copy_source = 'edited'
            g.save()
            messages.success(request, 'Maandishi yamehifadhiwa.')
        elif action == 'rewrite' and g.status == 'draft':
            occ = holidays.find(g.code)
            copy = greetings.ai_copy(occ) if occ else None
            if copy:
                for k, v in copy.items():
                    setattr(g, k, v)
                g.copy_source = 'ai'
                g.save()
                messages.success(request, 'AI imeandika maandishi mapya.')
            else:
                messages.error(request, 'AI haikuweza kuandika sasa — maandishi ya awali yamebaki.')
        elif action == 'test':
            to = (request.user.email or 'info@jamiitek.com').strip()
            ok = greetings.send_test(g, to)
            (messages.success if ok else messages.error)(
                request, f'Barua ya majaribio imetumwa kwa {to}.' if ok else 'Barua ya majaribio haikutoka.')
        elif action in ('approve', 'approve_now') and g.status == 'draft':
            g.status, g.approved_by, g.approved_at = 'approved', request.user, timezone.now()
            g.save(update_fields=['status', 'approved_by', 'approved_at'])
            if action == 'approve_now' and g.date <= timezone.localdate():
                greetings.send_now_in_background()
                messages.success(request, 'Imekubaliwa. Kundi la kwanza linatumwa sasa; mengine kila dakika 15.')
            else:
                messages.success(request, f'Imekubaliwa. Itatumwa {g.date:%d %b %Y} kuanzia saa 12 asubuhi.')
        elif action == 'send_more' and g.status in ('approved', 'sending'):
            greetings.send_now_in_background()
            messages.success(request, 'Kundi jingine linatumwa sasa.')
        elif action == 'unapprove' and g.status == 'approved':
            g.status = 'draft'
            g.save(update_fields=['status'])
            messages.success(request, 'Imerudishwa kwenye rasimu.')
        elif action == 'stop' and g.status in ('approved', 'sending', 'draft'):
            g.status, g.note = 'skipped', 'Imesimamishwa na mmiliki.'
            g.save(update_fields=['status', 'note'])
            messages.success(request, 'Salamu hii haitatumwa (tena).')
        return redirect('greeting_detail', code=g.code)

    stats, rows = greetings.report(g)
    show = request.GET.get('ona', '')
    if show:
        groups = {'delivered': ('delivered', 'opened', 'clicked'), 'opened': ('opened', 'clicked'),
                  'problem': ('bounced', 'spam', 'blocked', 'failed')}
        rows = [d for d in rows if d.outcome in groups.get(show, (show,))]
    return render(request, 'management/greeting_detail.html', {
        'title': g.name, 'nav': 'greetings', 'g': g, 'occ': holidays.find(g.code),
        'sent': stats['sent'], 'stats': stats, 'rows': rows[:500], 'more': max(0, len(rows) - 500), 'show': show,
        'total': len(greetings.recipients()), 'editable': g.status in ('draft', 'approved'),
        'today': timezone.localdate(),
    })


@staff_required
@xframe_options_sameorigin
def greeting_preview(request, code):
    g = _greeting_for(code)
    d = GreetingDelivery.objects.filter(greeting=g, pk=request.GET.get('d') or 0).first() \
        if (request.GET.get('d') or '').isdigit() else None
    if d:                                          # nakala halisi aliyopokea mtu huyu
        _, _, html = greetings.render(g, d.name, d.email)
    else:
        _, _, html = greetings.render(g, request.GET.get('name', 'Asha'))
    return HttpResponse(html)


_PAGE = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>Holiday greetings · JamiiTek</title>
<style>body{margin:0;background:#EEF2FA;font-family:Arial,Helvetica,sans-serif;color:#0B1530}
.c{max-width:460px;margin:12vh auto;background:#fff;border-radius:22px;padding:34px 30px;text-align:center;
box-shadow:0 18px 50px rgba(11,21,48,.12)}h1{font-size:22px;margin:0 0 10px}p{color:#4A5875;line-height:1.6}
button{margin-top:14px;border:0;border-radius:12px;background:#0B1530;color:#fff;font-weight:700;font-size:15px;
padding:14px 26px;cursor:pointer}a{color:#2E5BFF}</style></head><body><div class="c">%s</div></body></html>"""


@csrf_exempt
@never_cache
def greeting_unsubscribe(request, token):
    """GET = kitufe cha kuthibitisha (ili skana za link zisimuondoe mtu). POST = kujiondoa (pia one-click ya Gmail)."""
    email = greetings.email_from_token(token)
    if not email:
        return HttpResponse(_PAGE % '<h1>Link not valid</h1><p>This unsubscribe link is not valid. '
                            'Reply to any of our emails and we will remove you.</p>', status=400)
    if request.method == 'POST':
        GreetingOptOut.objects.get_or_create(email=email.lower())
        return HttpResponse(_PAGE % ('<h1>You are unsubscribed</h1><p>%s will no longer receive holiday '
                                     'greetings from JamiiTek. Emails about your account and services are '
                                     'not affected.</p><p><a href="https://www.jamiitek.com">jamiitek.com</a></p>'
                                     % _esc(email)))
    if GreetingOptOut.objects.filter(email=email.lower()).exists():
        return HttpResponse(_PAGE % ('<h1>Already unsubscribed</h1><p>%s does not receive holiday greetings.</p>'
                                     % _esc(email)))
    return HttpResponse(_PAGE % ('<h1>Unsubscribe from holiday greetings?</h1><p>%s will stop receiving our '
                                 'holiday and national day greetings.</p><form method="post">'
                                 '<button type="submit">Unsubscribe</button></form>' % _esc(email)))


def _esc(s):
    from django.utils.html import escape
    return escape(s)


@csrf_exempt
@never_cache
def greetings_task_endpoint(request):
    """`/tasks/greetings/?token=TASKS_TOKEN` — kwa cron ya nje ya bure (cron-job.org / UptimeRobot).

    Kawaida hakuna haja: ombi lolote kwenye tovuti linaamsha ratiba ya dakika 15 (apps/daily_tasks.py).
    Hii ni njia ya pili inayoweza kupigwa kila dakika 5-15; inarudi papo hapo, kazi inafanyika nyuma,
    na `_lock` + GreetingDelivery zinazuia barua kurudiwa hata ikipigwa mara nyingi.
    """
    import os
    import secrets
    import threading
    from django.http import JsonResponse
    expected = os.getenv('TASKS_TOKEN', '')
    if not expected:
        return JsonResponse({'ok': False, 'error': 'TASKS_TOKEN is not set.'}, status=503)
    given = request.GET.get('token') or request.headers.get('X-Tasks-Token', '')
    if not secrets.compare_digest(str(given), str(expected)):
        return JsonResponse({'ok': False, 'error': 'Invalid token.'}, status=403)

    def work():
        from django.db import connection
        try:
            greetings.run()
        except Exception:
            import logging
            logging.getLogger('jamiitek.greetings').exception('greetings task endpoint failed')
        finally:
            connection.close()
    threading.Thread(target=work, name='jamiitek-greetings-task', daemon=True).start()
    return JsonResponse({'ok': True, 'started': True})
