"""
Manage → Picha na faili za wateja (`/manage/files/`).

Mahali pa kutunza picha za utalii, logo, design na kazi nyingine ambazo
wateja wanamtumia mmiliki. File lenyewe linakaa kwenye bucket ya SIRI ya
Supabase (`storage.put_private`), si `media` ya umma, kwa hiyo linafunguliwa
na staff aliyeingia Manage tu, kupitia `client_file_raw`.

Chaguo za msingi:
- Picha za utalii na picha nyingine zinapunguzwa wakati wa kupakia
  (upande mrefu ≤ 2560px, WebP) kwa sababu Supabase ya bure ina 1 GB tu ya
  file kwa project nzima. Kisanduku "Hifadhi asili" kinazima hilo.
- Logo, design, hati na nyingine HAZIGUSWI kamwe (zinabaki kama zilivyotumwa).
- Kila picha inapata kipicha kidogo (480px) cha orodha, ili ukurasa usipakue
  picha kubwa.
- File isiyo picha/PDF inapakuliwa tu (attachment), haifunguliwi ndani ya
  browser, kwa sababu SVG/HTML zinaweza kubeba JavaScript.
"""
import hashlib
import logging
import mimetypes
import re
import tempfile
import threading
import uuid
import zipfile
from datetime import datetime
from io import BytesIO

from django.contrib import messages
from django.db.models import Count, OuterRef, Q, Subquery, Sum
from django.http import FileResponse, Http404, JsonResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import content_disposition_header
from django.views.decorators.http import require_POST

from . import storage, storage_usage
from .client_files_models import ClientAlbum, ClientFile
from .management_views import staff_required
from .speed import bump_panel, panel_cache

logger = logging.getLogger('jamiitek.client_files')

MAX_BYTES = 25 * 1024 * 1024          # kwa file moja (Supabase ya bure: 50MB)
VAULT_VIDEO_BYTES = 50 * 1024 * 1024  # video za sehemu ya siri: kikomo cha Supabase ya bure kwa file
APK_BYTES = 50 * 1024 * 1024          # APK za app anazotengeneza (mmiliki, Des 28 2026); kikomo cha Supabase ya bure
PER_PAGE = 48
ZIP_MAX_FILES = 200
ZIP_MAX_BYTES = 300 * 1024 * 1024
SHRINK_MAX_SIDE = 2560
THUMB_SIDE = 480
SHRINK_KINDS = {'utalii', 'picha'}

IMAGE_EXTS = {'jpg', 'jpeg', 'png', 'webp', 'gif'}
# Zinakubaliwa lakini zinapakuliwa tu (hazifunguliwi ndani ya browser)
OTHER_EXTS = {
    'heic', 'heif', 'tif', 'tiff', 'bmp', 'svg', 'pdf', 'ai', 'eps', 'psd', 'cdr',
    'indd', 'fig', 'xd', 'sketch', 'zip', 'rar', '7z', 'doc', 'docx', 'xls', 'xlsx',
    'ppt', 'pptx', 'txt', 'csv', 'mp4', 'mov', 'webm', 'mp3', 'ttf', 'otf', 'woff', 'woff2',
    'apk',
}
ALLOWED_EXTS = IMAGE_EXTS | OTHER_EXTS
INLINE_TYPES = {'image/jpeg', 'image/png', 'image/webp', 'image/gif', 'application/pdf'}
IMAGE_TYPES = {'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'png': 'image/png',
               'webp': 'image/webp', 'gif': 'image/gif'}
VIDEO_TYPES = {'mp4': 'video/mp4', 'm4v': 'video/mp4', 'mov': 'video/quicktime', 'webm': 'video/webm'}


def _is_real_video(ext, data):
    if ext == 'webm':
        return data[:4] == b'\x1a\x45\xdf\xa3'
    return data[4:8] == b'ftyp'          # mp4 / m4v / mov

SORTS = {
    'mpya': ('-created_at', '-id'),
    'zamani': ('created_at', 'id'),
    'jina': ('title', 'id'),
    'kubwa': ('-size', '-id'),
}


# ── Msaada ─────────────────────────────────────────────────────────

