"""Fomu ya mteja kuanza kazi ya chatbot ya shule: /fomu/chatbot-shule/.

Mmiliki anatuma link kwa mteja; mteja anajaza na kupakia logo na nyaraka.

Hakuna jedwali jipya la database: kila fomu ni albamu moja ya Manage → Picha &
Faili (majibu kwenye maelezo ya albamu, faili ndani yake), na faili ziko kwenye
bucket ya SIRI kama faili nyingine za wateja.

Majibu yanatumwa kwanza, kisha faili moja moja kwa tiketi iliyosainiwa. Kwa hiyo
mtandao ukikatika wakati wa kupakia, majibu ya mteja hayapotei.
"""
import hashlib
import logging
import mimetypes
from io import BytesIO

from django.core import signing
from django.core.cache import cache
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import alert_email, storage, storage_usage
from .client_files_models import ClientAlbum, ClientFile
from .client_files_views import (_HEAVY, _clean, _ext, _is_real_image, _key, _thumb,
                                 IMAGE_EXTS, IMAGE_TYPES, SHRINK_MAX_SIDE)
from .contact import contact
from .notify import notify
from .speed import bump_panel
from .turnstile import get_client_ip

logger = logging.getLogger(__name__)

PER_IP_HOUR = 10          # mitandao ya simu inawapa watu wengi IP moja
PER_DAY = 60              # fomu zote kwa siku: kinga ya hifadhi ya bure (1 GB)
MIN_FILL_MS = 2500
MAX_FILES = 20
MAX_BYTES = 15 * 1024 * 1024
MAX_TOTAL = 80 * 1024 * 1024
TICKET_SALT = 'jamiitek.brief.files'
TICKET_SECONDS = 3 * 3600

DOC_EXTS = {'pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'txt', 'csv',
            'heic', 'heif', 'svg', 'ai', 'eps', 'psd', 'cdr'}
ALLOWED_EXTS = IMAGE_EXTS | DOC_EXTS

# Sehemu za kupakia: (key, jina, maelezo, aina kwenye Picha & Faili)
SLOTS = [
    ('logo', 'Logo ya shule', 'Picha safi au file la design', 'logo'),
    ('vyeti', 'Vyeti vya shule', 'Usajili, TIN na uthibitisho wa anwani', 'hati'),
    ('nyaraka', 'Nyaraka za wazazi', 'Muundo wa ada, fomu ya kujiunga, kalenda, joining instructions', 'hati'),
    ('nyingine', 'Picha na mengine', 'Picha za shule au chochote cha kusaidia', 'hati'),
]


def _f(name, label, type='text', **kw):
    return {'name': name, 'label': label, 'type': type, **kw}


