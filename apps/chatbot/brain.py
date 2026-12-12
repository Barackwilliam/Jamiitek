"""
Ubongo wa JamiiBot — maarifa yanayohusika na swali, bidhaa, oda za mteja na muda.

TATIZO

`build_system_prompt` ilikuwa inaingiza FAQ ZOTE na huduma ZOTE kwenye kila
ujumbe. Bot yenye FAQ 150 ilituma maelfu ya tokens kwa swali la "mnafungua
saa ngapi?". Groq ya bure ina tokens 6,000 kwa dakika kwa AKAUNTI NZIMA
(angalia ratelimit.py), kwa hiyo mteja mmoja mwenye maarifa mengi alikuwa
ananyamazisha bot za wateja wengine. Na AI inayosoma kurasa kumi kutafuta
mstari mmoja inakosea zaidi kuliko inayopewa mistari mitatu sahihi.

Pia AI haikujua BIDHAA za duka (Product) wala ODA za mteja (Order). Mteja
akiuliza "mna viatu size 42?" au "oda yangu imefika wapi?", sheria ya
"usibuni" ilimfanya ajibu "sina taarifa" — wakati jibu lilikuwa kwenye
database yetu.

SULUHISHO

  1. Kila FAQ, huduma na bidhaa ni "kipande". Tunapima kila kipande dhidi ya
     swali (BM25 ndogo, bila maktaba mpya) na kuchukua vinavyohusika tu.
  2. Maarifa yakiwa machache (chini ya SMALL_KB_CHARS), tunatuma yote kama
     zamani — bot ndogo hazibadiliki hata kidogo.
  3. Swali fupi la kufuatilia ("na bei yake?") linapimwa pamoja na ujumbe
     uliotangulia wa mteja, ili "yake" ijulikane.
  4. Oda za mteja huyu na muda wa sasa (EAT) zinaongezwa kama ukweli.

HAKUNA AI hapa: ni hesabu tu, kwa hiyo haiongezi gharama wala uchelewesho.
"""
import math
import re
import unicodedata
from collections import Counter
from datetime import timedelta

from django.utils import timezone

# Maarifa yote yakiwa chini ya hii (herufi), tunatuma yote — kama zamani.
SMALL_KB_CHARS = 3500
# Bajeti ya maarifa yaliyochaguliwa (herufi ~ tokens x 4).
BUDGET_CHARS = 3000
MAX_ITEMS = 12
# Bidhaa: orodha fupi ya majina (bila maelezo) inasaidia "mnauza nini?"
CATALOG_NAMES_MAX = 40

# Maneno ya kawaida mno kupima chochote — Kiswahili na Kiingereza
STOPWORDS = set("""
na ya wa za la kwa ni si au pia kama hii hiyo huyo hizi hizo ile ule yule hapa huko
mimi wewe yeye sisi nyinyi wao changu chako chake yangu yako yake yetu yenu yao
je nini gani lini wapi vipi kwa nini sana tu tena bado kuna ipo yupo zipo kuwa
habari mambo samahani asante tafadhali naomba nataka ninataka ningependa nahitaji
naweza unaweza mnaweza mna una ana tuna wana hamna sina huna hana hakuna
the a an and or of to in on for is are was were be been do does did can could
you your i me my we our they them it its this that these those with what which
how when where who why please hi hello thanks want need would like have has
""".split())


def _fold(text):
    """Herufi ndogo, bila alama za lafudhi (é -> e)."""
    text = unicodedata.normalize('NFKD', (text or '').lower())
    return ''.join(c for c in text if not unicodedata.combining(c))


def tokens(text):
    """Maneno ya maana. Kila neno linapata pia 'mzizi' (herufi 5 za kwanza) —
    Kiswahili kina viambishi vingi: "website" / "websites", "bei" / "bei,",
    "kununua" / "kununulia" zinakutana kwenye mzizi."""
    out = []
    for w in re.findall(r'[a-z0-9]+', _fold(text)):
        if len(w) < 2 or w in STOPWORDS:
            continue
        out.append(w)
        if len(w) > 5 and not w.isdigit():
            out.append(w[:5] + '~')
    return out


class Piece:
    __slots__ = ('kind', 'text', 'toks', 'always')

    def __init__(self, kind, text, always=False):
        self.kind = kind
        self.text = text
        self.toks = Counter(tokens(text))
        self.always = always