def _ext(name):
    name = (name or '').lower().strip()
    return name.rsplit('.', 1)[-1] if '.' in name else ''


def _is_real_image(ext, data):
    ext = 'jpg' if ext == 'jpeg' else ext
    return storage._content_matches(ext, data)


def _clean(v, n):
    return re.sub(r'\s+', ' ', (v or '')).strip()[:n]


def _tags(v):
    seen, out = set(), []
    for t in re.split(r'[,#\n]', v or ''):
        t = _clean(t, 30).lower()
        if t and t not in seen:
            seen.add(t)
            out.append(t)
    return ', '.join(out)[:200]


def _key(kind, ext, prefix='files'):
    now = datetime.utcnow()
    return f'{prefix}/{kind}/{now:%Y/%m}/{uuid.uuid4().hex[:20]}.{ext}'


# Seva ya bure ina RAM 512MB: picha moja tu inafunguliwa (decode) kwa wakati mmoja.
# Des 28 2026 picha kadhaa za simu zilipakiwa mfululizo, seva ikazidi RAM ikaanza upya.
_HEAVY = threading.BoundedSemaphore(1)


def _thumb(img):
    """Kipicha kidogo cha WebP kutoka Pillow Image iliyokwisha funguliwa."""
    from PIL import Image
    t = img.copy()
    if t.mode not in ('RGB', 'RGBA'):
        t = t.convert('RGBA' if 'A' in t.getbands() or t.mode == 'P' else 'RGB')
    t.thumbnail((THUMB_SIDE, THUMB_SIDE), Image.LANCZOS)
    out = BytesIO()
    t.save(out, format='WEBP', quality=76, method=4)
    return out.getvalue()


def _summary():
    """Hesabu za vichujio. Ziko RAM (panel_cache); kila POST ya staff inazijenga upya."""
    def build():
        rows = list(ClientFile.objects.values('kind', 'client_name')
                    .annotate(n=Count('id'), b=Sum('size')))
        kinds, clients, total, size = {}, {}, 0, 0
        for r in rows:
            kinds[r['kind']] = kinds.get(r['kind'], 0) + r['n']
            if r['client_name']:
                clients[r['client_name']] = clients.get(r['client_name'], 0) + r['n']
            total += r['n']
            size += r['b'] or 0
        from .models import Client
        known = set(clients)
        cover = (ClientFile.objects.filter(album=OuterRef('pk')).exclude(thumb_path='')
                 .order_by('created_at', 'id').values('pk')[:1])
        albums = [
            {'id': a.pk, 'name': a.name, 'client': a.client_name, 'notes': a.notes,
             'n': a.n, 'size': a.b or 0, 'cover': a.cover, 'updated': a.updated_at}
            for a in ClientAlbum.objects.annotate(n=Count('files'), b=Sum('files__size'),
                                                  cover=Subquery(cover))
        ]
        suggest_albums = known | {a['client'] for a in albums if a['client']}
        return {
            'albums': albums,
            'kinds': kinds,
            'clients': sorted(clients.items(), key=lambda kv: (-kv[1], kv[0].lower())),
            'suggest': sorted(suggest_albums | set(
                n for n in Client.objects.values_list('name', flat=True) if n), key=str.lower)[:400],
            'total': total,
            'size': size,
        }
    return panel_cache('client_files', build)


# ── Orodha + kupakia ───────────────────────────────────────────────

