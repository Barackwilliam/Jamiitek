"""
Saa mbili za maamuzi.

Badala ya maombi ya idhini kukufikia moja moja siku nzima, timu inakusanya
kila kitu kinachosubiri na kukutumia ujumbe MMOJA mara mbili kwa siku
(WORKERS_DECISION_HOURS, chaguo-msingi saa 2 asubuhi na saa 7 mchana):

    👔 Maamuzi ya saa 2 asubuhi — 3 zinasubiri
    1. [Diana] Invoice ya Kilimoni imechelewa siku 9
       Kwa: Victor · Email
       «Hello Victor, this is a friendly reminder…»
    2. …

Unajibu kwa WhatsApp ileile (JamiiBot ya JamiiTek):

    1 ndio, 2 hapana, 3 badilisha: bei iwe 250,000
    zote ndio

  • ndio       → inatumwa (actions.approve — njia pekee ya kumfikia mteja)
  • hapana     → inaachwa
  • badilisha  → mfanyakazi anaiandika upya kwa maelekezo yako, Mhakiki
                 anaikagua, na unapata rasimu mpya ya kukubali
  • maamuzi    → (ujumbe peke yake) orodha mpya sasa hivi

Kazi ya haraka (priority 1) bado inaweza kwenda wILife papo hapo; nyingine
zote zinasubiri saa ya maamuzi (WORKERS_BATCH_APPROVALS=0 kurudisha njia ya zamani).
"""
import logging
import os
import re
from datetime import timedelta

from django.utils import timezone

from .models import Alama, Kazi
from .team import member

logger = logging.getLogger(__name__)

MAX_ITEMS = 12
LIST_KEY = 'maamuzi:orodha'
LIST_TTL = timedelta(hours=36)
WINDOW_HOURS = 2      # mzunguko wa dakika 30 ukichelewa, bado unaipata saa yake

YES = ('ndio', 'ndiyo', 'ndyo', 'ok', 'sawa', 'tuma', 'kubali', 'yes', 'poa')
NO = ('hapana', 'acha', 'kataa', 'no', 'futa')
EDIT = ('badilisha', 'rekebisha', 'edit')
WORDS = '|'.join(YES + NO + EDIT)
ITEM = re.compile(rf'(?:^|(?<=[\s,;]))(\d{{1,2}})\s*[\.\):-]?\s*({WORDS})\b', re.I)
ALL = re.compile(rf'^\s*(zote|yote|all)\s+({"|".join(YES + NO)})\b', re.I)
LIST_CMD = re.compile(r'^\s*(maamuzi|idhini|approvals?)\s*[.!?]?\s*$', re.I)

SW_HOUR = {6: 'saa 12 asubuhi', 7: 'saa 1 asubuhi', 8: 'saa 2 asubuhi', 9: 'saa 3 asubuhi',
           10: 'saa 4 asubuhi', 11: 'saa 5 asubuhi', 12: 'saa 6 mchana', 13: 'saa 7 mchana',
           14: 'saa 8 mchana', 15: 'saa 9 alasiri', 16: 'saa 10 jioni', 17: 'saa 11 jioni',
           18: 'saa 12 jioni', 19: 'saa 1 usiku', 20: 'saa 2 usiku', 21: 'saa 3 usiku'}


def batching():
    return os.getenv('WORKERS_BATCH_APPROVALS', '1').strip().lower() not in ('0', 'false', 'no', 'off')


def hours():
    out = []
    for part in os.getenv('WORKERS_DECISION_HOURS', '8,13').split(','):
        try:
            h = int(part.strip())
        except ValueError:
            continue
        if 0 <= h <= 23:
            out.append(h)
    return sorted(set(out)) or [8, 13]


def pending():
    return list(Kazi.objects.filter(status=Kazi.AWAITING).order_by('priority', 'created_at')[:MAX_ITEMS])


def _preview(text, n=220):
    text = ' '.join((text or '').split())
    return text if len(text) <= n else text[:n - 1] + '…'


def build(now, items=None):
    """Rudisha (maandishi, [kazi ids]). Maandishi tupu kama hakuna kinachosubiri."""
    from .board import site

    items = pending() if items is None else items
    if not items:
        return '', []
    total = Kazi.objects.filter(status=Kazi.AWAITING).count()
    when = SW_HOUR.get(now.hour, f'{now:%H:%M}')
    lines = [f"👔 *Maamuzi ya {when}* — {total} zinasubiri", ""]
    for n, kazi in enumerate(items, 1):
        who = member(kazi.worker)['name']
        lines.append(f"*{n}.* [{who}] {kazi.title}")
        to = kazi.recipient_name or kazi.recipient_email or kazi.recipient_phone
        where = kazi.get_channel_display() if kazi.channel != 'none' else ''
        meta = ' · '.join(x for x in (f'Kwa: {to}' if to else '', where) if x)
        if meta:
            lines.append(f"   {meta}")
        if kazi.draft:
            lines.append(f"   «{_preview(kazi.draft)}»")
        if kazi.ubora is not None and kazi.ubora < 7 and kazi.ukaguzi:
            lines.append(f"   ⚠️ Mhakiki ({kazi.ubora}/10): {_preview(kazi.ukaguzi, 160)}")
        lines.append("")
    if total > len(items):
        lines.append(f"…na nyingine {total - len(items)} kwenye panel.")
        lines.append("")
    lines.append("Jibu hivi: *1 ndio* · *2 hapana* · *3 badilisha: maelekezo yako* · *zote ndio*")
    lines.append(f"Kusoma rasimu kamili: {site('/manage/wafanyakazi/')}")
    return "\n".join(lines).strip(), [k.pk for k in items]


