"""
SEO ya makala za blog: lugha ya makala na FAQ schema.

- `post_language(body)`: 'sw' kwa makala ya Kiswahili, vinginevyo 'en'. Kiolezo
  kilikuwa kinasema "inLanguage": "en" kwa makala zote, hata za Kiswahili.
- `faq_pairs(body)`: maswali na majibu kutoka sehemu ya FAQ ya makala (h2 yenye
  "Maswali" au "FAQ", kisha kila h3 = swali na aya zinazofuata = jibu), kwa ajili
  ya JSON-LD ya FAQPage. Hakuna sehemu hiyo → orodha tupu (hakuna schema).

Ni Python tupu (bila Django) ili ijaribiwe kwa urahisi.
"""
import html
import re

_TAG = re.compile(r'<[^>]+>')
_WORD = re.compile(r"[a-zA-Z']+")
_SPACE_PUNCT = re.compile(r'\s+([.,;:!?])')

# Maneno ya Kiswahili yanayojirudia sana na hayapo kwenye Kiingereza
_SW_WORDS = {
    'na', 'ya', 'kwa', 'ni', 'wa', 'za', 'la', 'kama', 'hii', 'hiyo', 'kwenye', 'yako',
    'yangu', 'simu', 'au', 'lakini', 'kuwa', 'hata', 'sana', 'pia', 'bila', 'kila',
    'wewe', 'mimi', 'sisi', 'ili', 'kwamba', 'hapa', 'baada', 'kabla', 'jinsi',
}

_FAQ_HEADING = re.compile(r'maswali|faq', re.IGNORECASE)
_BLOCK = re.compile(r'<(h2|h3|p|ul|ol)\b[^>]*>(.*?)</\1>', re.IGNORECASE | re.DOTALL)


def _text(fragment):
    """HTML → maandishi safi (bila tags, nafasi moja)."""
    text = ' '.join(html.unescape(_TAG.sub(' ', fragment or '')).split())
    return _SPACE_PUNCT.sub(r'\1', text)


def post_language(body):
    words = [w.lower() for w in _WORD.findall(_text(body))]
    if len(words) < 30:
        return 'en'
    hits = sum(1 for w in words if w in _SW_WORDS)
    return 'sw' if hits / len(words) >= 0.08 else 'en'


def faq_pairs(body, limit=12):
    """[(swali, jibu), ...] kutoka sehemu ya FAQ ya makala."""
    pairs, in_faq, question, answer = [], False, None, []

    def close():
        if question and answer:
            pairs.append((question, ' '.join(answer)))

    for m in _BLOCK.finditer(body or ''):
        tag, inner = m.group(1).lower(), m.group(2)
        if tag == 'h2':
            if in_faq:
                break
            in_faq = bool(_FAQ_HEADING.search(_text(inner)))
            continue
        if not in_faq:
            continue
        if tag == 'h3':
            close()
            question, answer = _text(inner), []
        elif question:
            answer.append(_text(inner))
    if in_faq:
        close()
    return pairs[:limit]