@staff_required
def client_files(request):
    if request.method == 'POST':
        return _upload(request)

    q = _clean(request.GET.get('q'), 80)
    kind = request.GET.get('aina') or ''
    client = _clean(request.GET.get('mteja'), 120)
    sort = request.GET.get('panga') or 'mpya'
    if sort not in SORTS:
        sort = 'mpya'
    try:
        page = max(1, int(request.GET.get('ukurasa') or 1))
    except ValueError:
        page = 1

    summary = _summary()
    by_id = {a['id']: a for a in summary['albums']}
    view = 'albamu' if request.GET.get('ona') == 'albamu' else ''
    album = None
    raw_album = request.GET.get('albamu') or ''
    if raw_album.isdigit():
        album = by_id.get(int(raw_album))
        if album is None:
            raise Http404('Albamu haipo')

    # select_related: kila kadi inaonyesha aliyepakia (f.uploaded_by.username). Bila
    # hii kila faili lilikuwa swali lake: maswali 49, ~8s (Oregon -> Stockholm).
    qs = ClientFile.objects.select_related('uploaded_by')
    if album:
        qs = qs.filter(album_id=album['id'])
    if kind in dict(ClientFile.KINDS):
        qs = qs.filter(kind=kind)
    else:
        kind = ''
    if client:
        qs = qs.filter(client_name__iexact=client)
    if q:
        for word in q.split()[:5]:
            qs = qs.filter(Q(title__icontains=word) | Q(client_name__icontains=word)
                           | Q(tags__icontains=word) | Q(notes__icontains=word)
                           | Q(original_name__icontains=word))
    start = (page - 1) * PER_PAGE
    if view:
        items, has_next = [], False          # ukurasa wa albamu hauhitaji faili
    else:
        # Hakuna COUNT: tunaleta moja zaidi ili kujua kama kuna ukurasa unaofuata
        items = list(qs.order_by(*SORTS[sort])[start:start + PER_PAGE + 1])
        has_next = len(items) > PER_PAGE
        items = items[:PER_PAGE]
        # Vipicha vinatoka Supabase moja kwa moja kwa link ya muda (bucket bado ni
        # ya siri); bila thumb au link ikishindwa, vinapita Django kama awali.
        for f in items:
            f.thumb_src = storage.signed_private_url(f.thumb_path) if f.thumb_path else ''
    albums = summary['albums']
    if view and (q or client):
        low = q.lower()
        albums = [a for a in albums
                  if (not client or a['client'].lower() == client.lower())
                  and (not low or low in a['name'].lower() or low in a['client'].lower())]

    project = storage_usage.usage() if storage.is_configured() else None
    if storage.is_configured() and not project:
        storage_usage.measure_soon()
    params = {k: v for k, v in (('q', q), ('aina', kind), ('mteja', client), ('panga', sort),
                                ('albamu', str(album['id']) if album else '')) if v}
    return render(request, 'management/client_files.html', {
        'nav': 'client_files', 'title': 'Picha na faili za wateja',
        'files': items, 'summary': summary,
        'kinds': [(k, v, summary['kinds'].get(k, 0)) for k, v in ClientFile.KINDS],
        'kind_choices': ClientFile.KINDS,
        'q': q, 'kind': kind, 'client': client, 'sort': sort, 'sorts': list(SORTS),
        'page': page, 'has_next': has_next, 'params': params,
        'filtered': bool(q or kind or client),
        'view': view, 'album': album, 'albums': albums, 'album_count': len(summary['albums']),
        'project': project,
        'used_pct': min(100, storage_usage.percent(project) if project
                        else round(summary['size'] * 100 / storage_usage.limit_bytes(), 1)),
        'storage_limit': storage_usage.limit_bytes(), 'alert_pct': storage_usage.alert_percent(),
        'max_bytes': MAX_BYTES, 'apk_bytes': APK_BYTES,
        'accept': ','.join(f'.{e}' for e in sorted(ALLOWED_EXTS)),
        'configured': storage.is_configured(),
    })


def _album_from(data, user):
    """Albamu kutoka fomu: `album` = id iliyopo, au `album_name` = jipya (au lililopo lenye jina hilo)."""
    raw = data.get('album') or ''
    if raw.isdigit():
        return ClientAlbum.objects.filter(pk=int(raw)).first()
    name = _clean(data.get('album_name'), 120)
    if raw != 'new' or not name:
        return None
    client = _clean(data.get('client_name'), 120)
    found = ClientAlbum.objects.filter(name__iexact=name, client_name__iexact=client).first()
    return found or ClientAlbum.objects.create(name=name, client_name=client, created_by=user)


def _wants_json(request):
    return request.headers.get('x-requested-with') == 'XMLHttpRequest'


def _fail(request, msg, status=400, back='client_files'):
    if _wants_json(request):
        return JsonResponse({'ok': False, 'error': msg}, status=status)
    messages.error(request, msg)
    return redirect(back)


