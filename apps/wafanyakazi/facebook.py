"""
Ukurasa wa Facebook wa JamiiTek — moja kwa moja kutoka jamiitek.com (Graph API, bure).

Ili timu iendelee kufanya kazi hata Claude asipokuwepo, kazi za Facebook
zinafanywa na jamiitek.com yenyewe:

    publish(text, link)    post ya Grace uliyoikubali inachapishwa kwenye ukurasa,
                           pamoja na picha ukiiweka wakati wa kukubali (si lazima)
    new_comments(since)    comments mpya za watu kwenye post za ukurasa
    reply(comment_id, ..)  jibu ulilolikubali linawekwa chini ya comment
    instagram_publish(..)  post yenye picha inawekwa pia Instagram ya JamiiTek
                           (Instagram haikubali post isiyo na picha)

Mipangilio (Render > Environment):
    FACEBOOK_PAGE_ID      mfano 503414790040106
    FACEBOOK_PAGE_TOKEN   Page access token yenye pages_manage_posts,
                          pages_read_engagement na pages_manage_engagement

Kwa Instagram, ufunguo huo huo unahitaji pia instagram_basic na
instagram_content_publish, na Instagram iwe ya Business iliyounganishwa na ukurasa.
INSTAGRAM_ACCOUNT_ID si lazima — bila hiyo inatafutwa kutoka kwenye ukurasa.

Bila mipangilio hii hakuna kinachobadilika: Grace anaandaa post, wewe unaichapisha
mwenyewe na kubonyeza "Nimeifanya", kama ilivyo leo.
"""
import logging
import os
import time

import requests

logger = logging.getLogger(__name__)

TIMEOUT = 20
PHOTO_TIMEOUT = 60
MAX_PHOTO_BYTES = 10 * 1024 * 1024   # kikomo cha Facebook kwa picha ni MB 10


# Mstari wa mwisho wa post unaoanza hivi unaelekeza kwenye link iliyo chini ya post
# (kadi ya link ya Facebook). Instagram haifungui link, kwa hiyo huko unabadilishwa.
CTA_LINK_MARK = '👇'
WHATSAPP_URL = 'https://wa.me/255750910158'
WHATSAPP_NUMBER = '0750 910 158'


class FacebookError(Exception):
    pass


def _page():
    return os.getenv('FACEBOOK_PAGE_ID', '').strip()


def _token():
    return os.getenv('FACEBOOK_PAGE_TOKEN', '').strip()


def _base():
    # Bila namba ya toleo, Graph API inatumia toleo la app yako — haliishi muda wake bila kujua.
    version = os.getenv('FACEBOOK_GRAPH_VERSION', '').strip().strip('/')
    return 'https://graph.facebook.com' + (f'/{version}' if version else '')


def is_configured():
    return bool(_page() and _token())


def _call(method, path, files=None, **params):
    params['access_token'] = _token()
    url = f'{_base()}/{path}'
    try:
        if method == 'GET':
            r = requests.get(url, params=params, timeout=TIMEOUT)
        else:
            r = requests.post(url, data=params, files=files,
                              timeout=PHOTO_TIMEOUT if files else TIMEOUT)
        data = r.json()
    except (requests.RequestException, ValueError) as exc:
        raise FacebookError(f'Facebook haipatikani: {type(exc).__name__}') from exc
    if r.status_code >= 400 or 'error' in data:
        err = data.get('error') or {}
        raise FacebookError(f"Facebook imekataa: {err.get('message') or r.status_code}"[:300])
    return data


def post_text(draft, link=''):
    """
    Maandishi ya Facebook kutoka kwenye rasimu ya Grace: sehemu ya juu tu
    (toleo la LinkedIn baada ya '———' halichapishwi Facebook).
    """
    text = (draft or '').strip()
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.strip().startswith('———'):
            tail = '\n'.join(lines[i + 1:])
            text = '\n'.join(lines[:i]).strip()
            # Link ya ukurasa iko mwisho wa rasimu nzima — irudishe
            if link and link in tail and link not in text:
                text = f'{text}\n\n🔗 {link}'
            break
    # Rasimu za zamani zilikuwa na link ndefu ya WhatsApp — namba inasomeka vizuri zaidi
    return text.replace(WHATSAPP_URL, WHATSAPP_NUMBER)


def _without_link_line(text):
    """Post ya maandishi: Facebook inaonyesha kadi ya link yenyewe, kwa hiyo mstari wa 🔗 hauhitajiki."""
    lines = [ln for ln in text.splitlines() if not ln.strip().startswith('🔗')]
    return '\n'.join(lines).strip()


