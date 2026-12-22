"""
Kipimo cha nafasi ya Supabase Storage + tahadhari ya 80%.

William (Des 22 2026): "weka na tahadhari ya kujaza storage iliyopo kwa plan ya
bure ili ikifika asilimia 80 nijue".

Kifurushi cha bure cha Supabase kina 1 GB ya file kwa PROJECT NZIMA: bucket ya
umma (`media`, picha za tovuti) na ya siri (Picha & Faili) zinashiriki nafasi
moja. Kwa hiyo tunapima bucket ZOTE kwa S3 (ListBuckets + ListObjectsV2),
si faili za Picha & Faili peke yake.

- `measure()` inapima na kuhifadhi jibu kwenye cache (`default`, Redis prod).
  Inaendeshwa kila saa 6 na kazi za ratiba (`storage_usage`) na mara moja
  baada ya upakiaji unaoweza kuvuka kikomo.
- `check_and_alert()` inamtumia mmiliki taarifa kupitia `notify()` (njia zile
  zile za alerts za mfumo: Telegram / WhatsApp / ALERT_EMAIL) ikifika 80%,
  tena 90% na 95%; ikibaki juu, inakumbusha kila siku 7.
- `banner()` inasomwa na kila ukurasa wa Manage kutoka RAM (bila swali la DB).
"""
import logging
import threading
import time

from django.conf import settings
from django.core.cache import cache, caches

from . import storage

logger = logging.getLogger('jamiitek.storage_usage')

USAGE_KEY = 'storage:usage'
ALERT_KEY = 'storage:alerted'
STEPS = (95, 90, 80)
REMIND_EVERY = 7 * 24 * 3600
_FAST_TTL = 600
_lock = threading.Lock()


def limit_bytes():
    mb = getattr(settings, 'SUPABASE_STORAGE_LIMIT_MB', 1024) or 1024
    return int(mb) * 1024 * 1024


def alert_percent():
    return int(getattr(settings, 'STORAGE_ALERT_PERCENT', 80) or 80)


def _fast():
    return caches['fast']


def _buckets(s3):
    names = {storage._bucket(), storage.private_bucket()}
    try:
        names |= {b['Name'] for b in s3.list_buckets().get('Buckets', [])}
    except Exception:
        logger.info('ListBuckets haikupatikana; napima bucket mbili zinazojulikana')
    return sorted(names)


def measure():
    """Pima bucket zote. Inarudisha dict au None (haijasanidiwa / kosa)."""
    if not storage.is_configured():
        return None
    total, files, per = 0, 0, {}
    try:
        s3 = storage._s3()
        for name in _buckets(s3):
            size = n = 0
            token = None
            while True:
                kw = {'Bucket': name, 'MaxKeys': 1000}
                if token:
                    kw['ContinuationToken'] = token
                try:
                    page = s3.list_objects_v2(**kw)
                except Exception as e:
                    code = getattr(e, 'response', {}).get('Error', {}).get('Code', '')
                    if code in ('NoSuchBucket', '404'):
                        break                    # bucket ya siri bado haijaundwa
                    raise
                for obj in page.get('Contents', []) or []:
                    size += obj.get('Size', 0) or 0
                    n += 1
                if not page.get('IsTruncated'):
                    break
                token = page.get('NextContinuationToken')
                if not token:
                    break
            per[name] = size
            total += size
            files += n
    except Exception:
        logger.warning('kupima storage kumeshindwa', exc_info=True)
        return None
    data = {'bytes': total, 'files': files, 'buckets': per,
            'limit': limit_bytes(), 'at': time.time()}
    _save(data)
    return data


def _save(data):
    cache.set(USAGE_KEY, data, None)
    _fast().set(USAGE_KEY, data, _FAST_TTL)


def usage():
    """Kipimo cha mwisho (kutoka RAM, au cache ya pamoja). None kama bado hakijapimwa."""
    data = _fast().get(USAGE_KEY)
    if data is None:
        try:
            data = cache.get(USAGE_KEY)
        except Exception:
            data = None
        _fast().set(USAGE_KEY, data or {}, _FAST_TTL)
    return data or None


def percent(data=None):
    data = data if data is not None else usage()
    if not data:
        return None
    return round(data['bytes'] * 100 / (data.get('limit') or limit_bytes()), 1)


def add(nbytes):
    """Upakiaji/ufutaji: sasisha kipimo bila kupima upya; kikikaribia kikomo, pima na tahadhari."""
    data = usage()
    if not data:
        return
    data = dict(data, bytes=max(0, data['bytes'] + nbytes))
    _save(data)
    if nbytes > 0 and percent(data) >= alert_percent():
        threading.Thread(target=_measure_and_alert, name='storage-usage', daemon=True).start()


def _measure_and_alert():
    if not _lock.acquire(blocking=False):
        return
    try:
        check_and_alert()
    except Exception:
        logger.exception('tahadhari ya storage imeshindwa')
    finally:
        _lock.release()
        from django.db import connections
        connections.close_all()


def measure_soon():
    """Bado hakuna kipimo (mf. baada ya deploy ya kwanza): pima nyuma, mara moja tu."""
    if _fast().get('storage:measuring'):
        return
    _fast().set('storage:measuring', 1, 300)
    threading.Thread(target=_measure_and_alert, name='storage-usage', daemon=True).start()


def check_and_alert(data=None, send=True):
    """Pima (kama haijapewa data) na tuma taarifa ikihitajika. Inarudisha hatua iliyotumwa au None."""
    data = data or measure()
    pct = percent(data)
    if pct is None:
        return None
    steps = sorted({alert_percent(), *(s for s in STEPS if s > alert_percent())}, reverse=True)
    level = next((s for s in steps if pct >= s), None)
    last = cache.get(ALERT_KEY) or {}
    if level is None:
        if last:
            cache.delete(ALERT_KEY)          # imeshuka chini: tahadhari ijayo ianze upya
        return None
    fresh = level > last.get('level', 0) or time.time() - last.get('at', 0) > REMIND_EVERY
    if not fresh:
        return None
    if send:
        from .notify import notify
        used, lim = _mb(data['bytes']), _mb(data.get('limit') or limit_bytes())
        icon = '🔴' if level >= 95 else '🟡'
        text = (f'{icon} <b>Hifadhi ya Supabase imefika {pct:g}%</b>\n'
                f'{used} kati ya {lim} zimetumika (picha za tovuti + Picha & Faili).\n\n'
                'Ikijaa, upakiaji mpya utakataliwa. Futa faili usizohitaji kwenye '
                'Manage → Picha & Faili, au panua kifurushi cha Supabase.')
        notify(text)
    cache.set(ALERT_KEY, {'level': level, 'at': time.time()}, None)
    return level


def _mb(n):
    return f'{n / (1024 * 1024):,.0f} MB' if n < 1024 ** 3 else f'{n / 1024 ** 3:,.2f} GB'


def banner():
    """Kwa base.html ya Manage: dict ya onyo au None. Haigusi database."""
    data = usage()
    pct = percent(data)
    if pct is None or pct < alert_percent():
        return None
    return {'pct': pct, 'used': _mb(data['bytes']), 'limit': _mb(data.get('limit') or limit_bytes()),
            'full': pct >= 95}
