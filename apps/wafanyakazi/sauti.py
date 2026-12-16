"""
Kazi kwa sauti — voice note yako inakuwa kazi za timu.

Unaiandikia JamiiBot ya JamiiTek kutoka namba yako (mmiliki), kwa sauti au
maandishi, ukianza na "Timu" (au "Mteja mpya" / "Kazi mpya"):

    🎤 "Timu, Juma wa Kariakoo anataka website ya duka, bajeti laki tatu,
        namba yake 0712 345 678, anataka kabla ya tarehe 10 Januari."

JamiiBot inaigeuza sauti kuwa maandishi (Groq Whisper, tayari ipo), kisha:

  1. AI inatoa taarifa: jina, kampuni, simu, email, huduma, bajeti, tarehe
  2. Proposal ya rasimu inaundwa (Manage → Proposals), haitumwi kwa mtu
  3. Selvester anaandaa ujumbe wa kwanza kwa mteja (unasubiri idhini yako)
  4. Diana anaandaa kumbukumbu ya invoice ya awali (50% ya bajeti)
  5. Unajibiwa papo hapo: kilichoeleweka na kilichoandaliwa

Hakuna kinachomfikia mteja bila wewe kukubali (maamuzi / panel).
"""
import hashlib
import json
import logging
import re

from . import ai
from .board import found, money, site
from .team import member, signature

logger = logging.getLogger(__name__)

TRIGGER = re.compile(r'^\W*(timu|team|mteja\s+mpya|kazi\s+mpya)\b[\s,:.\-–—]*', re.I)
NUM_WORDS = {'moja': 1, 'mbili': 2, 'tatu': 3, 'nne': 4, 'tano': 5, 'sita': 6, 'saba': 7,
             'nane': 8, 'tisa': 9, 'kumi': 10}


def is_intake(text):
    return bool(TRIGGER.match(text or ''))


def _number(word):
    word = (word or '').strip().lower().replace(',', '')
    if re.fullmatch(r'\d+(\.\d+)?', word):
        return float(word)
    return NUM_WORDS.get(word)


def money_in(text):
    """'laki tatu' → 300000, 'milioni 1.5' → 1500000, 'TZS 250,000' → 250000. Au None."""
    low = (text or '').lower()
    m = re.search(r'(laki|milioni|million|elfu)\s+([\w\.,]+)', low)
    if m:
        n = _number(m.group(2))
        if n:
            return int(n * {'laki': 100_000, 'milioni': 1_000_000, 'million': 1_000_000,
                            'elfu': 1_000}[m.group(1)])
    m = re.search(r'(?:tzs|tsh|sh)\s*([\d,\.]{4,})|([\d,]{5,})\s*(?:/=|tzs|tsh|shilingi)', low)
    if m:
        digits = re.sub(r'\D', '', (m.group(1) or m.group(2)).split('.')[0])
        return int(digits) if digits else None
    return None


def phone_in(text):
    m = re.search(r'(?:\+?255|0)[\s-]?[67]\d{2}[\s-]?\d{3}[\s-]?\d{3}', text or '')
    return re.sub(r'[^\d+]', '', m.group(0)) if m else ''


def email_in(text):
    m = re.search(r'[\w.+-]+@[\w-]+\.[\w.-]+', text or '')
    return m.group(0) if m else ''


def extract(body):
    """Rudisha dict ya taarifa. AI ikishindwa, regex inapata simu, email na bajeti."""
    data = {'jina': '', 'kampuni': '', 'simu': phone_in(body), 'email': email_in(body),
            'huduma': '', 'bajeti': money_in(body), 'tarehe': '', 'maelezo': body}
    raw = ai.write(
        "Wewe ni msaidizi wa ofisi wa JamiiTek. Unapokea maelezo ya mmiliki (mara nyingi ni "
        "sauti iliyogeuzwa maandishi) kuhusu mteja au kazi mpya. Toa taarifa pekee zilizotajwa; "
        "usibuni chochote.",
        f'Maelezo ya mmiliki: "{body}"\n\nJibu kwa JSON pekee yenye funguo hizi: '
        '{"jina": "jina la mteja", "kampuni": "biashara/kampuni au mahali", '
        '"simu": "namba ya mteja kama ilitajwa", "email": "", '
        '"huduma": "anachotaka kwa maneno machache (mf. Website ya duka)", '
        '"bajeti": namba ya TZS bila koma au null (laki 3 = 300000), '
        '"tarehe": "YYYY-MM-DD kama tarehe ya mwisho ilitajwa, vinginevyo tupu", '
        '"maelezo": "muhtasari wa sentensi 1-2 wa mahitaji yake"}',
        max_tokens=400, temperature=0.1, force=True)
    m = re.search(r'\{.*\}', raw or '', re.S)
    try:
        parsed = json.loads(m.group(0)) if m else {}
    except ValueError:
        parsed = {}
    if isinstance(parsed, dict):
        for key in data:
            value = parsed.get(key)
            if value in (None, '', 'null'):
                continue
            if key == 'bajeti':
                try:
                    value = int(float(str(value).replace(',', '')))
                except ValueError:
                    continue
            data[key] = value if not isinstance(value, str) else value.strip()
    # Regex inashinda AI kwa simu na email: zimetajwa wazi au hazipo
    data['simu'] = phone_in(body) or (phone_in(str(data['simu'])) if data['simu'] else '')
    data['email'] = email_in(body) or ''
    data['ai'] = bool(parsed)
    return data