def check_photo(photo):
    """Picha iliyopakiwa ifae Facebook; vinginevyo FacebookError yenye sababu."""
    content_type = (getattr(photo, 'content_type', '') or '').lower()
    if not content_type.startswith('image/'):
        raise FacebookError('Faili hilo si picha. Weka picha (JPG au PNG).')
    if (getattr(photo, 'size', 0) or 0) > MAX_PHOTO_BYTES:
        raise FacebookError('Picha ni kubwa kuliko MB 10. Ipunguze kisha ujaribu tena.')


def publish(draft, link='', photo=None):
    """
    Chapisha kwenye ukurasa. Ukiweka `photo` (faili la picha lililopakiwa),
    post inatoka kama picha yenye maandishi ya Grace chini yake; bila picha
    inatoka kama maandishi na link. Rudisha id ya post; kosa lolote ni FacebookError.
    """
    if not is_configured():
        raise FacebookError('Facebook haijaunganishwa (FACEBOOK_PAGE_ID / FACEBOOK_PAGE_TOKEN).')
    message = post_text(draft, link)
    if not message:
        raise FacebookError('Post haina maandishi.')
    if photo is not None:
        check_photo(photo)
        if link and link not in message:
            message = f'{message}\n\n🔗 {link}'
        return publish_photo(draft, link, photo)[0]
    params = {'message': _without_link_line(message) if link else message}
    if link:
        params['link'] = link
    return _call('POST', f'{_page()}/feed', **params).get('id', '')


def publish_photo(draft, link, photo):
    """Post yenye picha. Rudisha (post_id, photo_id); photo_id inatumika kuiweka Instagram."""
    if not is_configured():
        raise FacebookError('Facebook haijaunganishwa (FACEBOOK_PAGE_ID / FACEBOOK_PAGE_TOKEN).')
    message = post_text(draft, link)
    if not message:
        raise FacebookError('Post haina maandishi.')
    check_photo(photo)
    if link and link not in message:
        message = f'{message}\n\n🔗 {link}'
    photo.seek(0)
    files = {'source': (getattr(photo, 'name', '') or 'picha.jpg', photo.read(), photo.content_type)}
    data = _call('POST', f'{_page()}/photos', files=files, caption=message, published='true')
    return data.get('post_id') or data.get('id', ''), data.get('id', '')


# ── Instagram (kupitia ukurasa wa Facebook, ufunguo ule ule) ─────────────────────

INSTAGRAM_SITE = '🌐 Zaidi: www.jamiitek.com'
# Kionjo cha makala: Instagram haifungui link, kwa hiyo msomaji anaelekezwa blog kwa jina.
INSTAGRAM_BLOG = '🌐 Soma makala kamili: www.jamiitek.com/blog'


def instagram_account():
    """id ya Instagram ya biashara iliyounganishwa na ukurasa, au '' kama hakuna."""
    if not is_configured():
        return ''
    fixed = os.getenv('INSTAGRAM_ACCOUNT_ID', '').strip()
    if fixed:
        return fixed
    data = _call('GET', _page(), fields='instagram_business_account')
    return (data.get('instagram_business_account') or {}).get('id', '')


def photo_url(photo_id):
    """Link ya umma ya picha iliyokwisha kuwekwa Facebook (Instagram inaichukua kutoka hapo)."""
    data = _call('GET', photo_id, fields='images')
    images = sorted(data.get('images') or [], key=lambda i: i.get('width', 0), reverse=True)
    if not images or not images[0].get('source'):
        raise FacebookError('Facebook haikurudisha link ya picha.')
    return images[0]['source']


def instagram_caption(draft):
    """
    Maandishi ya Instagram: sawa na ya Facebook bila link (Instagram haifungui link
    ndani ya post). Mstari wa "soma kwenye link hapa chini" unakuwa jina la tovuti.
    """
    lines = []
    for ln in post_text(draft).splitlines():
        if ln.strip().startswith('🔗') or 'http' in ln:
            continue
        if ln.strip().startswith(CTA_LINK_MARK):
            ln = INSTAGRAM_BLOG if 'makala' in ln.lower() else INSTAGRAM_SITE
        lines.append(ln)
    return '\n'.join(lines).strip()[:2200]


