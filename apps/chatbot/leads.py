"""
Wateja wenye nia ya kununua (leads) — JamiiBot kama chombo cha mauzo.

Bot inapoona mteja ana nia (anauliza bei, anasema anahitaji, anataka
kuagiza), AI inasoma mazungumzo na kuandika kwa ufupi:

    jina, anachotaka, bajeti, lini, hatua (anauliza / anataka / tayari)

Inahifadhiwa kwenye `Conversation.metadata['lead']` — hakuna jedwali jipya.

Mteja akiwa "moto" (yuko tayari, au tunajua anachotaka pamoja na bajeti
au muda), mmiliki anapokea muhtasari mmoja kwenye WhatsApp yake, ili
amalizie mauzo mwenyewe. Mara moja tu kwa mteja ndani ya siku 7 — taarifa
kila ujumbe zingemfanya aache kuzisoma.

Bot HAIMTUMII mteja ujumbe wa kufuatilia hapa. Ufuatiliaji wa wateja
waliokaa kimya ni wa Ibrahimu → Selvester (apps/wafanyakazi), ambao
unasubiri idhini ya mmiliki kabla ya kutumwa.
"""
import json
import logging
import re
from datetime import datetime, timedelta

from django.utils import timezone

logger = logging.getLogger(__name__)

# Maneno yanayoonyesha nia ya kununua. Ibrahimu (wafanyakazi) anatumia haya haya.
BUYING = re.compile(
    r'\b(bei|gharama|kiasi gani|shilingi ngapi|ngapi|nataka|nahitaji|tunahitaji|tunataka|'
    r'kununua|nunua|kulipia|lipia|nilipie|kifurushi|package|agiza|kuagiza|oda|order|'
    r'price|cost|how much|quotation|quote|buy|purchase|i need|i want|we need)\b', re.I)

# AI isiitwe kila ujumbe: angalau jumbe 2 za mteja tangu ilipoangalia mara ya mwisho.
EVERY_USER_MSGS = 2
NOTIFY_AGAIN_AFTER = timedelta(days=7)
STAGES = ('anauliza', 'anataka', 'tayari')

PROMPT = """Soma mazungumzo haya kati ya biashara "{business}" na mteja.

{history}

Andika kwa JSON PEKEE taarifa za mauzo kuhusu MTEJA huyu, kwa muundo huu:
{{"jina": "", "anachotaka": "", "bajeti": "", "lini": "", "hatua": "anauliza", "muhtasari": ""}}

- jina: jina alilojitaja mteja mwenyewe. Kama hakujitaja, "".
- anachotaka: bidhaa au huduma anayoitaka, kwa maneno machache.
- bajeti: kiasi alichosema anaweza kulipa, au "". USICHUKUE bei ambayo bot ilitaja.
- lini: anapohitaji (mf. "wiki hii", "Januari"), au "".
- hatua: "anauliza" (anauliza tu), "anataka" (ameonyesha anahitaji),
  au "tayari" (anataka kuagiza/kulipa/kuanza sasa).
- muhtasari: sentensi moja kwa mmiliki: mteja anataka nini na kinachobaki.

SHERIA: Usibuni. Kama kitu hakijasemwa na mteja, acha "". Lugha ya mteja."""


def has_intent(text):
    return bool(BUYING.search(text or ''))


def get(conv):
    lead = (conv.metadata or {}).get('lead')
    return lead if isinstance(lead, dict) else None


def is_hot(lead):
    if not lead:
        return False
    if lead.get('hatua') == 'tayari':
        return True
    return bool(lead.get('anachotaka') and (lead.get('bajeti') or lead.get('lini')))


def _user_count(conv):
    return conv.messages.filter(role='user').count()


def maybe_capture(bot, wa, conv, text):
    """
    Inaitwa baada ya bot kujibu. Kamwe haivunji mazungumzo.

    Inarudisha lead (dict) iliyosasishwa, au None.
    """
    try:
        return _capture(bot, wa, conv, text)
    except Exception:
        logger.exception('[%s] kusoma lead kumeshindwa', getattr(bot, 'session_name', ''))
        return None


def _capture(bot, wa, conv, text):
    if bot.is_owner(conv.customer_phone):
        return None
    lead = get(conv)
    if not lead and not has_intent(text):
        return None

    users = _user_count(conv)
    if lead and users - int(lead.get('at_user_msgs') or 0) < EVERY_USER_MSGS and not has_intent(text):
        return lead

    found = extract(bot, conv)
    if not found:
        return lead

    lead = {**(lead or {}), **found, 'at_user_msgs': users,
            'updated_at': timezone.now().isoformat()}
    lead.setdefault('first_seen', lead['updated_at'])
    meta = dict(conv.metadata or {})
    meta['lead'] = lead
    conv.metadata = meta
    if lead.get('jina') and not conv.customer_name:
        conv.customer_name = lead['jina'][:100]
        conv.save(update_fields=['metadata', 'customer_name'])
    else:
        conv.save(update_fields=['metadata'])

    if is_hot(lead) and _should_notify(lead):
        notify_owner(bot, wa, conv, lead)
    return lead