def remember(ids, now=None):
    now = now or timezone.now()
    Alama.put(LIST_KEY, f"{now.isoformat(timespec='seconds')}|{','.join(str(i) for i in ids)}")


def recall(now=None):
    """Orodha ya mwisho: {namba: kazi_id}, au {} kama imepitwa na wakati."""
    from datetime import datetime
    raw = Alama.get(LIST_KEY)
    if not raw or '|' not in raw:
        return {}
    stamp, ids = raw.split('|', 1)
    try:
        when = datetime.fromisoformat(stamp)
    except ValueError:
        return {}
    if (now or timezone.now()) - when > LIST_TTL:
        return {}
    return {n: int(i) for n, i in enumerate((x for x in ids.split(',') if x), 1)}


def to_owner(text):
    """
    Tuma kwa WhatsApp ya mmiliki kupitia JamiiBot ya JamiiTek, ili ajibu hapo
    hapo kwa namba. Ikishindikana: wILife / email / Telegram (deliver_report).
    """
    try:
        from apps.chatbot import bridge

        from .ibrahimu import bots
        bot = next((b for b in bots() if b.owner_whatsapp), None)
        if bot and bridge.is_configured():
            res = bridge.BaileysHandler(bot).send_text(bot.owner_whatsapp, text)
            if res.get('success'):
                return 'whatsapp'
    except Exception:
        logger.exception('[maamuzi] WhatsApp kwa mmiliki')
    from .wilife import deliver_report
    return deliver_report(text) or ''


def send(now, force=False):
    text, ids = build(now)
    if not text:
        return 'hakuna kinachosubiri'
    remember(ids, now)
    return to_owner(text) or 'haikufika'


def due_slot(now):
    for h in reversed(hours()):
        if h <= now.hour < h + WINDOW_HOURS:
            return h
    return None


def run(now):
    """Inaitwa na runner kila mzunguko. Inatuma mara moja kwa kila saa ya maamuzi."""
    if not batching():
        return {'detail': 'imezimwa (WORKERS_BATCH_APPROVALS=0)'}
    slot = due_slot(now)
    if slot is None:
        return {'detail': 'si saa ya maamuzi'}
    mark = f'maamuzi:sent:{now:%Y-%m-%d}:{slot}'
    if Alama.get(mark):
        return {'detail': 'tayari'}
    result = send(now)
    Alama.put(mark, result)
    return {'slot': slot, 'result': result}


# ── Majibu yako ─────────────────────────────────────────────────

def parse(text):
    """
    Rudisha [(namba, 'ndio'|'hapana'|'badilisha', maelekezo)], ('all', kitendo) kwa
    "zote ndio", au None kama ujumbe si jibu la maamuzi.
    """
    text = (text or '').strip()
    if not re.match(r'^\s*(\d{1,2}|zote|yote|all)\b', text, re.I):
        return None
    m = ALL.match(text)
    if m:
        word = m.group(2).lower()
        return [('all', 'ndio' if word in YES else 'hapana', '')]
    found = []
    marks = list(ITEM.finditer(text))
    for i, m in enumerate(marks):
        word = m.group(2).lower()
        action = 'ndio' if word in YES else 'hapana' if word in NO else 'badilisha'
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        note = text[m.end():end].strip(' ,;:.\n') if action == 'badilisha' else ''
        found.append((int(m.group(1)), action, note))
    return found or None


def execute(decisions, now=None):
    """Tekeleza majibu yako. Rudisha ujumbe wa kukujibu."""
    from . import actions
    from .mhakiki import rewrite

    mapping = recall(now)
    if not mapping:
        return ("Orodha ya maamuzi imepitwa na wakati au haipo. Andika *maamuzi* "
                "nikutumie orodha mpya.")
    if decisions and decisions[0][0] == 'all':
        action = decisions[0][1]
        decisions = [(n, action, '') for n in mapping]

    lines = []
    for n, action, note in decisions:
        kazi_id = mapping.get(n)
        if not kazi_id:
            lines.append(f"{n}: namba hii haipo kwenye orodha.")
            continue
        kazi = Kazi.objects.filter(pk=kazi_id).first()
        if kazi is None or not kazi.is_live:
            lines.append(f"{n}: tayari imeshughulikiwa.")
            continue
        if action == 'ndio':
            ok, message = actions.approve(kazi_id)
            lines.append(f"{n}: {'✅' if ok else '⚠️'} {message}")
        elif action == 'hapana':
            ok, message = actions.dismiss(kazi_id, 'Umekataa kwenye maamuzi ya WhatsApp.')
            lines.append(f"{n}: ❌ {message}")
        else:
            if not note:
                lines.append(f"{n}: niambie cha kubadilisha, mfano *{n} badilisha: fupisha*.")
                continue
            new = rewrite(kazi, note)
            if new:
                lines.append(f"{n}: ✏️ Rasimu mpya:\n«{_preview(new, 600)}»\nJibu *{n} ndio* kuituma.")
            else:
                lines.append(f"{n}: sikuweza kuiandika upya sasa hivi. Irekebishe kwenye panel.")
    return "\n".join(lines) or "Sijaona uamuzi kwenye ujumbe huo."