# Chanzo KIMOJA cha maswali: ukurasa na maelezo ya albamu vyote vinasoma hapa.
SECTIONS = [
    {'id': 'shule', 'title': 'Shule yako', 'lead': 'Tuanze na taarifa za msingi.', 'fields': [
        _f('shule', 'Jina rasmi la shule', ph='Mfano: Tumaini English Medium School', ac='organization'),
        _f('mahali', 'Mkoa na wilaya', half=True, ph='Dar es Salaam, Kinondoni'),
        _f('wanafunzi', 'Idadi ya wanafunzi', half=True, ph='Makadirio yanatosha', mode='numeric'),
        _f('ngazi', 'Ngazi za shule', 'checks', short=True, options=['Awali', 'Msingi', 'Sekondari', 'Chuo']),
        _f('email', 'Email ya shule', half=True, ph='info@shule.ac.tz', mode='email', ac='email'),
        _f('tovuti', 'Website au Facebook', half=True, ph='www.shule.ac.tz', mode='url'),
        _f('msimamizi', 'Msimamizi wa kazi hii', half=True, ph='Jina kamili', ac='name'),
        _f('simu', 'Simu yake ya WhatsApp', half=True, ph='07XX XXX XXX', mode='tel', ac='tel'),
    ]},
    {'id': 'kazi', 'title': 'Chatbot ifanye nini?', 'lead': 'Chagua yote unayoyahitaji.', 'fields': [
        _f('msingi', 'Huduma za msingi', 'checks', options=[
            'Kujibu maswali ya kawaida', 'Ada na jinsi ya kulipa', 'Kujiunga na fomu',
            'Ratiba na kalenda ya muhula', 'Mahali shule ilipo', 'Kumuunganisha mzazi na mhudumu']),
        _f('ziada', 'Huduma za ziada', 'checks', note='Hizi zinaongeza bei na muda wa kazi.', options=[
            'Matokeo ya kila mwanafunzi', 'Salio la ada la mwanafunzi', 'Kulipa ada kupitia WhatsApp',
            'Matangazo kwa wazazi wote', 'Kupokea maombi ya kujiunga', 'Kuunganisha na mfumo wa shule']),
        _f('mfumo', 'Mfumo wa kompyuta mnaotumia shuleni', ph='Jina la mfumo'),
        _f('tatizo', 'Tatizo gani kubwa unataka chatbot itatue?', 'area', rows=4,
           ph='Mfano: Wazazi wanapiga simu nyingi kuuliza ada, na ofisi inashindwa kujibu wote.'),
        _f('lugha', 'Lugha ya chatbot', 'radio', short=True, options=['Kiswahili', 'Kiingereza', 'Zote mbili']),
    ]},
    {'id': 'namba', 'title': 'Namba ya WhatsApp',
     'lead': 'Laini mpya ambayo haijawahi kutumika WhatsApp ndiyo rahisi zaidi.', 'fields': [
        _f('namba_bot', 'Namba itakayotumika', half=True, ph='07XX XXX XXX', mode='tel'),
        _f('mwenye_laini', 'Nani anayo laini hiyo?', half=True, ph='Jina lake'),
        _f('whatsapp_sasa', 'Namba hiyo inatumika WhatsApp sasa?', 'radio',
           options=['Hapana', 'WhatsApp ya kawaida', 'WhatsApp Business']),
        _f('meta', 'Shule ina akaunti ya Meta (Facebook) Business?', 'radio', short=True,
           options=['Ndiyo', 'Hapana', 'Sina uhakika']),
    ], 'after': 'Usiandike password wala code yoyote hapa. Tutakuelekeza jinsi ya kutupa ruhusa kwa usalama.'},
    {'id': 'faili', 'title': 'Logo na nyaraka',
     'lead': 'Picha, PDF, Word au Excel. Unaweza kuweka zaidi ya moja kila sehemu.', 'uploads': True, 'fields': []},
    {'id': 'majibu', 'title': 'Maswali ya wazazi',
     'lead': 'Haya ndiyo majibu ambayo chatbot itawapa wazazi. Kama jibu lipo kwenye nyaraka ulizoweka, andika "lipo kwenye nyaraka".',
     'fields': [
        _f('ada', 'Ada ni kiasi gani, na inalipwa kwa awamu ngapi?', 'area'),
        _f('malipo', 'Ada inalipwa wapi?', 'area', ph='Benki au mobile money, na jina la akaunti'),
        _f('kujiunga', 'Mwanafunzi mpya anajiungaje, na anahitaji nini?', 'area'),
        _f('muhula', 'Shule inafunguliwa na kufungwa lini? Masomo ni saa ngapi?', 'area'),
        _f('usafiri', 'Kuna usafiri au hosteli? Gharama zake?', 'area'),
        _f('sare', 'Sare na mahitaji mengine vinapatikana wapi?', 'area'),
        _f('mengine', 'Maswali mengine ambayo wazazi huuliza, na majibu yake', 'area', rows=5),
    ]},
    {'id': 'muda', 'title': 'Mhudumu na muda',
     'lead': 'Mzazi akihitaji kuongea na mtu, chatbot itamuunganisha na nani?', 'fields': [
        _f('mhudumu', 'Jina la mhudumu', half=True, ph='Jina lake'),
        _f('mhudumu_simu', 'Simu yake', half=True, ph='07XX XXX XXX', mode='tel'),
        _f('saa', 'Siku na saa za kazi', half=True, ph='Jumatatu-Ijumaa, 2:00-10:00'),
        _f('lini', 'Ungependa ianze kutumika lini?', half=True, ph='Tarehe au mwezi'),
    ]},
]