def extract(bot, conv):
    """AI inasoma jumbe za mwisho na kurudisha dict, au None ikishindwa."""
    from apps import llm
    from .knowledge import GROQ_URL, MODEL

    msgs = list(conv.messages.order_by('-created_at')[:16])[::-1]
    if not msgs:
        return None
    history = "\n".join(f"{'Mteja' if m.role == 'user' else 'Bot'}: {(m.content or '')[:300]}"
                        for m in msgs)
    payload = {
        'model': MODEL,
        'messages': [{'role': 'user', 'content': PROMPT.format(
            business=bot.business_name, history=history)}],
        'temperature': 0.1, 'max_tokens': 250,
        'response_format': {'type': 'json_object'},
    }
    r = llm.post(GROQ_URL, headers={'Content-Type': 'application/json'}, json=payload, timeout=25)
    if r.status_code != 200:
        return None
    return parse(r.json()['choices'][0]['message']['content'])


def parse(text):
    """JSON ya AI → dict safi. Inavumilia ```json na maneno ya ziada."""
    m = re.search(r'\{.*\}', text or '', re.S)
    if not m:
        return None
    try:
        data = json.loads(m.group(0))
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    out = {}
    for key, limit in (('jina', 60), ('anachotaka', 160), ('bajeti', 60),
                       ('lini', 60), ('muhtasari', 300)):
        value = data.get(key)
        out[key] = str(value).strip()[:limit] if value not in (None, '') else ''
    stage = str(data.get('hatua') or '').strip().lower()
    out['hatua'] = stage if stage in STAGES else 'anauliza'
    return out


def _should_notify(lead):
    last = lead.get('notified_at')
    if not last:
        return True
    try:
        when = datetime.fromisoformat(last)
    except ValueError:
        return True
    return timezone.now() - when >= NOTIFY_AGAIN_AFTER


def summary_lines(lead):
    """Mistari ya lead kwa taarifa za mmiliki (hapa na kwenye handoff)."""
    if not lead:
        return []
    lines = []
    for label, key in (('Anachotaka', 'anachotaka'), ('Bajeti', 'bajeti'), ('Lini', 'lini')):
        if lead.get(key):
            lines.append(f"{label}: {lead[key]}")
    if lead.get('muhtasari'):
        lines.append(f"_{lead['muhtasari']}_")
    return lines


def _contact(conv):
    ident = conv.customer_phone or ''
    # LID (tarakimu 15) si namba ya kupiga
    return 'fungua chat kwenye WhatsApp ya biashara' if len(ident) >= 15 else ident


def notify_owner(bot, wa, conv, lead):
    """Muhtasari mmoja kwa mmiliki. Unafuata swichi ile ile ya taarifa za handoff."""
    if not bot.notify_handoff or not bot.owner_digits or wa is None:
        return False
    who = conv.customer_name or lead.get('jina') or conv.wa_contact_name or 'Mteja'
    head = ("💰 *Mteja yuko tayari kununua*" if lead.get('hatua') == 'tayari'
            else "💰 *Mteja mwenye nia ya kununua*")
    lines = [head, "", f"*{who}* — {_contact(conv)}", *summary_lines(lead), "",
             "Bot inaendelea kumhudumia.",
             f"Ukitaka kumchukua mwenyewe: `simamisha {conv.customer_phone}`"]
    res = wa.send_text(bot.owner_whatsapp, "\n".join(lines))
    if not res.get('success'):
        logger.error('[%s] taarifa ya lead imeshindwa: %s', bot.session_name, res.get('error'))
        return False
    meta = dict(conv.metadata or {})
    meta['lead'] = {**lead, 'notified_at': timezone.now().isoformat()}
    conv.metadata = meta
    conv.save(update_fields=['metadata'])
    return True


# ── Amri ya mmiliki: `wateja` ──────────────────────────────────────

LIST_DAYS = 7


def owner_list_text(bot, now=None):
    """Wateja wenye nia wa siku 7 zilizopita — walio tayari kwanza."""
    from .models import Conversation

    now = now or timezone.now()
    rows = []
    for conv in (Conversation.objects.filter(bot=bot, last_message_at__gte=now - timedelta(days=LIST_DAYS))
                 .order_by('-last_message_at')[:200]):
        lead = get(conv)
        if lead:
            rank = STAGES.index(lead.get('hatua', 'anauliza')) if lead.get('hatua') in STAGES else 0
            rows.append((-rank, conv, lead))
    if not rows:
        return "Hakuna mteja mwenye nia ya kununua katika siku 7 zilizopita."
    rows.sort(key=lambda r: r[0])
    lines = [f"*Wateja wenye nia ({len(rows)})*", ""]
    for _, conv, lead in rows[:10]:
        who = conv.customer_name or lead.get('jina') or conv.wa_contact_name or 'Hajulikani'
        what = lead.get('anachotaka') or 'hajasema bado'
        lines.append(f"• *{who}* — {_contact(conv)}")
        lines.append(f"  {what} · {lead.get('hatua', 'anauliza')}")
    return "\n".join(lines)