def _upload(request, hidden=False):
    """Kupakia file moja. `hidden=True` = sehemu ya siri (client_vault_views):
    haiingii albamu, na video inaweza kufika 50MB ili ichezwe ndani ya ukurasa."""
    back = 'client_vault' if hidden else 'client_files'
    f = request.FILES.get('file')
    if not f:
        return _fail(request, 'Chagua file la kupakia.', back=back)
    if not storage.is_configured():
        return _fail(request, 'Hifadhi ya Supabase haijawekwa kwenye seva (SUPABASE_URL na funguo za S3).', 503, back)
    original = _clean(f.name, 200) or 'file'
    ext = _ext(original)
    big_video = hidden and ext in VIDEO_TYPES
    if big_video:
        limit, label = VAULT_VIDEO_BYTES, '50MB'
    elif ext == 'apk' and not hidden:
        limit, label = APK_BYTES, '50MB'
    else:
        limit, label = MAX_BYTES, '25MB'
    if f.size > limit:
        return _fail(request, f'"{f.name}" ni {f.size // (1024 * 1024)}MB. Kikomo ni {label} kwa file moja.', back=back)
    allowed = (IMAGE_EXTS | set(VIDEO_TYPES)) if hidden else ALLOWED_EXTS
    if ext not in allowed:
        if hidden:
            return _fail(request, f'Aina ya "{original}" hairuhusiwi hapa. Tumia picha (JPG, PNG, WebP, GIF) au video (MP4, MOV, WebM).', back=back)
        return _fail(request, f'Aina ya "{original}" hairuhusiwi. Tumia picha, PDF, logo (AI, EPS, PSD, SVG, CDR), Office, ZIP, APK au video fupi.')
    kind = request.POST.get('kind') or 'picha'
    if kind not in dict(ClientFile.KINDS):
        kind = 'picha'
    if hidden:
        kind = 'nyingine' if ext in VIDEO_TYPES else 'picha'

    width = height = None
    thumb = b''
    content_type = mimetypes.guess_type(original)[0] or 'application/octet-stream'

    if ext in IMAGE_EXTS:
        data = f.read()
        original_size = len(data)
        if not _is_real_image(ext, data):
            return _fail(request, f'"{original}" si picha halisi (jina linasema {ext.upper()}, ndani si hivyo).', back=back)
        content_type = IMAGE_TYPES[ext]
        keep = request.POST.get('keep_original') in ('1', 'on', 'true')
        with _HEAVY:
            if kind in SHRINK_KINDS and not keep:
                data, new_ext = storage.optimize_image(data, 'jpg' if ext == 'jpeg' else ext,
                                                       max_side=SHRINK_MAX_SIDE)
                if new_ext == 'webp' and ext != 'webp':
                    ext, content_type = 'webp', 'image/webp'
            try:
                from PIL import Image, ImageOps
                img = Image.open(BytesIO(data))
                width, height = img.size
                if img.format == 'JPEG':
                    img.draft('RGB', (THUMB_SIDE * 2, THUMB_SIDE * 2))   # kipicha hakihitaji picha nzima kwenye RAM
                img = ImageOps.exif_transpose(img)
                if (img.size[0] > img.size[1]) != (width > height):
                    width, height = height, width             # EXIF imegeuza picha
                thumb = _thumb(img)
                del img
            except Exception:
                logger.warning('kipicha cha %s kimeshindwa', original, exc_info=True)
        body, size = data, len(data)
        digest = hashlib.sha256(data).hexdigest()
    else:
        # Video, APK, ZIP...: hazijazwi RAM. Django imeshazihifadhi kwenye disk
        # (zaidi ya 2.5MB); tunasoma vichwa vichache, hash kipande kwa kipande,
        # na boto3 inazituma Supabase kutoka kwenye file lenyewe.
        f.seek(0)
        head = f.read(16)
        f.seek(0)
        h = hashlib.sha256()
        for chunk in f.chunks(1024 * 1024):
            h.update(chunk)
        f.seek(0)
        digest = h.hexdigest()
        size = original_size = f.size
        body = f
        if hidden and ext in VIDEO_TYPES:
            if not _is_real_video(ext, head):
                return _fail(request, f'"{original}" si video halisi.', back=back)
            content_type = VIDEO_TYPES[ext]
        elif ext == 'pdf':
            if not head.startswith(b'%PDF-'):
                return _fail(request, f'"{original}" si PDF halisi.')
            content_type = 'application/pdf'
        elif ext == 'svg':
            content_type = 'image/svg+xml'     # inapakuliwa tu, haifunguliwi
        elif ext == 'apk':
            if not head.startswith(b'PK\x03\x04'):
                return _fail(request, f'"{original}" si APK halisi.')
            content_type = 'application/vnd.android.package-archive'   # inapakuliwa tu

    if hidden:
        from .client_vault_views import find_duplicate
        dup = find_duplicate(request.user, digest, size)
        if dup is not None:
            # Mmiliki, Des 28 2026: "weka mfumo wa kufuta duplicate file au image automatic"
            msg = f'"{original}" tayari ipo kama "{dup.title}". Haikuhifadhiwa tena.'
            if _wants_json(request):
                return JsonResponse({'ok': True, 'duplicate': True, 'id': dup.pk, 'message': msg})
            messages.info(request, msg)
            return redirect(back)

    path = _key(kind, ext)
    res = storage.put_private(path, body, content_type)
    if not res.get('success'):
        return _fail(request, f'Kupakia "{original}" kumeshindwa: {res.get("error")}', 502, back)
    thumb_path = ''
    if thumb:
        tk = path.replace('files/', 'thumbs/', 1).rsplit('.', 1)[0] + '.webp'
        if storage.put_private(tk, thumb, 'image/webp').get('success'):
            thumb_path = tk

    album = None if hidden else _album_from(request.POST, request.user)
    title = _clean(request.POST.get('title'), 160)
    if not title or request.POST.get('title_from_name') == '1':
        stem = original.rsplit('.', 1)[0] if '.' in original else original
        title = _clean(re.sub(r'[_]+', ' ', stem), 160) or 'File'
    obj = ClientFile.objects.create(
        title=title, kind=kind,
        client_name=_clean(request.POST.get('client_name'), 120),
        tags=_tags(request.POST.get('tags')),
        notes=(request.POST.get('notes') or '').strip()[:2000],
        path=path, thumb_path=thumb_path, original_name=original,
        content_type=content_type, size=size, original_size=original_size,
        width=width, height=height, uploaded_by=request.user, album=album, hidden=hidden,
        sha256=digest,
    )
    if album:
        album.save(update_fields=['updated_at'])
    if not hidden:
        bump_panel()
    storage_usage.add(size + len(thumb if thumb_path else b''))
    if _wants_json(request):
        return JsonResponse({'ok': True, 'id': obj.pk, 'size': obj.size,
                             'original_size': original_size, 'album': album.pk if album else None})
    messages.success(request, f'"{obj.title}" imehifadhiwa.')
    return redirect(back)