def _answers(post):
    """[(kichwa, [(swali, jibu)])] kwa yaliyojazwa tu."""
    out = []
    for s in SECTIONS:
        rows = []
        for f in s['fields']:
            if f['type'] in ('checks', 'radio'):
                value = ', '.join(o for o in f['options'] if o in post.getlist(f['name']))
            elif f['type'] == 'area':
                value = (post.get(f['name']) or '').replace('\r\n', '\n').strip()[:3000]
            else:
                value = _clean(post.get(f['name']), 200)
            if value:
                rows.append((f['label'], value))
        if rows:
            out.append((s['title'], rows))
    return out


def _as_text(answers):
    return '\n\n'.join(
        f'{title.upper()}\n' + '\n'.join(f'{q}: {a}' if '\n' not in a else f'{q}:\n{a}' for q, a in rows)
        for title, rows in answers)


def _is_bot(post):
    if (post.get('jt_tupu') or '').strip():
        return True
    try:
        return int(post.get('nt') or 0) < MIN_FILL_MS
    except ValueError:
        return True


def _over_limit(request):
    day = f'jamiitek:brief-day:{timezone.localdate():%Y%m%d}'
    ip = f'jamiitek:brief-ip:{get_client_ip(request)}'
    if cache.get(ip, 0) >= PER_IP_HOUR or cache.get(day, 0) >= PER_DAY:
        return True
    cache.set(ip, cache.get(ip, 0) + 1, 3600)
    cache.set(day, cache.get(day, 0) + 1, 86400)
    return False


def _error(msg, status=400):
    return JsonResponse({'ok': False, 'error': msg}, status=status)


def _plain(v):
    """Telegram inasoma ujumbe kama HTML: alama hizi zingezuia taarifa isitumwe."""
    return _clean(v, 160).replace('<', '').replace('>', '').replace('&', 'na')


def _tell_owner(album, answers, post, files):
    """Taarifa fupi kwa Telegram/WhatsApp, na majibu yote kwa email."""
    link = alert_email.admin_url(f'{reverse("client_files")}?albamu={album.pk}')
    title = f'Fomu mpya ya chatbot: {_plain(album.client_name)}'
    text = (f'🟢 {title}\n'
            f'Msimamizi: {_plain(post.get("msimamizi")) or "hajaandika"} · {_plain(post.get("simu")) or "hakuna simu"}\n'
            f'Faili zinazopakiwa: {files}\n{link}')
    cards = [alert_email.card('info', '\n'.join(f'{q}: {a}' for q, a in rows), level_name=head)
             for head, rows in answers]
    if cards:
        cards[0].update(url=link, action='Fungua majibu na faili')
    body, html = alert_email.render(f'[JamiiTek] {title}', cards, heading=title, kicker='Fomu ya mteja',
                                    footer_note='Kutoka jamiitek.com/fomu/chatbot-shule/', label='Fomu ya mteja')
    notify(text, email=(f'[JamiiTek] {title}'[:150], body, html))


def school_bot_brief(request):
    if request.method != 'POST':
        return render(request, 'site/brief_school_bot.html', {
            'sections': SECTIONS, 'slots': SLOTS, 'wa': contact()['wa'],
            'accept': ','.join(f'.{e}' for e in sorted(ALLOWED_EXTS)),
            'max_bytes': MAX_BYTES, 'max_files': MAX_FILES, 'max_total': MAX_TOTAL,
        })

    if _is_bot(request.POST):
        return JsonResponse({'ok': True, 'ticket': ''})     # bot inaona "mafanikio"
    answers = _answers(request.POST)
    try:
        files = max(0, min(MAX_FILES, int(request.POST.get('files') or 0)))
    except ValueError:
        files = 0
    if not answers and not files:
        return _error('Fomu bado haina kitu. Jaza unachojua, kisha ubonyeze Tuma.')
    if _over_limit(request):
        return _error('Fomu nyingi zimetumwa kwa sasa. Subiri kidogo ujaribu tena, au tuandikie WhatsApp.', 429)

    school = _clean(request.POST.get('shule'), 120) or 'Shule (jina halijaandikwa)'
    album = ClientAlbum.objects.create(
        name=f'Fomu ya chatbot {timezone.localtime():%d/%m/%Y %H:%M}: {school}'[:120],
        client_name=school, notes=_as_text(answers))
    bump_panel()
    try:
        _tell_owner(album, answers, request.POST, files)
    except Exception:
        logger.exception('Fomu ya chatbot: taarifa kwa mmiliki imeshindwa (albamu %s)', album.pk)
    return JsonResponse({'ok': True, 'ticket': signing.dumps(album.pk, salt=TICKET_SALT)})


