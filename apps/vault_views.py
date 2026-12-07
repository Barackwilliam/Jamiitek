"""
Manage → Credentials: vault ya logins za wateja (superuser tu).

Ulinzi:
- Superuser pekee ndiye anaingia.
- Kuona/kunakili password, au kuongeza/kubadilisha/kufuta, kunahitaji
  "kufungua" vault kwa code ya 2FA (au password ya Manage). Inakaa wazi
  dakika 15 kwa session hiyo tu.
- Makosa 5 mfululizo yanafunga kufungua kwa dakika 15.
- Kila kitendo kinaandikwa VaultLog. Hakuna export wala email.
"""
import time
from functools import wraps

from django.contrib import messages
from django.core.cache import cache
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from . import two_factor
from .crypto import encryption_available
from .models import Client, VaultEntry, VaultLog, VaultProject

UNLOCK_SECONDS = 15 * 60
SESSION_KEY = 'vault_unlocked'
MAX_FAILS = 5


def _ip(request):
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    return xff.split(',')[0].strip() if xff else request.META.get('REMOTE_ADDR')


def _log(request, action, project=None, label=''):
    VaultLog.objects.create(user=request.user, project=project, label=label[:200],
                            action=action, ip=_ip(request))


def superuser_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(f'/manage/login/?next={request.path}')
        if not request.user.is_superuser:
            messages.error(request, 'Credentials ni kwa superuser pekee.')
            return redirect('/manage/')
        return view(request, *args, **kwargs)
    return wrapper


def unlocked_for(request, grace=0):
    """Sekunde zilizobaki kabla vault haijajifunga (0 = imefungwa).

    `grace` inatumika tu kwa kuhifadhi fomu: aliyeanza kujaza ikiwa wazi
    asipoteze alichoandika kwa sababu dakika 15 zimepita.
    """
    data = request.session.get(SESSION_KEY) or {}
    if data.get('uid') != request.user.pk:
        return 0
    return max(0, int(data.get('until', 0) + grace - time.time()))


def _fail_key(user):
    return f'jamiitek:vault-fail:{user.pk}'


def _check_secret(request, code):
    """Code ya 2FA (bila kurudia hatua iliyotumika) au password ya Manage."""
    code = (code or '').strip()
    if not code:
        return False
    rec = two_factor._record(request.user)
    secret = two_factor.decrypt(rec.secret_encrypted) if rec and rec.confirmed else None
    if secret and code.replace(' ', '').isdigit():
        step = two_factor.match_step(secret, code)
        if step is not None and step > rec.last_step:
            rec.last_step = step
            rec.save(update_fields=['last_step'])
            return True
    return request.user.check_password(code)


@superuser_required
@require_POST
def vault_unlock(request):
    ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest'
    fails = cache.get(_fail_key(request.user), 0)
    if fails >= MAX_FAILS:
        msg = 'Umekosea mara nyingi. Subiri dakika 15 ujaribu tena.'
        return JsonResponse({'ok': False, 'error': msg}, status=429) if ajax else _back(request, msg)

    if _check_secret(request, request.POST.get('code')):
        cache.delete(_fail_key(request.user))
        request.session[SESSION_KEY] = {'uid': request.user.pk, 'until': time.time() + UNLOCK_SECONDS}
        _log(request, 'unlock')
        if ajax:
            return JsonResponse({'ok': True, 'seconds': UNLOCK_SECONDS})
        return redirect(_safe_next(request))

    cache.set(_fail_key(request.user), fails + 1, UNLOCK_SECONDS)
    _log(request, 'fail')
    msg = 'Code si sahihi. Angalia saa ya simu yako ujaribu tena.'
    return JsonResponse({'ok': False, 'error': msg}, status=403) if ajax else _back(request, msg)


def _safe_next(request):
    nxt = request.POST.get('next') or ''
    return nxt if nxt.startswith('/manage/credentials/') else '/manage/credentials/'


def _back(request, msg):
    messages.error(request, msg)
    return redirect(_safe_next(request))


@superuser_required
@require_POST
def vault_lock(request):
    request.session.pop(SESSION_KEY, None)
    return redirect('vault_list')


@superuser_required
def vault_list(request):
    q = (request.GET.get('q') or '').strip()
    kind = request.GET.get('kind') or ''
    projects = VaultProject.objects.select_related('client').annotate(n=Count('entries'))
    if q:
        projects = projects.filter(
            Q(name__icontains=q) | Q(url__icontains=q) | Q(client__name__icontains=q)
            | Q(client_name__icontains=q) | Q(entries__platform__icontains=q)
            | Q(entries__username__icontains=q)).distinct()
    if kind in dict(VaultProject.KINDS):
        projects = projects.filter(kind=kind)
    projects = list(projects)
    platforms = {}
    for e in VaultEntry.objects.filter(project__in=projects).values('project_id', 'platform'):
        platforms.setdefault(e['project_id'], []).append(e['platform'])
    for p in projects:
        p.platforms = platforms.get(p.pk, [])
    return render(request, 'management/vault_list.html', {
        'nav': 'vault', 'projects': projects, 'q': q, 'kind': kind,
        'kinds': VaultProject.KINDS, 'unlocked': unlocked_for(request),
        'total_entries': VaultEntry.objects.count(),
    })