# ── Kufungua / kupakua ─────────────────────────────────────────────

def _stream(body):
    try:
        for chunk in body.iter_chunks(64 * 1024):
            yield chunk
    finally:
        try:
            body.close()
        except Exception:
            pass


@staff_required
def client_file_raw(request, pk):
    obj = get_object_or_404(ClientFile, pk=pk)
    want_thumb = request.GET.get('thumb') == '1' and obj.thumb_path
    path = obj.thumb_path if want_thumb else obj.path
    # Kuangalia picha/PDF: browser inaipata Supabase moja kwa moja kwa link ya
    # muda (kama vipicha vya orodha) — haipiti Render, hivyo haili bandwidth ya
    # Render. Kupakua (download=1) na aina nyingine bado vinapita hapa ili
    # vipate jina sahihi na Content-Disposition: attachment.
    if want_thumb or (request.GET.get('download') != '1' and obj.content_type in INLINE_TYPES):
        signed = storage.signed_private_url(path)
        if signed:
            resp = redirect(signed)
            resp['Cache-Control'] = 'private, max-age=3600'
            resp['Referrer-Policy'] = 'no-referrer'
            return resp
    body, size = storage.open_private(path)
    if body is None:
        raise Http404('File halipatikani kwenye hifadhi')
    if want_thumb:
        ctype, name, attach = 'image/webp', 'thumb.webp', False
    else:
        ctype, name = obj.content_type, obj.download_name
        attach = request.GET.get('download') == '1' or ctype not in INLINE_TYPES
        if ctype not in INLINE_TYPES:
            ctype = 'application/octet-stream'
    resp = StreamingHttpResponse(_stream(body), content_type=ctype)
    if size:
        resp['Content-Length'] = str(size)
    resp['Content-Disposition'] = content_disposition_header(attach, name)
    resp['X-Content-Type-Options'] = 'nosniff'
    resp['Content-Security-Policy'] = "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; sandbox"
    resp['Referrer-Policy'] = 'no-referrer'
    # Njia (path) ina UUID na haibadiliki: browser ya staff inaweza kuweka nakala
    resp['Cache-Control'] = 'private, max-age=2592000, immutable' if want_thumb else 'private, max-age=86400'
    return resp


