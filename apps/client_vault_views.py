"""
Manage → Picha & Faili → sehemu ya siri (Des 28 2026).

William: "Pale kwenye kuhifadhi picha weka sehemu ya Siri Ambayo itafunguka kwa
namba maalumu ambazo nitazijua Mimi tu na hiyo sehemu iwe ya maficho
isijulikane kama kimehufadhiwa kitu".

Jinsi inavyofanya kazi:
- Hakuna kitufe, menyu, hesabu wala ujumbe unaoonyesha kuwa sehemu hii ipo.
  Faili zake zina `hidden=True`, na `ClientFile.objects` haizioni kamwe (orodha,
  utafutaji, hesabu, albamu, ZIP, `client_file_raw`). Ni `ClientFile.vault` tu.
- Kuingia: superuser anaandika namba yake (tarakimu 6-12) kwenye kisanduku cha
  "Tafuta" cha Picha & Faili na kubonyeza Enter. JavaScript inaituma kwa POST
  (si kwenye URL, ili isiingie history wala logs) kwa `client_files_find`.
  Ikiwa sahihi, sehemu ya siri inafunguka; isipokuwa sahihi, utafutaji wa
  kawaida unaendelea kama kawaida, bila ishara yoyote.
- Namba haihifadhiwi: hash ya Django (Argon2id) kwenye `FileVaultPin`.
  Anaiweka/kuibadilisha mwenyewe kwenye `/manage/files/siri/namba/` kwa
  password ya Manage au code ya 2FA (ndiyo njia ya kuisahau namba pia).
- Makosa 5 mfululizo yanafunga kufungua kwa dakika 15, kisha 30, 60...
  (mpaka saa 24). Kufungiwa hakuonyeshwi: utafutaji unaendelea kama kawaida.
- Inakaa wazi dakika 10 tangu ulipogusa mara ya mwisho, kisha inajifunga.
- Kila superuser ana sehemu yake (faili alizopakia yeye tu).
- Picha na video zinatoka Supabase (bucket ya siri) kwa link ya dakika 10 tu.
"""
import hashlib
import logging
import re
import threading
import time
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.hashers import check_password, make_password
from django.core.cache import cache
from django.db.models import Count
from django.http import Http404, JsonResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import content_disposition_header
from django.views.decorators.http import require_POST

from . import storage, storage_usage
from .client_files_models import ClientFile, FileVaultPin
from .client_files_views import _clean, _stream, _upload, _wants_json
from .management_views import staff_required

logger = logging.getLogger('jamiitek.client_files')

SESSION_KEY = 'fv_open'
OPEN_SECONDS = 10 * 60
LINK_SECONDS = 10 * 60
MAX_FAILS = 5
LOCK_BASE = timedelta(minutes=15)
LOCK_MAX = timedelta(hours=24)
PIN_RE = re.compile(r'^\d{6,12}$')
SET_FAILS = 5
# Hash ya kulinganishia wakati superuser hana namba bado, ili muda wa jibu ufanane
_DUMMY = make_password('jamiitek-vault-dummy')


# ── Msaada ─────────────────────────────────────────────────────────

def is_open(request):
    data = request.session.get(SESSION_KEY) or {}
    return (request.user.is_authenticated and request.user.is_superuser
            and data.get('uid') == request.user.pk and data.get('until', 0) > time.time())


def _open(request):
    request.session[SESSION_KEY] = {'uid': request.user.pk, 'until': time.time() + OPEN_SECONDS}


def _vault_only(view):
    """Superuser aliyefungua tu. Wengine wote wanaona 404 (kama ukurasa haupo)."""
    def wrapper(request, *args, **kwargs):
        if not is_open(request):
            raise Http404()
        _open(request)                 # muda unaanza upya kila unapogusa
        return view(request, *args, **kwargs)
    wrapper.__name__ = view.__name__
    return wrapper


def _mine(request):
    return ClientFile.vault.filter(uploaded_by=request.user)


def try_pin(user, code):
    """True kama namba ni sahihi na haijafungiwa. Inahesabu makosa."""
    rec = FileVaultPin.objects.filter(user=user).first()
    if rec is None:
        check_password(code, _DUMMY)
        return False
    now = timezone.now()
    if rec.locked_until and rec.locked_until > now:
        check_password(code, _DUMMY)
        return False
    if check_password(code, rec.pin_hash):
        if rec.failed or rec.lockouts or rec.locked_until:
            rec.failed, rec.lockouts, rec.locked_until = 0, 0, None
            rec.save(update_fields=['failed', 'lockouts', 'locked_until', 'updated_at'])
        return True
    rec.failed += 1
    if rec.failed >= MAX_FAILS:
        rec.locked_until = now + min(LOCK_MAX, LOCK_BASE * (2 ** min(rec.lockouts, 10)))
        rec.lockouts += 1
        rec.failed = 0
    rec.save(update_fields=['failed', 'lockouts', 'locked_until', 'updated_at'])
    return False


