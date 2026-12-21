"""
Mapigo ya moyo ya dashibodi: wageni walio online SASA na taarifa za papo hapo.

William (Des 21 2026): "mtu aone watu wangapi wapo online kwenye website yake
tena instantly isizidi hata sekunde 1 ... na message ikitumwa apate instant
notification".

Kwa nini kwenye RAM, si database
--------------------------------
Kila swali la database ni safari ya ~0.2s (Render Oregon → Supabase Stockholm).
Dashibodi inauliza kila sekunde moja; ikiuliza database ingekuwa polepole na
ingemaliza nguvu ya seva. Hapa kila kitu kiko kwenye kumbukumbu ya process:
kusoma ni chini ya milisekunde moja.

Hii ni sahihi kwa sababu seva inaendesha process MOJA (settings.SINGLE_PROCESS,
gunicorn worker 1 na threads 4): kidirisha cha tovuti, WhatsApp na dashibodi
vinagusa kumbukumbu ile ile. Kukiwa na worker zaidi ya mmoja, kila mmoja angeona
sehemu tu — hapo hifadhi hii lazima ihamie Redis au database.

Seva ikianza upya (deploy), kumbukumbu inaanza tupu: wageni wanaonekana tena
ndani ya dakika moja (kidirisha kinatuma ishara kila dakika) na hesabu ya
kwanza inachukuliwa kwenye database mara moja.

Kwa nini si WebSocket
---------------------
WebSocket au SSE zinashika thread moja kwa kila dashibodi iliyo wazi. Seva ina
threads 4 tu: dashibodi 4 zingesimamisha tovuti nzima. Kuuliza kila sekunde kwa
jibu dogo kutoka RAM ni karibu sawa kwa kasi na hakuna hatari hiyo.
"""
import hmac
import threading
import time
from collections import deque
from hashlib import sha256

from django.conf import settings

ONLINE_SECONDS = 75          # kidirisha kinatuma ishara kila sek 60 ukurasa ukiwa wazi
MAX_EVENTS = 30              # matukio ya karibuni kwa kila bot
MAX_VISITORS = 5000          # kinga ya kumbukumbu kwa bot moja
TOKEN_TTL = 12 * 3600        # tiketi ya dashibodi inadumu saa 12

_lock = threading.Lock()
_seen = {}                   # bot_id -> {visitor: (time, url)}
_events = {}                 # bot_id -> deque[(seq, time, kind, data)]
_warm = {}                   # bot_id -> idadi kutoka database (mwanzo wa process)
_seq = [int(time.time() * 1000)]  # inaanza na muda: haichanganyiki baada ya restart
_started = time.time()
_valid = set()                # bot zinazojulikana (zimeonekana database au zina dashibodi)


def _now():
    return time.time()


def known(bot_id):
    """Bot hii ipo (imeshasomwa database au ina dashibodi iliyo wazi)."""
    return str(bot_id) in _valid


def remember(bot_id):
    if len(_valid) < 100000:
        _valid.add(str(bot_id))


def seen(bot_id, visitor, url=''):
    """Mgeni amefungua ukurasa au bado yuko (ishara ya kidirisha)."""
    if not visitor:
        return
    bid = str(bot_id)
    remember(bid)
    with _lock:
        box = _seen.setdefault(bid, {})
        fresh = visitor not in box or _now() - box[visitor][0] > ONLINE_SECONDS
        if len(box) >= MAX_VISITORS and visitor not in box:
            _prune(box)
            if len(box) >= MAX_VISITORS:
                return
        box[visitor] = (_now(), (url or '')[:300])
    if fresh:
        event(bid, 'visitor', {'url': (url or '')[:300]}, quiet=True)


def gone(bot_id, visitor):
    """Mgeni amefunga ukurasa (sendBeacon ya `pagehide`)."""
    bid = str(bot_id)
    with _lock:
        box = _seen.get(bid)
        if box and box.pop(visitor, None) is not None:
            _bump(bid, 'left', {}, quiet=True)


def _prune(box):
    edge = _now() - ONLINE_SECONDS
    for k in [k for k, v in box.items() if v[0] < edge]:
        del box[k]


def online(bot_id):
    bid = str(bot_id)
    with _lock:
        box = _seen.get(bid) or {}
        _prune(box)
        return len(box)