def cover_jpeg(image_url, max_bytes=MAX_PHOTO_BYTES):
    """
    Pakua jalada la makala (mara nyingi .webp) na ulibadilishe kuwa JPEG —
    Instagram inakubali JPEG tu. Rudisha bytes; kosa lolote ni FacebookError.
    """
    import io

    if not (image_url or '').startswith('https://'):
        raise FacebookError('Makala haina jalada lenye link ya https.')
    try:
        r = requests.get(image_url, timeout=TIMEOUT)
    except requests.RequestException as exc:
        raise FacebookError(f'Jalada la makala halikupatikana: {type(exc).__name__}') from exc
    if r.status_code != 200 or len(r.content) > max_bytes:
        raise FacebookError('Jalada la makala halikupatikana au ni kubwa mno.')
    try:
        from PIL import Image
        img = Image.open(io.BytesIO(r.content))
        img = img.convert('RGB')
        # Instagram: upana kwa urefu kati ya 4:5 na 1.91:1 — kata pembeni ikizidi
        w, h = img.size
        if w / h > 1.91:
            nw = int(h * 1.91)
            img = img.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
        elif w / h < 0.8:
            nh = int(w / 0.8)
            img = img.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
        out = io.BytesIO()
        img.save(out, format='JPEG', quality=88)
    except Exception as exc:
        raise FacebookError(f'Jalada la makala halikusomeka: {type(exc).__name__}') from exc
    return out.getvalue()


def upload_hidden_photo(jpeg_bytes, name='jalada.jpg'):
    """
    Weka picha kwenye ukurasa BILA kuichapisha (published=false) — inatumika
    kupata link ya umma ya JPEG ambayo Instagram inaweza kuichukua.
    Rudisha photo_id.
    """
    files = {'source': (name, jpeg_bytes, 'image/jpeg')}
    data = _call('POST', f'{_page()}/photos', files=files, published='false')
    if not data.get('id'):
        raise FacebookError('Facebook haikupokea jalada.')
    return data['id']


def instagram_publish(account_id, draft, image_url, wait=2, tries=6):
    """Weka post ya picha Instagram. Rudisha id ya post; kosa lolote ni FacebookError."""
    caption = instagram_caption(draft)
    creation = _call('POST', f'{account_id}/media', image_url=image_url, caption=caption).get('id')
    if not creation:
        raise FacebookError('Instagram haikupokea picha.')
    # Instagram inaichakata picha kwanza; subiri iwe tayari kabla ya kuichapisha
    for _ in range(tries):
        status = _call('GET', creation, fields='status_code').get('status_code', 'FINISHED')
        if status == 'FINISHED':
            break
        if status in ('ERROR', 'EXPIRED'):
            raise FacebookError('Instagram imeshindwa kuichakata picha.')
        time.sleep(wait)
    return _call('POST', f'{account_id}/media_publish', creation_id=creation).get('id', '')


def new_comments(since, limit=25):
    """
    Comments za watu (si za ukurasa wenyewe) zilizoandikwa baada ya `since`
    kwenye post za karibuni za ukurasa. Rudisha orodha ya dict:
    {id, message, name, post_id, post_message, created_time}.
    """
    if not is_configured():
        return []
    page = _page()
    fields = ('id,message,created_time,'
              'comments.limit(25).filter(stream).order(reverse_chronological)'
              '{id,message,created_time,from{id,name}}')
    data = _call('GET', f'{page}/feed', fields=fields, limit=10)
    out = []
    since_ts = since.timestamp()
    for post in data.get('data', []):
        for c in (post.get('comments') or {}).get('data', []):
            who = c.get('from') or {}
            if who.get('id') == page or not (c.get('message') or '').strip():
                continue
            created = _parse_time(c.get('created_time'))
            if created is None or created.timestamp() < since_ts:
                continue
            out.append({
                'id': c['id'], 'message': c['message'].strip(), 'name': who.get('name', ''),
                'post_id': post.get('id', ''), 'post_message': (post.get('message') or '')[:300],
                'created_time': created,
            })
    out.sort(key=lambda c: c['created_time'])
    return out[:limit]


def reply(comment_id, message):
    if not is_configured():
        raise FacebookError('Facebook haijaunganishwa.')
    if not (message or '').strip():
        raise FacebookError('Jibu halina maandishi.')
    return _call('POST', f'{comment_id}/comments', message=message.strip()).get('id', '')


def _parse_time(value):
    from datetime import datetime
    if not value:
        return None
    try:
        return datetime.strptime(value, '%Y-%m-%dT%H:%M:%S%z')
    except ValueError:
        return None
