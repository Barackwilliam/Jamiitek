"""
Company profile mpya (brochure ya kurasa 11).

Muundo na maandishi makuu yako kwenye template `docs/profile_brochure.html`.
Hapa ndipo data zinazobadilika zinaandaliwa: vifurushi vya bei, bei za domain,
mawasiliano na QR code. Vifurushi vinahaririwa kwenye admin (CompanyProfile →
Brochure); vikiwa tupu, vilivyo hapa chini vinatumika. Timu (majina na picha)
haionyeshwi tena kwenye profile (agizo la mmiliki, Des 22 2026).
"""
import base64
import io
import re
from functools import lru_cache

from .domain_checker import TLD_PRICES

TEMPLATE_HOSTING_PER_MONTH = 15000
# Bei ya kuanzia ya website kamili (custom) — chanzo KIMOJA cha "websites from …"
WEBSITE_FROM = 450000

DEFAULT_PACKAGES = [
    {'name': 'Template website', 'headline': 'Ready design, live fast', 'price': 180000,
     'note': f'one-time · 1st year hosting free, then TZS {TEMPLATE_HOSTING_PER_MONTH:,}/mo',
     'features': ['Professional ready-made design', 'Your name, photos and prices',
                  'Upgrade to custom any time']},
    {'name': 'Custom website', 'headline': 'Designed for your brand', 'price': WEBSITE_FROM,
     'note': 'one-time payment', 'badge': 'Most chosen',
     'features': ['Unique design, mobile-first', 'English & Kiswahili, SEO-ready',
                  'Dashboard to update content']},
    {'name': 'Custom system', 'headline': 'Built around your work', 'price': 500000,
     'note': 'one-time · 2–6 weeks',
     'features': ['School, loan, stock or booking', 'Dashboards and reports',
                  'Invoices & mobile money']},
    {'name': 'Mobile app', 'headline': 'Android & iOS', 'price': 650000,
     'note': 'one-time payment', 'dark': True,
     'features': ['One app for both stores', 'Connected to your system', 'Push notifications']},
]

# Toleo la Kiswahili la vifurushi (kwa mpangilio uleule wa DEFAULT_PACKAGES)
DEFAULT_PACKAGES_SW = [
    {'name': 'Website ya template', 'headline': 'Muundo tayari, hewani haraka',
     'note': f'mara moja · hosting bure mwaka wa 1, kisha TZS {TEMPLATE_HOSTING_PER_MONTH:,}/mwezi',
     'features': ['Muundo wa kitaalamu ulio tayari', 'Jina lako, picha na bei zako',
                  'Unaweza kupanda kwenda custom wakati wowote']},
    {'name': 'Website kamili', 'headline': 'Imebuniwa kwa ajili ya brand yako',
     'note': 'malipo ya mara moja', 'badge': 'Inayochaguliwa zaidi',
     'features': ['Muundo wa kipekee, unaofaa simu', 'Kiswahili & Kiingereza, tayari kwa SEO',
                  'Dashboard ya kubadilisha maudhui']},
    {'name': 'Mfumo maalum', 'headline': 'Unajengwa kufuata kazi yako',
     'note': 'mara moja · wiki 2–6',
     'features': ['Shule, mikopo, stoo au booking', 'Dashboards na ripoti',
                  'Ankara & malipo ya simu']},
    {'name': 'App ya simu', 'headline': 'Android & iOS',
     'note': 'malipo ya mara moja',
     'features': ['App moja kwa maduka yote mawili', 'Imeunganishwa na mfumo wako', 'Arifa (notifications)']},
]

# Maandishi ya ukurasa (toolbar, kitufe, meta) kwa kila lugha
UI = {
    'en': {'doc': 'Company Profile', 'pages': '11 pages', 'dl': 'Download PDF', 'busy': 'Downloading…',
           'done': 'Downloaded ✓', 'switch': 'Kiswahili', 'switch_url': '?lang=sw',
           'desc': 'Websites, management systems, mobile apps and WhatsApp automation — designed and built in Dar es Salaam, Tanzania.'},
    'sw': {'doc': 'Wasifu wa Kampuni', 'pages': 'kurasa 11', 'dl': 'Pakua PDF', 'busy': 'Inapakua…',
           'done': 'Imepakuliwa ✓', 'switch': 'English', 'switch_url': '?lang=en',
           'desc': 'Websites, mifumo ya usimamizi, apps za simu na huduma za WhatsApp — zimebuniwa na kutengenezwa Dar es Salaam, Tanzania.'},
}