@superuser_required
def vault_detail(request, pk):
    project = get_object_or_404(VaultProject.objects.select_related('client'), pk=pk)
    return render(request, 'management/vault_detail.html', {
        'nav': 'vault', 'p': project, 'entries': project.entries.all(),
        'logs': project.logs.select_related('user')[:30],
        'unlocked': unlocked_for(request),
    })


@superuser_required
@require_POST
def vault_reveal(request, pk):
    """JSON ya password/ziada ya sehemu moja — vault ikiwa wazi tu."""
    entry = get_object_or_404(VaultEntry.objects.select_related('project'), pk=pk)
    if not unlocked_for(request):
        return JsonResponse({'ok': False, 'locked': True}, status=403)
    action = 'copy' if request.POST.get('action') == 'copy' else 'view'
    _log(request, action, entry.project, f'{entry.platform} ({entry.get_category_display()})')
    s = entry.secret or {}
    return JsonResponse({'ok': True, 'password': s.get('password', ''), 'extra': s.get('extra', '')})


def _entries_from_post(post):
    """Sehemu kutoka fomu: e-<i>-category, e-<i>-platform, … (i = 0..n)."""
    rows = []
    for i in range(int(post.get('e-count') or 0)):
        get = lambda f: (post.get(f'e-{i}-{f}') or '').strip()  # noqa: E731
        if get('remove') == '1':
            rows.append({'id': get('id'), 'remove': True})
            continue
        if not (get('platform') or get('username') or get('password')):
            continue
        cat = get('category')
        rows.append({
            'id': get('id'), 'remove': False,
            'category': cat if cat in dict(VaultEntry.CATEGORIES) else 'other',
            'platform': get('platform')[:80] or 'Bila jina', 'login_url': get('login_url')[:300],
            'username': get('username')[:200], 'password': post.get(f'e-{i}-password') or '',
            'extra': (post.get(f'e-{i}-extra') or '').strip(), 'order': i,
        })
    return rows


@superuser_required
def vault_form(request, pk=None):
    project = get_object_or_404(VaultProject, pk=pk) if pk else None
    if not unlocked_for(request, grace=30 * 60 if request.method == 'POST' else 0):
        return render(request, 'management/vault_unlock.html', {
            'nav': 'vault', 'next': request.path, 'p': project})
    if not encryption_available():
        messages.error(request, 'FERNET_KEY haijawekwa kwenye Render — passwords haziwezi kuhifadhiwa.')
        return redirect('vault_list')

    if request.method == 'POST':
        name = (request.POST.get('name') or '').strip()
        if not name:
            messages.error(request, 'Weka jina la website au app.')
            return redirect(request.path)
        created = project is None
        project = project or VaultProject()
        project.name = name[:120]
        kind = request.POST.get('kind')
        project.kind = kind if kind in dict(VaultProject.KINDS) else 'website'
        project.url = (request.POST.get('url') or '').strip()[:300]
        cid = request.POST.get('client') or ''
        project.client = Client.objects.filter(pk=cid).first() if cid.isdigit() else None
        project.client_name = '' if project.client else (request.POST.get('client_name') or '').strip()[:120]
        project.notes = (request.POST.get('notes') or '').strip()
        project.save()
        _log(request, 'create' if created else 'update', project, project.name)

        existing = {str(e.pk): e for e in project.entries.all()}
        for row in _entries_from_post(request.POST):
            entry = existing.get(row['id'])
            if row['remove']:
                if entry:
                    _log(request, 'delete', project, entry.platform)
                    entry.delete()
                continue
            is_new = entry is None
            entry = entry or VaultEntry(project=project)
            changed_pw = bool(row['password'])
            for f in ('category', 'platform', 'login_url', 'username', 'order'):
                setattr(entry, f, row[f])
            secret = dict(entry.secret or {})
            if changed_pw:  # password tupu kwenye edit = bakisha ile ya zamani
                secret['password'] = row['password']
            secret['extra'] = row['extra']
            entry.secret = secret
            entry.save()
            if not created and (is_new or changed_pw):
                _log(request, 'create' if is_new else 'update', project,
                     f'{entry.platform}{"" if is_new else " · password mpya"}')
        messages.success(request, f'"{project.name}" imehifadhiwa.')
        return redirect('vault_detail', pk=project.pk)

    entries = list(project.entries.all()) if project else []
    if not entries:
        entries = [VaultEntry(category=c) for c in ('hosting', 'database')]
    return render(request, 'management/vault_form.html', {
        'nav': 'vault', 'p': project, 'entries': entries,
        'kinds': VaultProject.KINDS, 'categories': VaultEntry.CATEGORIES,
        'clients': Client.objects.order_by('name').only('id', 'name'),
        'unlocked': unlocked_for(request),
    })


@superuser_required
@require_POST
def vault_delete(request, pk):
    project = get_object_or_404(VaultProject, pk=pk)
    if not unlocked_for(request):
        messages.error(request, 'Fungua vault kwanza ndipo ufute.')
        return redirect('vault_detail', pk=pk)
    _log(request, 'delete', None, f'{project.name} (mradi mzima)')
    project.delete()
    messages.success(request, 'Imefutwa.')
    return redirect('vault_list')