def _bm25(pieces, query, k1=1.4, b=0.75):
    """Alama ya kila kipande dhidi ya swali (BM25 ya kawaida)."""
    q = [t for t in set(tokens(query))]
    if not q or not pieces:
        return [0.0] * len(pieces)
    n = len(pieces)
    avg = sum(sum(p.toks.values()) for p in pieces) / n or 1.0
    df = Counter()
    for p in pieces:
        for t in q:
            if p.toks.get(t):
                df[t] += 1
    scores = []
    for p in pieces:
        length = sum(p.toks.values()) or 1
        s = 0.0
        for t in q:
            tf = p.toks.get(t, 0)
            if not tf:
                continue
            idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
            s += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * length / avg))
        scores.append(s)
    return scores


def money(n):
    return f"TZS {int(n):,}"


# ── Vipande vya maarifa ──────────────────────────────────────────

def _service_text(svc):
    t = f"- {svc.name}: {svc.description}"
    if svc.price:
        t += f" (Bei: {svc.price})"
    if svc.keywords:
        t += f" [maneno: {svc.keywords}]"
    return t


def _faq_text(faq):
    return f"Q: {faq.question}\nA: {faq.answer}"


def _product_text(p):
    t = f"- {p.name}: {money(p.price)}"
    t += " — ipo (in stock)" if p.in_stock else " — IMEISHA (sold out)"
    if p.category:
        t += f" · kundi: {p.category}"
    if p.description:
        t += f" · {p.description}"
    return t


def knowledge_pieces(bot):
    services = [Piece('service', _service_text(s)) for s in bot.services.filter(is_active=True)]
    faqs = [Piece('faq', _faq_text(f)) for f in bot.faqs.filter(is_active=True)]
    products = [Piece('product', _product_text(p)) for p in bot.products.filter(is_active=True)]
    return services, faqs, products


def document_pieces(bot):
    """Vipande vya nyaraka (tovuti, PDF...) — kila kimoja kinabeba jina la chanzo chake."""
    from .documents import chunks, body_of
    out = []
    for title, content in bot.documents.filter(is_active=True).values_list('title', 'content'):
        for part in chunks(body_of(content)):
            out.append(Piece('doc', f"[{title}]\n{part}"))
    return out


def _choose(bot, question='', context=''):
    """(vipande vilivyochaguliwa, alama zake, selected?, products) — moyo wa `select`."""
    services, faqs, products = knowledge_pieces(bot)
    docs = document_pieces(bot)
    every = services + faqs + products + docs
    total = sum(len(p.text) for p in every)
    scores = [0.0] * len(every)

    if not question or total <= SMALL_KB_CHARS:
        chosen_idx = list(range(len(every)))
        selected = False
    else:
        # Swali la sasa lina uzito mara mbili ya ujumbe uliotangulia
        query = f"{question} {question} {context}".strip()
        scores = _bm25(every, query)
        ranked = sorted(zip(scores, range(len(every))), key=lambda x: (-x[0], x[1]))
        chosen_idx, used = [], 0
        for score, i in ranked:
            if score <= 0 or len(chosen_idx) >= MAX_ITEMS:
                break
            size = len(every[i].text)
            if used + size > BUDGET_CHARS and chosen_idx:
                continue
            chosen_idx.append(i)
            used += size
        # Hakuna kinacholingana (salamu, swali la jumla): huduma zinaeleza biashara
        if not chosen_idx:
            for i, p in enumerate(every):
                if p.kind == 'service' and used + len(p.text) <= BUDGET_CHARS:
                    chosen_idx.append(i)
                    used += len(p.text)
        selected = True
    chosen_idx = sorted(chosen_idx)
    return [every[i] for i in chosen_idx], [scores[i] for i in chosen_idx], selected, products