def _proposal(data):
    """Proposal ya rasimu (haitumwi). Rudisha proposal au None."""
    from apps.models import Proposal
    try:
        items = []
        if data['bajeti']:
            items = [{'desc': data['huduma'] or 'Project', 'qty': 1,
                      'unit_price': data['bajeti'], 'amount': data['bajeti']}]
        proposal = Proposal.objects.create(
            status='draft', client_name=data['jina'][:160], client_company=data['kampuni'][:160],
            client_phone=data['simu'][:40], client_email=data['email'],
            title=f"Proposal: {data['huduma'] or 'Project'}"[:200],
            project_name=(data['huduma'] or '')[:200], line_items=items)
    except Exception:
        logger.exception('[sauti] proposal')
        return None
    try:
        from apps.proposal_ai import generate_proposal
        ok, sections = generate_proposal({'client_name': data['jina'], 'company': data['kampuni'],
                                          'project_name': data['huduma']})
        if ok:
            for key, value in sections.items():
                setattr(proposal, key, value)
            proposal.save()
    except Exception:
        logger.exception('[sauti] maandishi ya proposal')
    return proposal


def _first_message(data):
    who = member('selvester')
    body = ai.write(
        ai.persona(who['name'], who['role']),
        f"Mteja mpya: {data['jina'] or 'mteja'} ({data['kampuni']}). Anataka: {data['huduma']}. "
        f"Maelezo: {data['maelezo']}.\nAndika ujumbe mfupi wa kwanza wa WhatsApp (sentensi 3-4): "
        "msalimie kwa jina, thibitisha kwa ufupi tulichoelewa kuhusu mahitaji yake, na mwambie "
        "tunamwandalia proposal. Usitaje bei wala tarehe.",
        max_tokens=260, temperature=0.4, force=True)
    if not body:
        name = data['jina'] or ''
        body = (f"Habari {name}, asante kwa kuwasiliana na JamiiTek. Tumepokea mahitaji yako "
                f"kuhusu {data['huduma'] or 'mradi wako'} na tunakuandalia proposal. "
                "Tutakutumia hivi karibuni.").replace('Habari ,', 'Habari,')
    return f"{body}\n\n— {signature('selvester').splitlines()[0]}, JamiiTek"


def intake(text):
    """Shughulikia ujumbe wako wa "Timu, ...". Rudisha jibu la kukutumia."""
    body = TRIGGER.sub('', text or '', count=1).strip()
    if len(body) < 8:
        return ('Niambie zaidi baada ya neno "Timu": jina la mteja, anachotaka, bajeti na '
                'namba yake kama unayo.')
    ref = hashlib.sha1(body.encode()).hexdigest()[:10]
    data = extract(body)
    name = data['jina'] or 'Mteja mpya'
    what = data['huduma'] or 'kazi mpya'

    facts = [f"Maneno yako: \"{body}\""]
    for label, key in (('Kampuni/mahali', 'kampuni'), ('Simu', 'simu'), ('Email', 'email'),
                       ('Tarehe ya mwisho', 'tarehe')):
        if data[key]:
            facts.append(f"{label}: {data[key]}")
    if data['bajeti']:
        facts.append(f"Bajeti: {money(data['bajeti'])}")

    proposal = _proposal(data) if data['ai'] or data['bajeti'] else None
    link = site(f'/manage/proposals/{proposal.pk}/edit/') if proposal else site('/manage/proposals/new/')
    channel = 'whatsapp' if data['simu'] else 'email' if data['email'] else 'none'
    draft = (lambda: _first_message(data)) if channel != 'none' else None
    if channel == 'email':
        draft = (lambda: (f"JamiiTek: {what}", _first_message(data)))

    selv, _ = found('selvester', f'selv:sauti:{ref}', f'Mteja mpya kwa sauti yako: {name} — {what}',
                    draft=draft, priority=1, detail='\n'.join(facts), link=link,
                    channel=channel, recipient_name=data['jina'][:160],
                    recipient_phone=data['simu'][:40], recipient_email=data['email'])
    lines = [f"✅ Nimeelewa: *{name}*" + (f" ({data['kampuni']})" if data['kampuni'] else '')
             + f" anataka {what}."]
    extra = []
    if data['bajeti']:
        extra.append(f"bajeti {money(data['bajeti'])}")
    if data['tarehe']:
        extra.append(f"kabla ya {data['tarehe']}")
    if extra:
        lines[0] = lines[0][:-1] + ', ' + ', '.join(extra) + '.'
    lines.append('')
    if proposal:
        lines.append(f"• Proposal ya rasimu imeandaliwa: {link}")
    if channel != 'none' and selv.draft:
        lines.append(f"• Ujumbe wa kwanza kwa {name} uko tayari na unasubiri idhini yako.")
    else:
        lines.append(f"• Selvester ameweka kazi ya kumfuatilia {name}. Sikuona namba wala email yake.")

    if data['bajeti']:
        deposit = int(data['bajeti']) // 2
        found('diana', f'diana:sauti:{ref}', f'Andaa invoice ya awali ya {name}: {money(deposit)} (50%)',
              priority=2, link=site('/manage/invoices/new/'),
              detail=f"Kutoka kwa voice note yako. {what}, bajeti {money(data['bajeti'])}. "
                     f"Invoice ya awali ni 50%: {money(deposit)}.")
        lines.append(f"• Diana amekumbuka invoice ya awali: {money(deposit)} (50%).")
    if not data['ai']:
        lines.append("• AI haikupatikana, kwa hiyo nimehifadhi maneno yako kama yalivyo.")
    lines += ['', "Jibu *maamuzi* kuona kila kinachosubiri sasa hivi."]
    return '\n'.join(lines)