# ── Nakala zinazojirudia (Des 28 2026) ─────────────────────────────
# Mmiliki: "Pale kwenye Siri weka mfumo wa kufuta duplicate file au image automatic".
# Nakala ni file lenye bytes zilezile kabisa (SHA-256 moja). Inayobaki ni ya zamani
# zaidi (jina na maelezo yake hayaguswi); mpya zinafutwa. Picha ileile iliyopunguzwa
# tofauti (mf. mara moja "Hifadhi kama ilivyo") si nakala kwa kipimo hiki.

_dedupe_lock = threading.Lock()


def _hash_stored(obj):
    """SHA-256 ya file lililo kwenye hifadhi (kipande kwa kipande, bila kujaza RAM)."""
    body, _size = storage.open_private(obj.path)
    if body is None:
        return ''
    h = hashlib.sha256()
    for chunk in _stream(body):
        h.update(chunk)
    return h.hexdigest()


def _fill_hashes(qs):
    for obj in qs.filter(sha256=''):
        digest = _hash_stored(obj)
        if digest:
            ClientFile.vault.filter(pk=obj.pk).update(sha256=digest)


def _delete(obj):
    storage.delete_private(obj.path)
    if obj.thumb_path:
        storage.delete_private(obj.thumb_path)
    obj.delete()
    storage_usage.add(-obj.size)


def remove_duplicates(user):
    """Futa nakala za ziada za faili za siri za `user`. Inarudisha idadi iliyofutwa."""
    mine = ClientFile.vault.filter(uploaded_by=user).exclude(sha256='')
    removed = 0
    dup_hashes = (mine.values('sha256').annotate(n=Count('id')).filter(n__gt=1)
                  .values_list('sha256', flat=True))
    for digest in list(dup_hashes):
        copies = list(mine.filter(sha256=digest).order_by('created_at', 'id'))
        for extra in copies[1:]:
            _delete(extra)
            removed += 1
    if removed:
        logger.info('sehemu ya siri: nakala %s zimefutwa', removed)
    return removed


def find_duplicate(user, digest, size):
    """File la siri la `user` lenye bytes hizi tayari, au None. Faili za zamani
    zisizo na hash bado na ukubwa uleule zinapimwa sasa hivi."""
    mine = ClientFile.vault.filter(uploaded_by=user)
    _fill_hashes(mine.filter(size=size))
    return mine.filter(sha256=digest).order_by('created_at', 'id').first()


def _backfill_and_dedupe(user_id):
    if not _dedupe_lock.acquire(blocking=False):
        return
    try:
        from django.contrib.auth import get_user_model
        user = get_user_model().objects.filter(pk=user_id).first()
        if user:
            mine = ClientFile.vault.filter(uploaded_by=user)
            # Nakala lazima ziwe na ukubwa sawa: pima tu zenye ukubwa unaojirudia
            sizes = (mine.values('size').annotate(n=Count('id')).filter(n__gt=1)
                     .values_list('size', flat=True))
            _fill_hashes(mine.filter(size__in=list(sizes)))
            remove_duplicates(user)
    except Exception:
        logger.exception('kuondoa nakala za sehemu ya siri kumeshindwa')
    finally:
        _dedupe_lock.release()
        from django.db import connections
        connections.close_all()


def _dedupe_soon(user):
    mine = ClientFile.vault.filter(uploaded_by=user)
    if mine.exclude(sha256='').values('sha256').annotate(n=Count('id')).filter(n__gt=1).exists():
        remove_duplicates(user)              # zenye hash tayari: haraka, hapa hapa
    # Ni zile tu zisizo na hash bado na zenye ukubwa sawa na file jingine zinazoweza kuwa nakala
    sizes = mine.values('size').annotate(n=Count('id')).filter(n__gt=1).values_list('size', flat=True)
    if not mine.filter(sha256='', size__in=sizes).exists():
        return
    if cache.get(f'jamiitek:fv-dedupe:{user.pk}'):
        return
    cache.set(f'jamiitek:fv-dedupe:{user.pk}', 1, 120)
    threading.Thread(target=_backfill_and_dedupe, args=(user.pk,), name='vault-dedupe', daemon=True).start()


# ── Mlango wa kimya (kisanduku cha Tafuta) ─────────────────────────

@staff_required
@require_POST
def client_files_find(request):
    """Jibu ni lile lile ({"go": ""}) kwa kila mtu na kila kosa; namba sahihi tu ndiyo inapata njia."""
    q = (request.POST.get('q') or '').strip()
    go = ''
    if request.user.is_superuser and PIN_RE.match(q) and try_pin(request.user, q):
        _open(request)
        go = reverse('client_vault')
    return JsonResponse({'go': go})


# ── Sehemu ya siri ────────────────────────────────────────────────

