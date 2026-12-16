"""
Mhakiki wa ubora — anakagua kila rasimu kabla haijakufikia.

Kila rasimu ya kwenda kwa mteja (email, WhatsApp, post, comment, FAQ)
inapitishwa hapa mara inapoundwa (board.found):

  1. Ukaguzi wa kanuni (bure, haukosei):
       • namba za zamani za JamiiTek  → zinabadilishwa zenyewe kuwa namba ya sasa
       • namba ya simu isiyojulikana   → onyo (inaweza kuwa namba ya malipo ya mtu mwingine)
       • bei isiyo kwenye kitabu cha ukweli wala kwenye kazi yenyewe → onyo
       • alama za kujaza ([Jina], {name}, XXX) na maneno ya "kama AI" → onyo
  2. Ukaguzi wa AI (kama kikomo cha mzunguko kinaruhusu) kwa email na WhatsApp:
     lugha, heshima na sauti ya JamiiTek. Rasimu dhaifu inaandikwa upya,
     lakini haipiti kama imeleta tatizo jipya la kanuni.

Matokeo: `kazi.ubora` (0-10) na `kazi.ukaguzi` (alichoona) — unaviona
kwenye panel na kwenye ujumbe wa maamuzi.

Kujifunza: ukirekebisha rasimu kabla ya kukubali, au ukisema "badilisha: ...",
somo linahifadhiwa (model Somo). Mfanyakazi husika anasoma masomo yake ya
karibuni kila anapoandika (ai.persona → lessons_prompt).
"""
import json
import logging
import re

from . import ai, ukweli
from .models import Kazi, Somo
from .team import TEAM, member

logger = logging.getLogger(__name__)

CLIENT_CHANNELS = ('email', 'whatsapp', 'social', 'fbcomment', 'faq')
AI_CHANNELS = ('email', 'whatsapp')
AI_RESERVE = 4   # Mhakiki hatumii AI kama wafanyakazi wanahitaji maombi yaliyobaki
LESSONS = 5

PLACEHOLDER = re.compile(r'\[[A-Z][A-Za-z ]{1,20}\]|\{[a-z_]{2,20}\}|\bX{3,}\b|<[A-Z_ ]{3,}>|\bjina la mteja\b',
                         re.I)
AI_TALK = re.compile(r'\b(as an ai|language model|kama ai|mimi ni ai|i am an ai|modeli ya lugha)\b', re.I)
AMOUNT = re.compile(
    r'(?:(?:TZS|Tsh\.?|TSh|Sh\.?|shilingi)\s*([\d][\d,\.]{2,}))|(?:([\d][\d,\.]{2,})\s*(?:/=|TZS|Tsh|shilingi))',
    re.I)


def _digits_set(text):
    return ukweli.phone_digits(text)


def _amounts(text):
    out = set()
    for m in AMOUNT.finditer(text or ''):
        raw = (m.group(1) or m.group(2) or '').rstrip('.,')
        n = re.sub(r'\D', '', raw.split('.')[0] if raw.count('.') == 1 and len(raw.split('.')[1]) <= 2 else raw)
        if n and int(n) >= 1000:
            out.add(int(n))
    return out


def _all_numbers(text):
    return {int(re.sub(r'\D', '', n)) for n in re.findall(r'\d[\d,]{2,}', text or '')
            if re.sub(r'\D', '', n)}


def _fix_old_phones(draft):
    """Badilisha namba za zamani kuwa namba ya sasa. Rudisha (rasimu, idadi)."""
    current = ukweli.get('simu', '0750 910 158')
    count = 0
    for old in [p.strip() for p in ukweli.get('namba_zamani').split(',') if p.strip()]:
        digits = re.sub(r'\D', '', old)
        if len(digits) < 9:
            continue
        tail = digits[-9:]
        pattern = r'(?:\+?255|0)[\s-]?' + r'[\s-]?'.join([tail[:3], tail[3:6], tail[6:]])
        draft, n = re.subn(pattern, current, draft)
        count += n
    return draft, count


def check_rules(kazi, draft=None):
    """Rudisha (alama, matatizo, rasimu_iliyorekebishwa)."""
    draft = kazi.draft if draft is None else draft
    problems, score = [], 10

    draft, fixed = _fix_old_phones(draft)
    if fixed:
        problems.append('Namba ya zamani ya JamiiTek imebadilishwa kuwa namba ya sasa.')

    allowed = ukweli.known_phones() | _digits_set(kazi.recipient_phone)
    strange = sorted(p for p in _digits_set(draft) - allowed)
    if strange:
        score -= 3
        problems.append(f"Namba isiyojulikana kwenye rasimu (…{', …'.join(s[-4:] for s in strange)}). "
                        'Hakikisha si namba ya malipo ya mtu mwingine.')

    known_amounts = _all_numbers(' '.join(v for v in ukweli.facts().values()))
    known_amounts |= _all_numbers(' '.join([kazi.detail or '', kazi.title or '', kazi.subject or '']))
    loose = sorted(a for a in _amounts(draft) if a not in known_amounts)
    if loose:
        score -= 2
        problems.append('Bei isiyo kwenye kitabu cha ukweli wala kwenye kazi: '
                        + ', '.join(f'{a:,}' for a in loose[:3]) + '.')

    if PLACEHOLDER.search(draft):
        score -= 3
        problems.append('Kuna sehemu ya kujaza iliyosahaulika (mf. [Jina]).')
    if AI_TALK.search(draft):
        score -= 4
        problems.append('Rasimu inajitaja kama AI.')
    if kazi.channel == 'whatsapp' and len(draft) > 900:
        score -= 1
        problems.append('Ujumbe wa WhatsApp ni mrefu mno.')
    return max(0, score), problems, draft