def _bump(bid, kind, data, quiet=False):
    _seq[0] += 1
    q = _events.setdefault(bid, deque(maxlen=MAX_EVENTS))
    q.append((_seq[0], _now(), kind, data, quiet))
    return _seq[0]


def event(bot_id, kind, data=None, quiet=False):
    """
    Tukio jipya kwa dashibodi ya bot hii: 'msg' (ujumbe wa mteja), 'handoff'
    (mteja anamhitaji mtu), 'order' (oda mpya). `quiet` = hesabu tu, bila tangazo.
    Haipaswi kamwe kuvunja kazi iliyoiita.
    """
    try:
        with _lock:
            return _bump(str(bot_id), kind, dict(data or {}), quiet)
    except Exception:
        return 0


def snapshot(bot_ids, since=0):
    """
    Jibu la dashibodi: idadi online + matukio mapya baada ya `since`, kwa bot
    zote za akaunti (William Des 21 2026: tovuti yake inatumia bot moja na
    dashibodi ilikuwa kwenye bot nyingine, ikaonyesha 0).
    """
    if isinstance(bot_ids, (str, bytes)) or not hasattr(bot_ids, '__iter__'):
        bot_ids = [bot_ids]
    bids = [str(b) for b in bot_ids]
    count, q = 0, []
    with _lock:
        for bid in bids:
            box = _seen.get(bid) or {}
            _prune(box)
            count += len(box)
            q.extend(_events.get(bid) or ())
        seq = _seq[0]
    if not count and _now() - _started < ONLINE_SECONDS * 2:
        for bid in bids:
            if bid not in _warm:
                _warm[bid] = _from_db(bid)
        count = sum(_warm.get(b, 0) for b in bids)
    q.sort(key=lambda e: e[0])
    news = [{'seq': s, 'kind': k, **d} for s, _t, k, d, quiet in q if s > since and not quiet]
    return {'online': count, 'seq': seq, 'events': news[-5:]}


def _from_db(bid):
    """Baada ya restart tu: wageni walioonekana dakika 2 zilizopita."""
    try:
        from datetime import timedelta
        from django.utils import timezone
        from .models import WebVisitor
        edge = timezone.now() - timedelta(seconds=120)
        return WebVisitor.objects.filter(bot_id=bid, last_seen__gte=edge).count()
    except Exception:
        return 0


# ── Tiketi ya dashibodi ────────────────────────────────────────────────
# Dashibodi inauliza kila sekunde. Tiketi iliyosainiwa (bot + muda) inaruhusu
# ombi hilo bila kusoma session wala mtumiaji kwenye database.

def _sig(scope, exp):
    key = settings.SECRET_KEY.encode()
    return hmac.new(key, f'pulse:{scope}:{exp}'.encode(), sha256).hexdigest()[:32]


def token(bot_ids):
    """Tiketi ya bot moja au orodha ya bot (zote za akaunti)."""
    if isinstance(bot_ids, (str, bytes)) or not hasattr(bot_ids, '__iter__'):
        bot_ids = [bot_ids]
    bids = [str(b) for b in bot_ids][:20]
    for b in bids:
        remember(b)
    scope = ','.join(bids)
    exp = int(_now()) + TOKEN_TTL
    return f'{scope}.{exp}.{_sig(scope, exp)}'


def check(tok):
    """Orodha ya bot ids za tiketi halali, au None."""
    try:
        scope, exp, sig = str(tok).split('.')
        exp = int(exp)
    except (ValueError, AttributeError):
        return None
    if not scope or exp < _now() or not hmac.compare_digest(sig, _sig(scope, exp)):
        return None
    return scope.split(',')


def account_bots(client):
    """Bot ids zote za akaunti, zimehifadhiwa sek 60 (dashibodi isiulize DB kila ukurasa)."""
    if client is None:
        return []
    from django.core.cache import caches
    try:
        cache = caches['fast']
    except Exception:
        from django.core.cache import cache
    key = f'jb:bots:{client.pk}'
    ids = cache.get(key)
    if ids is None:
        from .models import BotConfig
        ids = [str(b) for b in BotConfig.objects.filter(client=client).order_by('created_at')
               .values_list('pk', flat=True)[:20]]
        cache.set(key, ids, 60)
    return ids


def reset():
    """Majaribio tu."""
    with _lock:
        _seen.clear()
        _events.clear()
        _warm.clear()
        _valid.clear()