@staff_required
@_vault_only
def client_vault(request):
    if request.method == 'POST':
        return _upload(request, hidden=True)
    _dedupe_soon(request.user)
    files = list(_mine(request).order_by('-created_at', '-id')[:300])
    for f in files:
        f.src = storage.signed_private_url(f.path, seconds=LINK_SECONDS)
        f.thumb_src = storage.signed_private_url(f.thumb_path, seconds=LINK_SECONDS) if f.thumb_path else ''
    from .client_files_views import IMAGE_EXTS, MAX_BYTES, VAULT_VIDEO_BYTES, VIDEO_TYPES
    return render(request, 'management/client_vault.html', {
        'nav': 'client_files', 'title': 'Picha na faili za wateja',
        'files': files, 'open_minutes': OPEN_SECONDS // 60,
        'max_bytes': MAX_BYTES, 'video_bytes': VAULT_VIDEO_BYTES,
        'accept': ','.join(f'.{e}' for e in sorted(IMAGE_EXTS | set(VIDEO_TYPES))),
        'configured': storage.is_configured(),
    })


@staff_required
@_vault_only
def client_vault_raw(request, pk):
    obj = get_object_or_404(_mine(request), pk=pk)
    body, size = storage.open_private(obj.path)
    if body is None:
        raise Http404()
    resp = StreamingHttpResponse(_stream(body), content_type='application/octet-stream')
    if size:
        resp['Content-Length'] = str(size)
    resp['Content-Disposition'] = content_disposition_header(True, obj.download_name)
    resp['X-Content-Type-Options'] = 'nosniff'
    resp['Cache-Control'] = 'private, no-store'
    resp['Referrer-Policy'] = 'no-referrer'
    return resp


@staff_required
@_vault_only
@require_POST
def client_vault_edit(request, pk):
    obj = get_object_or_404(_mine(request), pk=pk)
    obj.title = _clean(request.POST.get('title'), 160) or obj.title
    obj.notes = (request.POST.get('notes') or '').strip()[:2000]
    obj.save(update_fields=['title', 'notes'])
    messages.success(request, f'"{obj.title}" imesasishwa.')
    return redirect('client_vault')


@staff_required
@_vault_only
@require_POST
def client_vault_delete(request, pk):
    obj = get_object_or_404(_mine(request), pk=pk)
    storage.delete_private(obj.path)
    if obj.thumb_path:
        storage.delete_private(obj.thumb_path)
    title = obj.title
    obj.delete()
    storage_usage.add(-obj.size)
    messages.success(request, f'"{title}" imefutwa.')
    return redirect('client_vault')


@staff_required
@require_POST
def client_vault_lock(request):
    request.session.pop(SESSION_KEY, None)
    return redirect('client_files')


# ── Kuweka / kubadilisha namba ─────────────────────────────────────

def _set_fail_key(user):
    return f'jamiitek:fv-set-fail:{user.pk}'


@staff_required
def client_vault_pin(request):
    if not request.user.is_superuser:
        raise Http404()
    from .vault_views import _check_secret
    rec = FileVaultPin.objects.filter(user=request.user).first()
    error = ''
    if request.method == 'POST':
        fails = cache.get(_set_fail_key(request.user), 0)
        pin = (request.POST.get('pin') or '').strip()
        pin2 = (request.POST.get('pin2') or '').strip()
        if fails >= SET_FAILS:
            error = 'Umekosea password mara nyingi. Subiri dakika 15 ujaribu tena.'
        elif not PIN_RE.match(pin):
            error = 'Namba iwe tarakimu 6 hadi 12 (namba tu, bila herufi wala nafasi).'
        elif pin != pin2:
            error = 'Namba mbili hazifanani. Andika ile ile mara mbili.'
        elif len(set(pin)) == 1 or pin in '01234567890' or pin in '09876543210':
            error = 'Namba hii ni rahisi kubahatisha (kama 111111 au 123456). Chagua nyingine.'
        elif not _check_secret(request, request.POST.get('secret')):
            cache.set(_set_fail_key(request.user), fails + 1, 15 * 60)
            error = 'Password ya Manage (au code ya 2FA) si sahihi.'
        else:
            cache.delete(_set_fail_key(request.user))
            if rec is None:
                rec = FileVaultPin(user=request.user)
            rec.pin_hash = make_password(pin)
            rec.failed, rec.lockouts, rec.locked_until = 0, 0, None
            rec.save()
            request.session.pop(SESSION_KEY, None)
            messages.success(request, 'Namba yako imehifadhiwa. Iandike kwenye Tafuta ya Picha & Faili kisha Enter.')
            return redirect('client_files')
    return render(request, 'management/client_vault_pin.html', {
        'nav': 'client_files', 'title': 'Picha na faili za wateja',
        'has_pin': rec is not None, 'error': error,
    })