def _ai_review(kazi):
    """Rudisha (alama, tatizo, rasimu_bora) au None."""
    lang = 'Kiingereza' if kazi.channel == 'email' else 'Kiswahili'
    raw = ai.write(
        "Wewe ni Mhakiki wa ubora wa JamiiTek. Unakagua rasimu za ujumbe kwa wateja kabla "
        "mmiliki hajaziona. Kipimo: lugha sahihi na fasaha, heshima, ufupi, sauti ya kampuni "
        "ya kitaalamu, na hakuna ahadi au bei iliyobuniwa.\n\n" + ukweli.as_prompt(),
        f"Aina: {kazi.get_channel_display()} ({lang})\nKazi: {kazi.title}\n"
        f"Taarifa za kazi: {(kazi.detail or '')[:600]}\n\nRASIMU:\n{kazi.draft}\n\n"
        'Jibu kwa JSON pekee: {"alama": 0-10, "tatizo": "sentensi moja au tupu", '
        '"rasimu": "rasimu iliyoboreshwa kama alama < 7, vinginevyo tupu"}. '
        'Rasimu iliyoboreshwa ibaki na maana ileile na sahihi ileile mwishoni.',
        max_tokens=700, temperature=0.2)
    if not raw:
        return None
    m = re.search(r'\{.*\}', raw, re.S)
    try:
        data = json.loads(m.group(0)) if m else None
    except ValueError:
        data = None
    if not isinstance(data, dict):
        return None
    try:
        score = max(0, min(10, int(data.get('alama', 0))))
    except (TypeError, ValueError):
        return None
    return score, str(data.get('tatizo') or '').strip(), str(data.get('rasimu') or '').strip()


def kagua(kazi, use_ai=True):
    """Kagua rasimu ya kazi, ihifadhi alama na alichoona. Haitupi exception."""
    if not kazi.draft or kazi.channel not in CLIENT_CHANNELS:
        return kazi
    try:
        score, problems, draft = check_rules(kazi)
        if use_ai and kazi.channel in AI_CHANNELS and ai.left() > AI_RESERVE:
            kazi.draft = draft
            review = _ai_review(kazi)
            if review:
                ai_score, issue, better = review
                if ai_score < 7 and better:
                    b_score, b_problems, better = check_rules(kazi, better)
                    if b_score >= score:
                        draft, score = better, b_score
                        problems = b_problems + [
                            f'Mhakiki ameiandika upya ({issue or "lugha na mpangilio"}).']
                    else:
                        score = min(score, ai_score)
                        if issue:
                            problems.append(issue)
                else:
                    score = min(score, ai_score)
                    if issue and ai_score < 9:
                        problems.append(issue)
        kazi.draft = draft
        kazi.ubora = score
        kazi.ukaguzi = (' '.join(problems) or 'Imepita ukaguzi wote.')[:400]
        if kazi.pk:
            kazi.save(update_fields=['draft', 'ubora', 'ukaguzi', 'updated_at'])
    except Exception:
        logger.exception('[mhakiki] kazi #%s', kazi.pk)
    return kazi


# ── Kujifunza kutoka kwako ───────────────────────────────────────

def record_edit(kazi, before, after, maelekezo=''):
    """Hifadhi somo kama ulibadilisha rasimu au ulitoa maelekezo."""
    before, after = (before or '').strip(), (after or '').strip()
    if before == after and not maelekezo:
        return None
    return Somo.objects.create(worker=kazi.worker, kazi=kazi, channel=kazi.channel,
                               kabla=before[:4000], baada=after[:4000],
                               maelekezo=(maelekezo or '')[:400])


def _short(text, n=140):
    text = ' '.join((text or '').split())
    return text if len(text) <= n else text[:n - 1] + '…'


def lessons_prompt(name_or_slug):
    slug = name_or_slug if name_or_slug in TEAM else next(
        (s for s, w in TEAM.items() if w['name'] == name_or_slug), '')
    if not slug:
        return ''
    lines = []
    for somo in Somo.objects.filter(worker=slug)[:LESSONS]:
        if somo.maelekezo:
            lines.append(f'- Mmiliki alielekeza: {_short(somo.maelekezo)}')
        else:
            lines.append(f'- Uliandika: «{_short(somo.kabla)}» → mmiliki akabadilisha kuwa: «{_short(somo.baada)}»')
    if not lines:
        return ''
    return 'MASOMO KUTOKA KWA MMILIKI (fuata mtindo huu kwenye rasimu mpya):\n' + '\n'.join(lines)


def rewrite(kazi, maelekezo):
    """Andika upya rasimu kwa maelekezo yako. Rudisha rasimu mpya au '' ikishindikana."""
    who = member(kazi.worker)
    lang = 'en' if kazi.channel == 'email' else 'sw'
    new = ai.write(
        ai.persona(who['name'], who['role'], lang=lang),
        f"Hii ni rasimu yako:\n{kazi.draft}\n\nMmiliki anasema: \"{maelekezo}\".\n"
        "Iandike upya ukifuata maelekezo yake. Weka salamu na sahihi kama zilivyo. "
        "Rudisha rasimu mpya pekee, bila maelezo mengine.",
        max_tokens=900, temperature=0.3, force=True)
    if not new:
        return ''
    before = kazi.draft
    kazi.draft = new.strip()
    kazi.save(update_fields=['draft', 'updated_at'])
    record_edit(kazi, before, kazi.draft, maelekezo)
    kagua(kazi, use_ai=False)
    return kazi.draft


def quality_counts(qs=None):
    qs = qs if qs is not None else Kazi.objects.all()
    return {'checked': qs.exclude(ubora__isnull=True).count(),
            'weak': qs.filter(ubora__lt=7).count()}