def select(bot, question='', context=''):
    """
    (services_text, faqs_text, products_text, docs_text, selected) — maandishi ya kuingiza
    kwenye prompt. `selected` ni False kama maarifa yote yametumwa.
    """
    chosen, _scores, selected, products = _choose(bot, question, context)

    def join(kind, sep):
        return sep.join(p.text for p in chosen if p.kind == kind)

    services_text = join('service', '\n')
    faqs_text = join('faq', '\n\n')
    products_text = join('product', '\n')
    docs_text = join('doc', '\n\n')

    # Bot ikichagua: mpe pia majina ya bidhaa zote (si maelezo), ili ijue
    # kwamba bidhaa ipo hata kama si miongoni mwa zilizochaguliwa.
    if selected and products:
        names = [p.name for p in bot.products.filter(is_active=True)[:CATALOG_NAMES_MAX]]
        if names:
            products_text = (products_text + '\n' if products_text else '') + \
                f"(Bidhaa zote tulizonazo: {', '.join(names)})"
    return services_text, faqs_text, products_text, docs_text, selected


def explain(bot, question):
    """
    Kwa dashibodi ("Jaribu swali"): taarifa zipi zingeingia kwenye bot kwa swali hili.
    Inarudisha dict: question, selected, items [(aina, maandishi, alama)], docs_used, total.
    Haiiti AI — ni bure na ya papo hapo.
    """
    chosen, scores, selected, _p = _choose(bot, question)
    labels = {'service': 'Service', 'faq': 'FAQ', 'product': 'Product', 'doc': 'Website / file'}
    items = [(labels.get(p.kind, p.kind), p.text, round(sc, 2)) for p, sc in zip(chosen, scores)]
    if selected:
        items.sort(key=lambda x: -x[2])
    return {'question': question, 'selected': selected, 'items': items,
            'docs_used': sum(1 for p in chosen if p.kind == 'doc')}


def all_knowledge_text(bot):
    """Maarifa YOTE ya bot (kwa ukaguzi wa namba — guard.py)."""
    services, faqs, products = knowledge_pieces(bot)
    parts = [p.text for p in services + faqs + products]
    parts += list(bot.documents.filter(is_active=True).values_list('content', flat=True))
    parts += [bot.description or '', bot.custom_rules or '', bot.whatsapp_number or '',
              bot.payment_instructions or '', bot.greeting_msg or '', bot.fallback_msg or '',
              bot.human_handoff_msg or '']
    for m in (bot.payment_methods or []):
        if isinstance(m, dict):
            parts.append(' '.join(str(v) for v in m.values()))
    return '\n'.join(parts)


# ── Muda ─────────────────────────────────────────────────────────

SIKU = ['Jumatatu', 'Jumanne', 'Jumatano', 'Alhamisi', 'Ijumaa', 'Jumamosi', 'Jumapili']


def now_text(now=None):
    """'Jumamosi, 12/12/2026, saa 09:30 (Saturday)' — saa za Afrika Mashariki."""
    now = timezone.localtime(now or timezone.now())
    return (f"{SIKU[now.weekday()]}, {now:%d/%m/%Y}, saa {now:%H:%M} "
            f"({now:%A}) — saa za Afrika Mashariki (EAT)")


# ── Oda za mteja ─────────────────────────────────────────────────

ORDER_STATUS = {
    'new':          'imepokelewa, inasubiri malipo',
    'payment_sent': 'mteja amesema amelipa — mmiliki anathibitisha',
    'paid':         'imelipwa, inaandaliwa/kupelekwa',
    'delivered':    'imekamilika (imefikishwa)',
    'cancelled':    'imeghairiwa',
}
ORDER_DAYS = 60


def orders_text(conversation):
    """Oda za mteja huyu (siku 60, 3 za mwisho), au '' — ukweli kutoka database."""
    try:
        from .models import Order
        since = timezone.now() - timedelta(days=ORDER_DAYS)
        orders = list(Order.objects.filter(conversation=conversation, created_at__gte=since)
                      .order_by('-created_at')[:3])
    except Exception:
        return ''
    if not orders:
        return ''
    lines = []
    for o in orders:
        items = ', '.join(f"{i.get('qty', 1)} x {i.get('name', '')}" for i in (o.items or []))
        when = timezone.localtime(o.created_at).strftime('%d/%m/%Y')
        lines.append(f"- Oda #{o.code} ({when}): {items} — jumla {money(o.total)} — "
                     f"hali: {ORDER_STATUS.get(o.status, o.status)}"
                     + (f" — kuletwa: {o.delivery}" if o.delivery else ''))
    return '\n'.join(lines)
