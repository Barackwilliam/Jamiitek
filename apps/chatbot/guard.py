"""
Ukaguzi wa jibu kabla ya kutumwa — bot isibuni bei wala namba ya simu.

Sheria za prompt ("USIBUNI bei", "USIBUNI namba") zinasaidia, lakini AI
bado inakosea mara chache — na kosa moja la bei linamgharimu mmiliki
(mteja anadai bei aliyoambiwa). Hapa tunakagua kwa hesabu, bila wito wa AI:

  * kila KIASI CHA PESA kwenye jibu (TZS 15,000 / Tsh 15k / shilingi 2,500 /
    15,000/=) lazima kitokane na maarifa ya bot — moja kwa moja, mara idadi
    (3 x 15,000 = 45,000), au jumla ya bei mbili;
  * kila NAMBA YA SIMU (tarakimu 9+) lazima iwe kwenye maarifa ya bot.

Namba ambazo MTEJA ameandika hazihesabiwi kama ukweli: "mliniahidi 1,000"
haiwi bei kwa sababu tu mteja ameisema.
"""
import re

# Kiasi cha pesa: alama ya sarafu kabla au baada ya namba
_CUR = r'(?:tzs|tsh|tshs|sh|shs|shilingi|shillings?|usd|\$)'
_NUM = r'(\d{1,3}(?:[,.\s]\d{3})+|\d+(?:\.\d+)?)\s*(k|elfu|m|milioni|million)?'
MONEY_RE = re.compile(
    rf'(?:{_CUR}\.?\s*{_NUM})|(?:{_NUM}\s*(?:/=|{_CUR}\b))', re.I)
# Namba zenye mkato wa maelfu (15,000) hata bila sarafu — kwa kawaida ni bei
THOUSANDS_RE = re.compile(r'(?<![\d+])(\d{1,3}(?:,\d{3})+)(?![\d,])')
PHONE_RE = re.compile(r'(?<!\d)(\+?\d[\d\s-]{7,16}\d)(?!\d)')

MAX_MULTIPLE = 50


def _to_int(num, unit=''):
    raw = re.sub(r'[,\s]', '', num or '')
    # 15.000 (nukta ya maelfu) dhidi ya 1.5 (desimali)
    if re.fullmatch(r'\d{1,3}(?:\.\d{3})+', raw):
        raw = raw.replace('.', '')
    try:
        value = float(raw)
    except ValueError:
        return None
    unit = (unit or '').lower()
    if unit in ('k', 'elfu'):
        value *= 1000
    elif unit in ('m', 'milioni', 'million'):
        value *= 1_000_000
    return int(round(value))


def amounts(text):
    """Viasi vyote vya pesa kwenye maandishi (set ya int)."""
    found = set()
    for m in MONEY_RE.finditer(text or ''):
        num, unit = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        v = _to_int(num, unit)
        if v:
            found.add(v)
    for m in THOUSANDS_RE.finditer(text or ''):
        v = _to_int(m.group(1))
        if v:
            found.add(v)
    return found


def _digits(s):
    return re.sub(r'\D', '', s or '')


def phones(text):
    out = set()
    for m in PHONE_RE.finditer(text or ''):
        d = _digits(m.group(1))
        if 9 <= len(d) <= 15:
            out.add(d[-9:])        # tarakimu 9 za mwisho: 0750… na +255750… ni moja
    return out


def known_numbers(knowledge_text):
    """Viasi vyote vinavyoruhusiwa — vya maarifa, mara 1..50, na jumla za viwili."""
    base = amounts(knowledge_text)
    # Namba yoyote kwenye maarifa (hata bila sarafu, mfano "Bei: 5000") ni halali
    for m in re.finditer(r'\d{1,3}(?:,\d{3})+|\d{3,}', knowledge_text or ''):
        v = _to_int(m.group(0))
        if v:
            base.add(v)
    allowed = set(base)
    small = sorted(base)[:200]
    for v in small:
        for k in range(2, MAX_MULTIPLE + 1):
            allowed.add(v * k)
    for i, a in enumerate(small):
        for b in small[i:]:
            allowed.add(a + b)
    return allowed


def check(reply, knowledge_text):
    """
    (ok, matatizo) — matatizo ni orodha ya maneno mafupi ya kueleza kilichobuniwa,
    mfano ['bei TZS 12,000', 'namba 0712345678'].
    """
    problems = []
    if not reply:
        return True, problems
    allowed = known_numbers(knowledge_text)
    for v in sorted(amounts(reply)):
        if v < 100:        # "saa 2", "siku 3" n.k. si bei
            continue
        if v not in allowed:
            problems.append(f'bei TZS {v:,}')
    known_phones = phones(knowledge_text)
    for p in sorted(phones(reply)):
        if p not in known_phones:
            problems.append(f'namba ya simu …{p[-4:]}')
    return not problems, problems


CORRECTION = (
    "UKAGUZI: Jibu lako la mwisho lilitaja {items}, ambayo HAIMO kwenye taarifa za "
    "biashara ulizopewa. Andika jibu upya kwa mteja BILA kutaja bei au namba ambayo "
    "haipo kwenye taarifa zako. Kama hujui bei kamili, sema kwa upole kwamba "
    "utathibitisha na mmiliki. Usitaje ukaguzi huu."
)

SAFE_REPLY = {
    # Haiahidi kitendo ("nitamuuliza") — sheria D.13: usiseme kitakachofanyika
    # kama hakuna kitakachofanyika. Swali linahifadhiwa kama KnowledgeGap tu.
    'sw': "Samahani, sina taarifa kamili ya hilo kwa sasa. Mmiliki ndiye anaweza kukuthibitishia.",
    'en': "Sorry, I don't have confirmed details on that right now. The owner can confirm it for you.",
}


_EN_WORDS = {'the', 'is', 'are', 'do', 'you', 'what', 'how', 'much', 'price', 'please',
             'can', 'have', 'want', 'need', 'i', 'my', 'your', 'when', 'where', 'hello', 'hi'}


def reply_language(bot, user_message):
    """'sw' au 'en' kwa jibu salama: lugha ya bot, au ya ujumbe wa mteja (sw+en)."""
    lang = getattr(bot, 'language', 'sw+en')
    if lang in ('sw', 'en'):
        return lang
    words = re.findall(r"[a-z']+", (user_message or '').lower())
    hits = sum(1 for w in words if w in _EN_WORDS)
    return 'en' if words and hits * 4 >= len(words) else 'sw'
