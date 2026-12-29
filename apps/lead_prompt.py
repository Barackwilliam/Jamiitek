"""Prompt ya kuandaa tovuti ya mfano ya lead nje ya mfumo (Des 27 2026).

Mmiliki: "ijenge na boresha zaidi hiyo prompt ili nipate powerful website ambayo
hakuna hata mtu mmoja atakaepuuza". Prompt inakaa kwenye `LeadPrompt` (inahaririwa
Manage → Wateja → Templates); kitufe "Nakili prompt ya biashara hii" kwenye kila
lead kinaiunganisha na taarifa za biashara hiyo, kisha mmiliki anaibandika kwenye
Claude na kupakia zip anayopata kwa "Pakia code ya biashara hii".
"""
from pathlib import Path

from . import lead_site_styles

DEFAULT_PATH = Path(__file__).with_name('lead_prompt_default.md')
MAX_CHARS = 30000


def default_text():
    return DEFAULT_PATH.read_text(encoding='utf-8')


def current_text():
    from .models import LeadPrompt
    row = LeadPrompt.objects.order_by('pk').first()
    return (row.text if row and row.text.strip() else default_text())


def _map_link(lead):
    if lead.get('map_link'):
        return lead['map_link']
    lat, lon = lead.get('latitude'), lead.get('longitude')
    if lat is not None and lon is not None:
        return f'https://www.google.com/maps/search/?api=1&query={lat},{lon}'
    return ''


def _wa(number):
    digits = ''.join(ch for ch in str(number or '') if ch.isdigit())
    if digits.startswith('0') and len(digits) == 10:
        digits = '255' + digits[1:]
    return digits


def _photos(lead):
    """Picha za biashara kutoka tovuti yao (scan, mmiliki Des 28 2026). http(s) tu."""
    out = []
    for u in lead.get('photos') or []:
        u = str(u).strip()
        if u.startswith(('https://', 'http://')) and not any(c.isspace() for c in u) and len(u) < 600:
            out.append(u)
    return out[:12]


def business_block(lead):
    """Taarifa tunazozijua tu, moja kwa mstari. Kisichojulikana hakiandikwi."""
    rows = [
        ('Business name', lead.get('business_name')),
        ('Category', (lead.get('category') or '').replace('_', ' ')),
        ('City / area', lead.get('city')),
        ('Address', lead.get('address')),
        ('Phone', lead.get('phone')),
        ('WhatsApp (international, digits only)', _wa(lead.get('whatsapp') or lead.get('phone'))),
        ('Email', lead.get('email')),
        ('Map link', _map_link(lead)),
        ('Current website', lead.get('website') or 'None - this business has no website yet'),
    ]
    lines = [f'- {k}: {v}' for k, v in rows if v]
    audit = lead.get('audit') or {}
    findings = [f.get('title') for f in (audit.get('findings') or []) if f.get('title')][:8]
    out = ['## BUSINESS DATA (the only facts you may state)', '', *lines]
    if lead.get('website') and audit.get('ok') and findings:
        out += ['', f"Problems JamiiTek found on their current website "
                     f"(score {audit.get('overall')}/100). The new site must fix all of them:",
                *[f'- {t}' for t in findings]]
    photos = _photos(lead)
    if photos:
        out += ['', "Photos from the business's own website (real photos of this business). "
                     "Use these first, above all in the hero and the gallery, and add stock "
                     "photos only where none of these fit. They may be small or oddly cropped, "
                     "so frame them with object-fit: cover:",
                *[f'- {u}' for u in photos]]
    out += ['', 'Anything not listed above is unknown. Do not invent it.']
    return '\n'.join(out)


def for_lead(lead, style_key=''):
    """Prompt ya mmiliki (au ya JamiiTek) + mtindo wa biashara hii + taarifa zake.

    Mtindo unakaa kati ya prompt na data (Des 29 2026), kwa hiyo maneno ya mmiliki
    kwenye kisanduku cha prompt hayaguswi; mtindo unashinda pale tu prompt
    inapoeleza muundo uliofungwa (hero, menyu, kurasa)."""
    return (current_text().rstrip() + '\n\n---\n\n' + lead_site_styles.direction_block(lead, style_key)
            + '\n\n---\n\n' + business_block(lead) + '\n')