@require_POST
def school_bot_brief_file(request):
    """File moja la fomu iliyokwisha kutumwa (`ticket` inaonyesha ni ipi)."""
    try:
        album_id = signing.loads(request.POST.get('ticket') or '', salt=TICKET_SALT, max_age=TICKET_SECONDS)
    except signing.BadSignature:
        return _error('Muda wa kupakia umeisha. Tutumie file hili WhatsApp.', 403)
    album = ClientAlbum.objects.filter(pk=album_id).first()
    f = request.FILES.get('file')
    if album is None or not f:
        return _error('File halikufika. Jaribu tena.')

    name = _clean(f.name, 200) or 'file'
    ext = _ext(name)
    if ext not in ALLOWED_EXTS:
        return _error('Aina hii ya file haikubaliki. Tumia picha, PDF, Word au Excel.')
    if f.size > MAX_BYTES:
        return _error('File ni kubwa mno. Kikomo ni 15MB.')
    sizes = list(album.files.values_list('original_size', flat=True))
    if len(sizes) >= MAX_FILES or sum(sizes) + f.size > MAX_TOTAL:
        return _error('Faili zimefika kikomo. Zilizobaki tutumie WhatsApp.')

    if album.files.filter(original_name=name, original_size=f.size).exists():
        return JsonResponse({'ok': True})        # jaribio la pili la file lililokwisha kufika
    data = f.read()

    slot, label, _hint, kind = next((s for s in SLOTS if s[0] == request.POST.get('slot')), SLOTS[-1])
    original_size, thumb, width, height = len(data), b'', None, None
    content_type = mimetypes.guess_type(name)[0] or 'application/octet-stream'
    if ext in IMAGE_EXTS:
        if not _is_real_image(ext, data):
            return _error('File hili si picha halisi. Jaribu picha nyingine.')
        content_type = IMAGE_TYPES[ext]
        with _HEAVY:
            if slot != 'logo':                   # logo inabaki kama ilivyotumwa
                data, new_ext = storage.optimize_image(data, 'jpg' if ext == 'jpeg' else ext,
                                                       max_side=SHRINK_MAX_SIDE)
                if new_ext == 'webp':
                    ext, content_type = 'webp', 'image/webp'
            try:
                from PIL import Image, ImageOps
                img = Image.open(BytesIO(data))
                if img.format == 'JPEG':
                    img.draft('RGB', (960, 960))
                img = ImageOps.exif_transpose(img)
                width, height = img.size
                thumb = _thumb(img)
            except Exception:
                logger.warning('kipicha cha %s kimeshindwa', name, exc_info=True)
    elif ext == 'pdf':
        if not data.startswith(b'%PDF-'):
            return _error('File hili si PDF halisi.')
        content_type = 'application/pdf'

    path = _key(kind, ext)
    res = storage.put_private(path, data, content_type)
    if not res.get('success'):
        logger.error('Fomu ya chatbot: file halikuhifadhiwa: %s', res.get('error'))
        return _error('File halikuhifadhiwa. Jaribu tena.', 502)
    thumb_path = ''
    if thumb:
        tk = path.replace('files/', 'thumbs/', 1).rsplit('.', 1)[0] + '.webp'
        if storage.put_private(tk, thumb, 'image/webp').get('success'):
            thumb_path = tk
    ClientFile.objects.create(
        title=_clean(f'{label}: {name.rsplit(".", 1)[0]}', 160), kind=kind, client_name=album.client_name,
        tags=f'fomu, {slot}', path=path, thumb_path=thumb_path, original_name=name,
        content_type=content_type, size=len(data), original_size=original_size,
        width=width, height=height, album=album, sha256=hashlib.sha256(data).hexdigest())
    album.save(update_fields=['updated_at'])
    bump_panel()
    storage_usage.add(len(data) + len(thumb if thumb_path else b''))
    return JsonResponse({'ok': True})


def school_bot_brief_thanks(request):
    return render(request, 'site/brief_thanks.html', {'wa': contact()['wa'], 'phone': contact()['phone_display']})