# Mistari ya jedwali la domain: (maandishi, tld inayotoa bei)
DOMAIN_ROWS = [
    ('.co.tz', '.co.tz'), ('.tz', '.tz'), ('.com', '.com'), ('.org · .net', '.org'),
    ('.or.tz · .ac.tz', '.or.tz'), ('.africa', '.africa'),
]


def phone_display(raw):
    """'255750910158' / '+255 750 910 158' / '0750910158' → '+255 750 910 158'."""
    digits = re.sub(r'\D', '', raw or '')
    if digits.startswith('0') and len(digits) == 10:
        digits = '255' + digits[1:]
    if len(digits) == 12 and digits.startswith('255'):
        return f'+{digits[:3]} {digits[3:6]} {digits[6:9]} {digits[9:]}'
    return (raw or '').strip()


def wa_number(raw):
    digits = re.sub(r'\D', '', raw or '')
    if digits.startswith('0') and len(digits) == 10:
        digits = '255' + digits[1:]
    return digits


@lru_cache(maxsize=16)
def qr_data_uri(text):
    """QR kama PNG ya base64 — inabadilika yenyewe namba au website ikibadilika."""
    import qrcode
    qr = qrcode.QRCode(border=0, box_size=10, error_correction=qrcode.constants.ERROR_CORRECT_M)
    qr.add_data(text)
    qr.make()
    buf = io.BytesIO()
    qr.make_image(fill_color='#0B1530', back_color='white').save(buf, format='PNG')
    return 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()


def _sw(d, key):
    """Thamani ya Kiswahili (key_sw) ikiwepo, la sivyo ya Kiingereza."""
    return d.get(f'{key}_sw') or d.get(key)


def _packages(profile, lang='en'):
    custom = [p for p in (profile.packages or []) if isinstance(p, dict) and p.get('name')]
    rows = custom or DEFAULT_PACKAGES
    if lang == 'sw':
        if custom:
            rows = [{**p, **{k: _sw(p, k) for k in ('name', 'headline', 'note', 'badge', 'features')}} for p in custom]
        else:
            rows = [{**p, **sw} for p, sw in zip(DEFAULT_PACKAGES, DEFAULT_PACKAGES_SW)]
    out = []
    for p in rows:
        try:
            price = f"{int(p.get('price') or 0):,}"
        except (TypeError, ValueError):
            price = str(p.get('price') or '')
        style = 'on' if p.get('badge') else ('dk' if p.get('dark') else '')
        out.append({**p, 'price_display': price, 'style': style,
                    'features': list(p.get('features') or [])})
    return out


def _domains():
    return [{'label': label, 'price_display': f'{TLD_PRICES[tld]:,}'}
            for label, tld in DOMAIN_ROWS if tld in TLD_PRICES]


def brochure_context(profile, lang='en'):
    import json
    lang = 'sw' if lang == 'sw' else 'en'
    period = (profile.period or '2025 — 2026').replace(' — ', '–').replace(' - ', '–')
    website = (profile.website or 'www.jamiitek.com').strip()
    site_url = website if website.startswith('http') else f'https://{website}'
    wa = wa_number(profile.phone)
    return {
        'profile': profile,
        'period': period,
        'period_long': period.replace('–', ' — '),
        'phone_display': phone_display(profile.phone) or profile.phone,
        'lang': lang,
        'ui': UI[lang],
        'ui_js': json.dumps({k: UI[lang][k] for k in ('dl', 'busy', 'done')}),
        'pages_template': f'docs/brochure_pages_{lang}.html',
        'packages': _packages(profile, lang),
        'domains': _domains(),
        'template_hosting': f'{TEMPLATE_HOSTING_PER_MONTH:,}',
        'qr_whatsapp': qr_data_uri(f'https://wa.me/{wa}') if wa else '',
        'qr_website': qr_data_uri(site_url),
    }