# ── Kuhariri / kufuta ──────────────────────────────────────────────

@staff_required
@require_POST
def client_file_edit(request, pk):
    obj = get_object_or_404(ClientFile, pk=pk)
    obj.title = _clean(request.POST.get('title'), 160) or obj.title
    kind = request.POST.get('kind')
    if kind in dict(ClientFile.KINDS):
        obj.kind = kind
    obj.client_name = _clean(request.POST.get('client_name'), 120)
    obj.tags = _tags(request.POST.get('tags'))
    obj.notes = (request.POST.get('notes') or '').strip()[:2000]
    if 'album' in request.POST:
        obj.album = _album_from(request.POST, request.user)
    obj.save(update_fields=['title', 'kind', 'client_name', 'tags', 'notes', 'album'])
    bump_panel()
    messages.success(request, f'"{obj.title}" imesasishwa.')
    return redirect(request.POST.get('next') if _safe_next(request.POST.get('next')) else 'client_files')


def _safe_next(url):
    return bool(url) and url.startswith('/manage/files/') and '//' not in url


@staff_required
@require_POST
def client_file_delete(request, pk):
    obj = get_object_or_404(ClientFile, pk=pk)
    storage.delete_private(obj.path)
    if obj.thumb_path:
        storage.delete_private(obj.thumb_path)
    title = obj.title
    obj.delete()
    storage_usage.add(-obj.size)
    bump_panel()
    messages.success(request, f'"{title}" imefutwa.')
    nxt = request.POST.get('next')
    return redirect(nxt if _safe_next(nxt) else 'client_files')


@staff_required
@require_POST
def client_files_bulk(request):
    """Vilivyochaguliwa: pakua kama ZIP, au futa."""
    ids = [int(i) for i in request.POST.getlist('ids') if str(i).isdigit()][:ZIP_MAX_FILES + 1]
    action = request.POST.get('action')
    nxt = request.POST.get('next')
    back = nxt if _safe_next(nxt) else 'client_files'
    if not ids:
        messages.error(request, 'Chagua angalau file moja.')
        return redirect(back)
    files = list(ClientFile.objects.filter(pk__in=ids))

    if action == 'delete':
        for obj in files:
            storage.delete_private(obj.path)
            if obj.thumb_path:
                storage.delete_private(obj.thumb_path)
        ClientFile.objects.filter(pk__in=[o.pk for o in files]).delete()
        storage_usage.add(-sum(o.size for o in files))
        bump_panel()
        messages.success(request, f'Faili {len(files)} zimefutwa.')
        return redirect(back)

    if action == 'album':
        target = _album_from(request.POST, request.user)
        ClientFile.objects.filter(pk__in=[o.pk for o in files]).update(album=target)
        if target:
            target.save(update_fields=['updated_at'])
        bump_panel()
        messages.success(request, f'Faili {len(files)} zimewekwa kwenye albamu "{target.name}".' if target
                         else f'Faili {len(files)} zimetolewa kwenye albamu.')
        return redirect(back)

    if len(ids) > ZIP_MAX_FILES:
        messages.error(request, f'Chagua faili {ZIP_MAX_FILES} au chache zaidi kwa ZIP moja.')
        return redirect(back)
    return _zip(request, files, back, 'jamiitek-faili')


