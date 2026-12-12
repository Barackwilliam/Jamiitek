from django import template

register = template.Library()

@register.filter
def startswith(value, arg):
    return str(value).startswith(arg)


# apps/templatetags/custom_filters.py
from django import template
import re
import json
import ast



@register.filter
def clean_display(value):
    if isinstance(value, str):
        try:
            # Try to parse JSON if value looks like JSON
            parsed = json.loads(value)
            if isinstance(parsed, (list, dict)):
                return format_parsed_data(parsed)
        except (json.JSONDecodeError, ValueError):
            pass
        
        # Try to parse Python literals
        try:
            parsed = ast.literal_eval(value)
            if isinstance(parsed, (list, dict, tuple)):
                return format_parsed_data(parsed)
        except (ValueError, SyntaxError):
            pass
        
        # Clean regular strings
        return clean_string(value)
    elif isinstance(value, (list, dict, tuple)):
        return format_parsed_data(value)
    return str(value)

def format_parsed_data(data):
    if isinstance(data, dict):
        return ', '.join(f"{k}: {clean_string(str(v))}" for k, v in data.items())
    elif isinstance(data, (list, tuple)):
        return ', '.join(clean_string(str(item)) for item in data)
    return clean_string(str(data))

def clean_string(s):
    # Remove JSON artifacts and money symbols
    s = re.sub(r'[\{\}\[\]"]', '', s)
    s = re.sub(r'(TZS|USD|\$)\s*\d+[\d,]*\.?\d*', '', s)
    s = re.sub(r'\d+[\d,]*\.?\d*\s*(TZS|USD|\$)', '', s)
    return s.strip()

@register.filter
def calculate_total(requirements):
    total = 0.0
    for value in requirements.values():
        if isinstance(value, (list, tuple)):
            for item in value:
                total += extract_money(item)
        else:
            total += extract_money(value)
    return total

def extract_money(value):
    if isinstance(value, (int, float)):
        return float(value)
    
    str_value = str(value)
    # Find all money values in the string
    matches = re.findall(r'(\d[\d,]*\.?\d*)', str_value)
    if matches:
        return sum(float(match.replace(',', '')) for match in matches)
    return 0.0






@register.filter
def split_first(value, delimiter='|'):
    """Split string and return first part"""
    return value.split(delimiter)[0].strip()

@register.filter
def split_last(value, delimiter='|'):
    """Split string and return last part"""
    return value.split(delimiter)[-1].strip()

@register.filter
def has_delimiter(value, delimiter='|'):
    """Check if string contains delimiter"""
    return delimiter in value

@register.filter
def tojson(value):
    """Convert value to JSON string for use in JavaScript"""
    import json
    return json.dumps(value)


@register.filter
def thousands(value):
    """Weka comma kama separator ya maelfu: 500000 -> 500,000"""
    try:
        num = float(value)
        if num == int(num):
            return f'{int(num):,}'
        return f'{num:,.2f}'
    except (ValueError, TypeError):
        return value


@register.filter
def clean_signatures(html):
    """
    Ondoa signature lines (____ ) na sehemu za saini zilizoandikwa na AI
    ndani ya body ya mkataba. App ina signature block yake ya kitaalamu,
    kwa hiyo hizi ni marudio. Inafanya kazi kwa mikataba ya zamani pia.
    """
    try:
        from apps.contract_ai import strip_signature_lines
        return strip_signature_lines(html or '')
    except Exception:
        return html




def _parse_option(value):
    """Rudisha (jina, bei_int, daraja). Daraja ni 'A' kama halijawekwa."""
    parts = [p.strip() for p in str(value).split('|')]
 
    if len(parts) >= 3 and parts[-1].upper() in ('A', 'B', 'C'):
        tier = parts[-1].upper()
        price_part = parts[-2]
        name = '|'.join(parts[:-2]).strip()
    elif len(parts) >= 2:
        tier = 'A'
        price_part = parts[-1]
        name = '|'.join(parts[:-1]).strip()
    else:
        return parts[0], 0, 'A'
 
    digits = ''.join(ch for ch in price_part if ch.isdigit())
    price = int(digits) if digits else 0
    return name, price, tier
 
 
@register.filter
def option_name(value):
    """'SEO Setup | 150000 | B' -> 'SEO Setup'"""
    return _parse_option(value)[0]
 
 
@register.filter
def option_price(value):
    """'SEO Setup | 150000 | B' -> '150,000' (tupu kama bei ni 0)"""
    price = _parse_option(value)[1]
    return f'{price:,}' if price else ''
 
 
@register.filter
def option_tier(value):
    """'SEO Setup | 150000 | B' -> 'B'"""
    return _parse_option(value)[2]
 
 
@register.filter
def option_has_price(value):
    """True kama kipengele kina bei kubwa kuliko sifuri."""
    return _parse_option(value)[1] > 0


@register.filter
def split_first_sentence(value):
    """Gawa maelezo: sentensi ya kwanza (kichwa) na yaliyobaki (maelezo madogo).

    Inatumika kwenye invoice ili safu ndefu ya maelezo isionekane kama ukuta
    wa maandishi ya ukubwa mmoja.
    """
    text = (value or '').strip()
    for sep in ('. ', '.\n'):
        i = text.find(sep)
        if 0 < i < 120:
            return [text[:i + 1].strip(), text[i + len(sep):].strip()]
    return [text, '']


# ── Msaada wa lugha mbili kwa nyaraka (invoice, risiti, mikataba) ─────────

SW_MONTHS = ['Januari', 'Februari', 'Machi', 'Aprili', 'Mei', 'Juni',
             'Julai', 'Agosti', 'Septemba', 'Oktoba', 'Novemba', 'Desemba']


@register.filter
def localdate(value, lang='en'):
    """Tarehe kwa lugha sahihi.

    Django inatumia locale ya mfumo (en-us), kwa hiyo `date:'F j, Y'`
    ilikuwa inatoa 'August 13, 2026' hata kwenye ukurasa wa Kiswahili.
    """
    if not value:
        return '—'
    if lang == 'sw':
        return '%d %s %d' % (value.day, SW_MONTHS[value.month - 1], value.year)
    return '%s %d, %d' % (value.strftime('%B'), value.day, value.year)


@register.filter
def bilingual(value, lang='en'):
    """Chagua upande sahihi wa maandishi yenye lugha mbili.

    Andika uwanja mmoja kama:  English text | Maandishi ya Kiswahili
    Kama hakuna '|', maandishi yale yale yanarudishwa kwa lugha zote.
    """
    text = (value or '').strip()
    if '|' not in text:
        return text
    en, _, sw = text.partition('|')
    chosen = sw if lang == 'sw' else en
    return chosen.strip() or text


DOCTYPE_SW = {
    'standard':  'ANKARA',
    'proforma':  'ANKARA YA AWALI',
    'deposit':   'MALIPO YA AWALI',
    'balance':   'MALIPO YA MWISHO',
    'recurring': 'ANKARA YA KILA MWEZI',
    'credit':    'NOTI YA MKOPO',
}


@register.filter
def doctype_label(invoice_type, lang='en'):
    if lang == 'sw':
        return DOCTYPE_SW.get(invoice_type, 'ANKARA')
    return ''


@register.filter
def per_month(value):
    """Ada ya mwaka -> ya mwezi: 180000 -> 15000 (hosting inalipwa kwa mwaka, bei inatajwa kwa mwezi)."""
    try:
        return int(value) // 12
    except (ValueError, TypeError):
        return 0