def _zip(request, files, back, base_name):
    if sum(o.size for o in files) > ZIP_MAX_BYTES:
        messages.error(request, 'Faili hizi ni zaidi ya 300MB. Chagua chache na upakue kwa ZIP mbili.')
        return redirect(back)

    tmp = tempfile.SpooledTemporaryFile(max_size=20 * 1024 * 1024)
    used = set()
    missing = 0
    # Picha tayari zimebanwa: ZIP_STORED ni haraka na haipotezi kitu
    with zipfile.ZipFile(tmp, 'w', compression=zipfile.ZIP_STORED) as zf:
        for obj in files:
            body, _size = storage.open_private(obj.path)
            if body is None:
                missing += 1
                continue
            folder = re.sub(r'[^\w .-]+', '', obj.client_name or obj.get_kind_display()).strip() or 'faili'
            name = f'{folder}/{obj.download_name}'
            n, base = 2, name
            while name.lower() in used:
                stem, dot, ext = base.rpartition('.')
                name = f'{stem} ({n}).{ext}' if dot else f'{base} ({n})'
                n += 1
            used.add(name.lower())
            with zf.open(name, 'w') as out:
                for chunk in _stream(body):
                    out.write(chunk)
    if missing == len(files):
        messages.error(request, 'Faili hazikupatikana kwenye hifadhi.')
        return redirect(back)
    tmp.seek(0)
    resp = FileResponse(tmp, as_attachment=True, content_type='application/zip',
                        filename=f'{base_name}-{datetime.now():%Y%m%d-%H%M}.zip')
    resp['Cache-Control'] = 'private, no-store'
    return resp


# ── Albamu ─────────────────────────────────────────────────────────

@staff_required
@require_POST
def client_album_save(request, pk=None):
    """Unda (pk=None) au hariri albamu."""
    name = _clean(request.POST.get('name'), 120)
    if not name:
        messages.error(request, 'Andika jina la albamu.')
        return redirect(_back(request))
    album = get_object_or_404(ClientAlbum, pk=pk) if pk else ClientAlbum(created_by=request.user)
    album.name = name
    album.client_name = _clean(request.POST.get('client_name'), 120)
    album.notes = (request.POST.get('notes') or '').strip()[:2000]
    album.save()
    bump_panel()
    messages.success(request, f'Albamu "{album.name}" imehifadhiwa.')
    return redirect(f"{reverse('client_files')}?albamu={album.pk}")


@staff_required
@require_POST
def client_album_delete(request, pk):
    """Inafuta albamu tu; faili zake zinabaki (bila albamu)."""
    album = get_object_or_404(ClientAlbum, pk=pk)
    n = album.files.count()
    name = album.name
    album.delete()
    bump_panel()
    messages.success(request, f'Albamu "{name}" imefutwa. Faili zake {n} bado zipo kwenye Faili zote.')
    return redirect(f"{reverse('client_files')}?ona=albamu")


@staff_required
@require_POST
def client_album_zip(request, pk):
    album = get_object_or_404(ClientAlbum, pk=pk)
    files = list(album.files.all()[:ZIP_MAX_FILES + 1])
    back = f"{reverse('client_files')}?albamu={album.pk}"
    if not files:
        messages.error(request, 'Albamu hii haina faili bado.')
        return redirect(back)
    if len(files) > ZIP_MAX_FILES:
        messages.error(request, f'Albamu ina zaidi ya faili {ZIP_MAX_FILES}. Chagua baadhi na upakue kwa ZIP.')
        return redirect(back)
    slug = re.sub(r'[^A-Za-z0-9-]+', '-', album.name).strip('-')[:50] or 'albamu'
    return _zip(request, files, back, slug)


def _back(request):
    nxt = request.POST.get('next')
    return nxt if _safe_next(nxt) else 'client_files'
