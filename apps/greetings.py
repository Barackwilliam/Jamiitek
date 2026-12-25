"""
Salamu za sikukuu kwa email (Kiingereza) kwa kila mtu aliyejisajili JamiiTek.

    python manage.py holiday_greetings          # andaa salamu zinazokaribia + tuma kundi moja
    python manage.py holiday_greetings --dry    # onyesha tu: wapokeaji kwa chanzo, salamu zilizopo

Mtiririko (kila dakika 15 kupitia apps/daily_tasks.py):
  1. `prepare()`: kwa kila sikukuu ndani ya siku 3 (apps/holidays.py) inatengeneza HolidayGreeting yenye
     maandishi (AI ikiwa kuna muda, la sivyo maandishi yaliyoandikwa hapa `WRITTEN`). Hali ya `review`
     (default) = mmiliki anaarifiwa na salamu inasubiri "Kubali"; `auto` = inakubaliwa yenyewe siku ikifika.
  2. `send_batch()`: salamu iliyokubaliwa na ambayo siku yake imefika inatumwa kwa makundi (`batch_size`),
     ndani ya kikomo cha siku (`daily_cap`, na Brevo ya bure: 300 jumla kwa siku pamoja na barua za kazi).
     Kila mtu anapata salamu moja tu (GreetingDelivery ni ya kipekee kwa salamu + email).

Wapokeaji (`recipients()`): akaunti za watumiaji zilizo hai, Clients, wateja wa JamiiBot walio hai na
wanaojiandikisha newsletter walio hai. Wanaondolewa: waliojiondoa (GreetingOptOut), anwani ambazo Brevo
ilizirudisha/zilizuia/ziliripotiwa spam, anwani za JamiiTek yenyewe na staff. Kila barua ina link ya
kujiondoa + header ya List-Unsubscribe (Gmail/Outlook zinaonyesha kitufe cha "Unsubscribe").
"""
import json
import logging
import re
import threading
import time
from datetime import timedelta

from django.conf import settings
from django.core import signing
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.template.loader import render_to_string
from django.utils import timezone

from . import holidays

logger = logging.getLogger('jamiitek.greetings')

PREPARE_DAYS = 3          # salamu inaandaliwa siku 3 kabla (mmiliki apate muda wa kuikagua)
GRACE_DAYS = 2            # kikomo cha siku kikifika, iliyobaki inatumwa hadi siku 2 baada ya sikukuu
SEND_FROM_HOUR = 6        # saa za EAT ambazo ratiba inaruhusiwa kutuma (6:00 - 21:59)
SEND_UNTIL_HOUR = 22
BREVO_DAILY = 300         # mpango wa bure wa Brevo
BREVO_RESERVE = 60        # barua za kazi (ankara, risiti, password) zisikose nafasi
PAUSE_BETWEEN = 0.4       # sekunde kati ya barua mbili (kutokuibana Brevo)
SALT = 'jamiitek.greetings.unsubscribe'

_lock = threading.Lock()


# ── Muonekano wa kila sikukuu ─────────────────────────────────────────

THEMES = {
    'christmas':   {'emoji': '🎄', 'top': '#0B1530', 'mid': '#1B3FD1', 'end': '#2E5BFF', 'accent': '#FF6B2C',
                    'soft': '#FFF4EC', 'stars': '❄ ✦ ❄ ✧ ❄ ✦ ❄', 'label': "Season's Greetings"},
    'boxing-day':  {'emoji': '🎁', 'top': '#0B1530', 'mid': '#1B3FD1', 'end': '#2E5BFF', 'accent': '#FF6B2C',
                    'soft': '#FFF4EC', 'stars': '✦ ✧ ✦ ✧ ✦', 'label': "Season's Greetings"},
    'new-year':    {'emoji': '🎆', 'top': '#14082E', 'mid': '#3B1E8A', 'end': '#2E5BFF', 'accent': '#FFB020',
                    'soft': '#FFF8E6', 'stars': '✦ ✧ ✨ ✧ ✦ ✧ ✨', 'label': 'Happy New Year'},
    'easter':      {'emoji': '🌅', 'top': '#2A1240', 'mid': '#7A3FB8', 'end': '#F28C38', 'accent': '#F28C38',
                    'soft': '#FFF3E8', 'stars': '✧ ✦ ✧ ✦ ✧', 'label': 'Easter Greetings'},
    'muslim':      {'emoji': '🌙', 'top': '#062A26', 'mid': '#0B5D4F', 'end': '#14897A', 'accent': '#E9B949',
                    'soft': '#FBF6E6', 'stars': '✦ ☆ ✧ ☆ ✦ ☆ ✧', 'label': 'Eid Mubarak'},
    'maulid':      {'emoji': '🕌', 'top': '#062A26', 'mid': '#0B5D4F', 'end': '#14897A', 'accent': '#E9B949',
                    'soft': '#FBF6E6', 'stars': '✦ ☆ ✧ ☆ ✦', 'label': 'Maulid Greetings'},
    'national':    {'emoji': '🇹🇿', 'top': '#0B1530', 'mid': '#1B3FD1', 'end': '#1EB53A', 'accent': '#FCD116',
                    'soft': '#F1FAF0', 'stars': '★ ✦ ★ ✦ ★', 'label': 'Celebrating Tanzania'},
    'nane-nane':   {'emoji': '🌾', 'top': '#10301A', 'mid': '#1E7A3C', 'end': '#5BAF3E', 'accent': '#F2B233',
                    'soft': '#F6FBEF', 'stars': '✦ ✧ ✦ ✧ ✦', 'label': "Farmers' Day"},
    'workers-day': {'emoji': '🛠️', 'top': '#0B1530', 'mid': '#1B3FD1', 'end': '#2E5BFF', 'accent': '#FF6B2C',
                    'soft': '#FFF4EC', 'stars': '✦ ✧ ✦ ✧ ✦', 'label': "Workers' Day"},
}


def theme_for(key, kind):
    if key in THEMES:
        return THEMES[key]
    if key in ('eid-al-fitr', 'eid-al-adha'):
        return THEMES['muslim']
    if key in ('good-friday', 'easter-monday'):
        return THEMES['easter']
    return THEMES['national'] if kind == 'national' else THEMES['christmas']


# ── Maandishi yaliyoandikwa (yanatumika AI ikikosekana au siku ikiwa karibu mno) ──

WRITTEN = {
    'christmas': {
        'subject': 'Merry Christmas from all of us at JamiiTek 🎄',
        'preheader': 'Thank you for being part of our journey this year. Wishing you joy, peace and rest.',
        'headline': 'Merry Christmas',
        'subline': 'and a joyful, blessed New Year {next_year}',
        'body': ("As {year} comes to a close, we want to pause and simply say thank you. Every website we built, "
                 "every chatbot we launched and every question you sent our way helped JamiiTek grow, and we are "
                 "truly grateful you are part of it.\n\n"
                 "May this Christmas fill your home with warmth, laughter and the people you love most. Take time "
                 "to rest, celebrate and recharge. You have earned it.\n\n"
                 "We look forward to building even greater things together in {next_year}."),
        'wish': 'May the peace, love and joy of Christmas stay with you and your family throughout the new year.',
    },
    'boxing-day': {
        'subject': 'Happy Boxing Day from JamiiTek 🎁',
        'preheader': 'Enjoy the holiday with the people who matter most.',
        'headline': 'Happy Boxing Day',
        'subline': 'Rest, share and celebrate',
        'body': ("We hope Christmas was full of joy for you and your family. Today is another day to rest, share "
                 "a meal and enjoy the people around you.\n\nThank you for being with JamiiTek this year."),
        'wish': 'May the spirit of giving stay with you all year long.',
    },
    'new-year': {
        'subject': 'Happy New Year {year} from JamiiTek ✨',
        'preheader': 'A fresh year, new goals and new opportunities. We are cheering for you.',
        'headline': 'Happy New Year',
        'subline': 'Welcome to {year}',
        'body': ("A brand new year has begun, full of fresh pages and new possibilities. Thank you for trusting "
                 "JamiiTek and for being part of our story in {last_year}.\n\n"
                 "Whatever you are planning this year, a new business, a bigger dream or simply more time with the "
                 "people you love, we wish you the courage to start and the strength to finish.\n\n"
                 "Here is to growth, good health and great success in {year}."),
        'wish': 'May {year} bring you peace, prosperity and every success you are working towards.',
    },
    'zanzibar-revolution': {
        'subject': 'Happy Zanzibar Revolution Day 🇹🇿',
        'preheader': 'Celebrating unity, freedom and the people of Zanzibar.',
        'headline': 'Zanzibar Revolution Day',
        'subline': 'Celebrating freedom and unity',
        'body': ("Today we join all Tanzanians in remembering the Zanzibar Revolution of 1964 and celebrating the "
                 "freedom, dignity and unity it stands for.\n\n"
                 "May this day inspire all of us to keep building a stronger, fairer and more connected Tanzania."),
        'wish': 'Happy Revolution Day to you and your family.',
    },
    'karume-day': {
        'subject': 'Remembering Sheikh Abeid Amani Karume today 🇹🇿',
        'preheader': 'Honouring a founding father of our nation.',
        'headline': 'Karume Day',
        'subline': 'Honouring a founding father',
        'body': ("Today Tanzania remembers Sheikh Abeid Amani Karume, the first President of Zanzibar and a "
                 "founding father of our Union.\n\n"
                 "As we reflect on his legacy, we wish you a peaceful and meaningful day with your loved ones."),
        'wish': 'May we continue to build on the foundations our leaders laid for us.',
    },
    'union-day': {
        'subject': 'Happy Union Day, Tanzania 🇹🇿',
        'preheader': 'Celebrating the union of Tanganyika and Zanzibar.',
        'headline': 'Happy Union Day',
        'subline': 'One nation, one people',
        'body': ("Today we celebrate the Union of Tanganyika and Zanzibar, which brought us together as one "
                 "United Republic of Tanzania in 1964.\n\n"
                 "Our unity is our strength. Thank you for being part of the JamiiTek family, and happy Union Day "
                 "to you and everyone you love."),
        'wish': 'Long live the Union, and long live our unity.',
    },
    'workers-day': {
        'subject': "Happy Workers' Day from JamiiTek 🛠️",
        'preheader': 'Celebrating everyone whose hard work keeps Tanzania moving.',
        'headline': "Happy Workers' Day",
        'subline': 'Celebrating your hard work',
        'body': ("Today we celebrate every worker, entrepreneur and dreamer whose effort keeps Tanzania moving "
                 "forward, including you.\n\n"
                 "Thank you for the work you do every day. We hope you get time today to rest and be proud of "
                 "how far you have come."),
        'wish': 'May your hard work always be rewarded.',
    },
    'saba-saba': {
        'subject': 'Happy Saba Saba Day 🇹🇿',
        'preheader': 'Celebrating Tanzanian business, trade and enterprise.',
        'headline': 'Happy Saba Saba',
        'subline': 'Celebrating Tanzanian enterprise',
        'body': ("Saba Saba is a day to celebrate Tanzanian business, trade and the spirit of enterprise that "
                 "drives our country forward.\n\n"
                 "To every business owner and every dreamer building something for their community, we are proud "
                 "to work alongside you. Happy Saba Saba!"),
        'wish': 'May your business grow and your ideas reach every corner of Tanzania.',
    },
    'nane-nane': {
        'subject': "Happy Nane Nane, Farmers' Day 🌾",
        'preheader': 'Celebrating the farmers who feed our nation.',
        'headline': 'Happy Nane Nane',
        'subline': 'Celebrating the farmers who feed us',
        'body': ("Today we celebrate the farmers, livestock keepers and fishers whose hard work feeds our nation "
                 "and powers our economy.\n\n"
                 "To everyone in agriculture and to all who support them, thank you. May your harvest be "
                 "plentiful."),
        'wish': 'May the land reward your hands with a great harvest.',
    },
    'nyerere-day': {
        'subject': 'Remembering Mwalimu Julius Nyerere today 🇹🇿',
        'preheader': 'Honouring the Father of the Nation.',
        'headline': 'Mwalimu Nyerere Day',
        'subline': 'Honouring the Father of the Nation',
        'body': ("Today Tanzania remembers Mwalimu Julius Kambarage Nyerere, the Father of the Nation, and the "
                 "values he lived by: unity, education, self-reliance and service to others.\n\n"
                 "As we honour his legacy, we wish you a peaceful and reflective day."),
        'wish': 'May his vision of unity and self-reliance keep guiding us.',
    },
    'independence-day': {
        'subject': 'Happy Independence Day, Tanzania 🇹🇿',
        'preheader': 'Celebrating {years} years of independence.',
        'headline': 'Happy Independence Day',
        'subline': '{years} years of freedom',
        'body': ("Today we celebrate {years} years since Tanganyika gained its independence on 9 December 1961. "
                 "We are proud to be part of a nation built on peace, unity and hope.\n\n"
                 "Thank you for being part of the JamiiTek family. Happy Independence Day to you and your loved "
                 "ones."),
        'wish': 'God bless Tanzania, and God bless you and your family.',
    },
    'good-friday': {
        'subject': 'Wishing you a peaceful Easter weekend',
        'preheader': 'Thinking of you this holy weekend.',
        'headline': 'A Blessed Good Friday',
        'subline': 'A time for reflection',
        'body': ("As Christians around the world mark Good Friday, we are thinking of you and your family.\n\n"
                 "May this holy weekend bring you peace, hope and quiet reflection."),
        'wish': 'Wishing you a peaceful and blessed Easter.',
    },
    'easter': {
        'subject': 'Happy Easter from JamiiTek 🌅',
        'preheader': 'Wishing you hope, renewal and joy this Easter.',
        'headline': 'Happy Easter',
        'subline': 'A season of hope and new beginnings',
        'body': ("Easter is a season of hope, renewal and new beginnings. We hope you get to celebrate it with "
                 "the people you love most.\n\n"
                 "Thank you for being part of the JamiiTek family. May this Easter bring you peace and fresh joy."),
        'wish': 'May the hope of Easter fill your heart and your home.',
    },
    'easter-monday': {
        'subject': 'Happy Easter Monday from JamiiTek',
        'preheader': 'Enjoy the holiday with family and friends.',
        'headline': 'Happy Easter Monday',
        'subline': 'Rest and celebrate',
        'body': ("We hope your Easter has been full of joy. Enjoy this holiday with family and friends.\n\n"
                 "Thank you for being with JamiiTek."),
        'wish': 'Wishing you a joyful Easter season.',
    },
    'eid-al-fitr': {
        'subject': 'Eid Mubarak from JamiiTek 🌙',
        'preheader': 'Wishing you and your family a blessed Eid al-Fitr.',
        'headline': 'Eid Mubarak',
        'subline': 'A blessed Eid al-Fitr to you and your family',
        'body': ("As the holy month of Ramadan comes to an end, we wish you and your family a joyful and blessed "
                 "Eid al-Fitr.\n\n"
                 "May your prayers and fasting be accepted, and may this Eid bring peace, happiness and togetherness "
                 "to your home."),
        'wish': 'Eid Mubarak. May every day ahead be filled with blessings.',
    },
    'eid-al-adha': {
        'subject': 'Eid al-Adha Mubarak from JamiiTek 🌙',
        'preheader': 'Wishing you peace, blessings and togetherness this Eid.',
        'headline': 'Eid al-Adha Mubarak',
        'subline': 'A blessed Eid to you and your family',
        'body': ("On this blessed day of Eid al-Adha, we send warm wishes to you and your family.\n\n"
                 "May this Eid bring you peace, generosity and togetherness, and may your sacrifices be rewarded "
                 "with blessings."),
        'wish': 'Eid Mubarak to you and your loved ones.',
    },
    'maulid': {
        'subject': 'Maulid greetings from JamiiTek 🕌',
        'preheader': 'Warm wishes on the birthday of the Prophet Muhammad (PBUH).',
        'headline': 'Maulid Greetings',
        'subline': 'Celebrating the birth of the Prophet (PBUH)',
        'body': ("As Muslims celebrate Maulid, the birthday of the Prophet Muhammad (PBUH), we send our warm "
                 "wishes to you and your family.\n\n"
                 "May this day bring you peace, mercy and many blessings."),
        'wish': 'Wishing you a peaceful and blessed Maulid.',
    },
}


def _fill(text, when):
    return (text or '').format(year=when.year, next_year=when.year + 1, last_year=when.year - 1,
                               years=when.year - 1961)


def written_copy(occasion):
    base = WRITTEN.get(occasion.key) or {
        'subject': f'Happy {occasion.name} from JamiiTek',
        'preheader': f'Warm wishes on {occasion.name}.',
        'headline': f'Happy {occasion.name}'[:80],
        'subline': '',
        'body': (f'Today we celebrate {occasion.name} with you. Thank you for being part of the JamiiTek family.'
                 '\n\nWe wish you a peaceful and joyful day with your loved ones.'),
        'wish': 'Warm wishes to you and your family.',
    }
    return {k: _fill(v, occasion.when) for k, v in base.items()}


# ── Maandishi ya AI (salamu zinazoandaliwa mapema) ─────────────────────

_AI_SYSTEM = (
    'You write short, warm holiday greeting emails in English for JamiiTek, a Tanzanian digital agency '
    '(websites, apps, WhatsApp chatbots, WiFi software). The email goes to clients and subscribers. '
    'Rules: sincere and respectful; no sales pitch, no offers, no prices, no links, no phone numbers, '
    'no emails, no politics; respectful of every faith; facts about the day only if certain; British English. '
    'Return ONLY a JSON object with keys: subject (max 70 chars, may end with one emoji), preheader (max 110 chars), '
    'headline (max 32 chars), subline (max 60 chars), paragraphs (list of 2 or 3 strings, total 50-110 words), '
    'wish (one sentence, max 120 chars). Do not include a greeting line or a sign-off.'
)
_BANNED = re.compile(r'https?://|www\.|@|\btzs\b|\btsh\b|%|\b\d{6,}\b|\bdiscount\b|\boffer\b|\bpromo', re.I)


def ai_copy(occasion):
    """Maandishi mapya ya AI, au None (kosa, maandishi mabaya). Hayatumwi bila kupita ukaguzi huu."""
    try:
        from . import llm
        cl = llm.client()
        if cl is None:
            return None
        user = (f'Occasion: {occasion.name}, {occasion.when:%d %B %Y}, observed in Tanzania. '
                f'Category: {occasion.kind}. Write the greeting now.')
        resp = cl.chat.completions.create(
            model=getattr(settings, 'GROQ_MODEL', None) or 'llama-3.3-70b-versatile', temperature=0.7,
            max_tokens=700, response_format={'type': 'json_object'}, timeout=45,
            messages=[{'role': 'system', 'content': _AI_SYSTEM}, {'role': 'user', 'content': user}])
        raw = (resp.choices[0].message.content or '').strip()
        raw = re.sub(r'^```[a-z]*\s*|\s*```$', '', raw)
        data = json.loads(raw)
        paras = [str(p).strip() for p in (data.get('paragraphs') or []) if str(p).strip()]
        out = {
            'subject': str(data.get('subject', '')).strip(),
            'preheader': str(data.get('preheader', '')).strip(),
            'headline': str(data.get('headline', '')).strip(),
            'subline': str(data.get('subline', '')).strip(),
            'body': '\n\n'.join(paras),
            'wish': str(data.get('wish', '')).strip(),
        }
    except Exception as exc:
        logger.warning('Greeting AI copy failed for %s: %s', occasion.code, type(exc).__name__)
        return None
    words = len(out['body'].split())
    if not (2 <= len(paras) <= 3 and 35 <= words <= 140 and 0 < len(out['subject']) <= 90
            and 0 < len(out['headline']) <= 40 and len(out['subline']) <= 80 and len(out['wish']) <= 160
            and len(out['preheader']) <= 140):
        return None
    if any(_BANNED.search(v) for v in out.values()):
        return None
    return out


# ── Wapokeaji ─────────────────────────────────────────────────────────

_TEST_DOMAINS = ('example.com', 'example.org', 'test.com', 'mailinator.com', 'localhost')


def _first_name(full):
    part = (full or '').strip().split(' ')[0] if full else ''
    part = part.strip(' .,')
    if not part or not re.fullmatch(r"[A-Za-zÀ-ÿ'\-]{2,30}", part):
        return ''
    return part[:1].upper() + part[1:].lower() if part.isupper() or part.islower() else part


def _usable(email):
    email = (email or '').strip().lower()
    if not email or len(email) > 254:
        return ''
    try:
        validate_email(email)
    except ValidationError:
        return ''
    domain = email.rsplit('@', 1)[-1]
    if domain in _TEST_DOMAINS or domain.endswith('.test') or domain.endswith('.invalid'):
        return ''
    return email


def excluded_emails():
    """Wasiotumiwa kamwe: waliojiondoa, anwani zenye matatizo (Brevo), anwani za JamiiTek na staff."""
    from django.contrib.auth.models import User
    from .models import EmailLog, GreetingOptOut
    out = set(e.lower() for e in GreetingOptOut.objects.values_list('email', flat=True))
    out |= set(e.lower() for e in EmailLog.objects.filter(status__in=('bounced', 'spam', 'blocked'))
               .values_list('to_email', flat=True))
    out |= set(e.lower() for e in User.objects.filter(is_staff=True).exclude(email='')
               .values_list('email', flat=True))
    try:
        from .email_backend import _owner_addresses
        out |= _owner_addresses()
    except Exception:
        out.add('info@jamiitek.com')
    return out


def recipients():
    """[{'email','name','source'}] — kila anwani mara moja, chanzo cha kwanza kinashinda."""
    from django.contrib.auth.models import User
    from .models import Client, NewsletterSubscriber
    from .chatbot.models import ChatbotClient

    found = {}

    def add(email, name, source):
        email = _usable(email)
        if email and email not in found:
            found[email] = {'email': email, 'name': _first_name(name), 'source': source}
        elif email and not found[email]['name']:
            found[email]['name'] = _first_name(name)

    for full, biz, email in (ChatbotClient.objects.filter(is_active=True, user__is_active=True)
                             .values_list('full_name', 'business_name', 'email')):
        add(email, full, 'JamiiBot')
    for name, email, user_active in Client.objects.values_list('name', 'email', 'user__is_active'):
        if user_active is False:
            continue
        add(email, name, 'Clients')
    for first, email in (User.objects.filter(is_active=True, is_staff=False).exclude(email='')
                         .values_list('first_name', 'email')):
        add(email, first, 'Accounts')
    for email in NewsletterSubscriber.objects.filter(is_active=True).values_list('email', flat=True):
        add(email, '', 'Newsletter')
    from .models import GreetingContact
    for name, email in GreetingContact.objects.filter(is_active=True).values_list('name', 'email'):
        add(email, name, 'Manual')

    skip = excluded_emails()
    return [r for r in found.values() if r['email'] not in skip]


def counts_by_source(items=None):
    items = recipients() if items is None else items
    out = {}
    for r in items:
        out[r['source']] = out.get(r['source'], 0) + 1
    return out


# ── Kujiondoa ─────────────────────────────────────────────────────────

def unsubscribe_token(email):
    return signing.dumps(email.strip().lower(), salt=SALT, compress=True)


def email_from_token(token):
    try:
        return signing.loads(token, salt=SALT)
    except signing.BadSignature:
        return ''


def unsubscribe_url(email):
    from django.urls import reverse
    base = getattr(settings, 'SITE_URL', 'https://www.jamiitek.com').rstrip('/')
    return base + reverse('greeting_unsubscribe', args=[unsubscribe_token(email)])


# ── Barua yenyewe ─────────────────────────────────────────────────────

# ── Tangazo dogo chini ya salamu (mmiliki: "tangazo lisiwe kubwa, lengo ni kuwatakia sikukuu njema") ──

PROMOS = {
    'jamiibot': {
        'name': 'JamiiBot', 'emoji': '💬',
        'text': 'answers your customers on WhatsApp and your website, day and night, in English and Swahili. '
                'Start free and upgrade only when you need more.',
        'button': 'Try JamiiBot', 'path': '/services/whatsapp-chatbot-tanzania/',
    },
    'jamiilite': {
        'name': 'JamiiLite', 'emoji': '📶',
        'text': 'turns your WiFi into a hotspot business with mobile money payments and automatic cut-off. '
                'First 30 days free, then TZS 10,000 a month.',
        'button': 'Explore JamiiLite', 'path': '/services/wifi-hotspot-billing-system-tanzania/',
    },
}
# Siku za kumbukumbu/ibada: hakuna tangazo hata kidogo
NO_PROMO = ('good-friday', 'karume-day', 'nyerere-day')


def promo_for(greeting, choice=None):
    """Tangazo la salamu hii (dict) au None."""
    if choice is None:
        from .models import GreetingSettings
        choice = GreetingSettings.load().promo
    if choice == 'off' or greeting.occasion_key in NO_PROMO:
        return None
    if choice == 'rotate':
        # zamu kwa sikukuu: kila salamu mpya inapata bidhaa tofauti na iliyotangulia kwenye kalenda
        occs = [o.code for o in holidays.occasions_for_year(greeting.date.year) if o.send]
        idx = occs.index(greeting.code) if greeting.code in occs else greeting.date.toordinal()
        choice = 'jamiibot' if idx % 2 == 0 else 'jamiilite'
    item = PROMOS.get(choice)
    if not item:
        return None
    site = getattr(settings, 'SITE_URL', 'https://www.jamiitek.com').rstrip('/')
    return dict(item, url=f"{site}{item['path']}?utm_source=email&utm_medium=greeting&utm_campaign={greeting.code}")


def _static(path):
    from django.templatetags.static import static
    try:
        return static(path)                 # jina lenye hash (WhiteNoise manifest) likiwepo
    except Exception:
        return '/static/' + path


def render(greeting, name='', email='preview@jamiitek.com'):
    """(subject, maandishi, html) ya salamu moja kwa mtu mmoja."""
    from .contact import contact
    site = getattr(settings, 'SITE_URL', 'https://www.jamiitek.com').rstrip('/')
    th = theme_for(greeting.occasion_key, greeting.kind)
    hello = f'Dear {name},' if name else 'Dear friend,'
    unsub = unsubscribe_url(email)
    ctx = {
        'g': greeting, 'th': th, 'hello': hello, 'paragraphs': greeting.paragraphs, 'site': site,
        'logo': site + _static('images/logo.png'), 'unsubscribe': unsub, 'c': contact(),
        'date_label': greeting.date.strftime('%-d %B %Y').upper(), 'year': greeting.date.year,
        'promo': promo_for(greeting),
    }
    html = render_to_string('emails/holiday_greeting.html', ctx)
    promo = ctx['promo']
    text = '\n\n'.join([hello] + greeting.paragraphs + ([greeting.wish] if greeting.wish else []) + [
        'With gratitude,\nWilliam Chipindi\nFounder, JamiiTek'] + (
        [f"P.S. {promo['name']} {promo['text']} {promo['url']}"] if promo else []) + [
        f'{site}\n\nTo stop receiving holiday greetings: {unsub}'])
    return greeting.subject, text, html


def _message(greeting, person):
    from django.core.mail import EmailMultiAlternatives
    subject, text, html = render(greeting, person.get('name', ''), person['email'])
    unsub = unsubscribe_url(person['email'])
    msg = EmailMultiAlternatives(
        subject=subject, body=text, to=[person['email']],
        from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', None), reply_to=['info@jamiitek.com'],
        headers={
            'X-JT-Category': 'greeting',
            # Hakuna nakala kwa mmiliki kwa kila salamu (zingekula nafasi ya Brevo); anapata muhtasari mmoja.
            'X-JT-Owner-Notice': '1',
            'List-Unsubscribe': f'<{unsub}>, <mailto:info@jamiitek.com?subject=unsubscribe>',
            'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click',
        })
    msg.attach_alternative(html, 'text/html')
    return msg


def _log_for(email, subject, since):
    """EmailLog ambayo backend ya Brevo iliandika kwa barua hii (inapokea matukio ya webhook)."""
    from .models import EmailLog
    try:
        return (EmailLog.objects.filter(to_email__iexact=email, subject=subject[:255],
                                        created_at__gte=since - timedelta(minutes=1))
                .order_by('-pk').first())
    except Exception:
        return None


def report(greeting):
    """Hesabu za ripoti ya salamu moja: zimetumwa, zimefika, zimefunguliwa, zimebonyezwa, zimerudi..."""
    from .models import GreetingDelivery
    rows = list(GreetingDelivery.objects.filter(greeting=greeting).select_related('email_log'))
    out = {'total': len(rows), 'failed': 0, 'sent': 0, 'delivered': 0, 'opened': 0, 'clicked': 0,
           'problem': 0}
    for d in rows:
        o = d.outcome
        if o == 'failed':
            out['failed'] += 1
            continue
        out['sent'] += 1
        if o in ('delivered', 'opened', 'clicked'):
            out['delivered'] += 1
        if o in ('opened', 'clicked'):
            out['opened'] += 1
        if o == 'clicked':
            out['clicked'] += 1
        if o in ('bounced', 'spam', 'blocked'):
            out['problem'] += 1
    return out, rows


def send_test(greeting, to):
    from django.core.mail import get_connection
    msg = _message(greeting, {'email': to, 'name': ''})
    msg.subject = '[Test] ' + msg.subject
    msg.extra_headers['X-JT-Category'] = 'greeting_test'
    return bool(get_connection().send_messages([msg]))


# ── Ratiba ────────────────────────────────────────────────────────────

def _today():
    return timezone.localdate()


def _notify_owner(text):
    try:
        from .notify import notify
        notify(text)
    except Exception:
        logger.exception('Greeting: owner notice failed')


def prepare(today=None, use_ai=True):
    """Tengeneza salamu za sikukuu zinazokaribia. Inarudisha orodha ya zilizoundwa."""
    from .models import GreetingSettings, HolidayGreeting
    today = today or _today()
    cfg = GreetingSettings.load()
    made = []
    for occ in holidays.upcoming(today, PREPARE_DAYS):
        if not occ.send or HolidayGreeting.objects.filter(code=occ.code).exists():
            continue
        copy, source = None, 'written'
        if use_ai and (occ.when - today).days >= 1:
            copy = ai_copy(occ)
            source = 'ai' if copy else 'written'
        copy = copy or written_copy(occ)
        g = HolidayGreeting.objects.create(
            code=occ.code, occasion_key=occ.key, name=occ.name, kind=occ.kind, date=occ.when,
            copy_source=source, **copy)
        made.append(g)
        if cfg.mode == 'review':
            moves = ' Tarehe inategemea kuonekana kwa mwezi: ihakikishe.' if occ.moves else ''
            _notify_owner(f'🎉 Salamu ya {occ.name} ({occ.when:%d %b}) iko tayari. '
                          f'Ikague na ubonyeze "Kubali" kwenye Manage → Salamu za sikukuu, '
                          f'la sivyo haitatumwa.{moves}')
    return made


def _sent_today():
    from .models import GreetingDelivery
    start = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    return GreetingDelivery.objects.filter(sent_at__gte=start).count()


def _brevo_room():
    """Nafasi iliyobaki leo kwenye Brevo (barua zote za mfumo zinahesabiwa na OwnerNoticeDay)."""
    try:
        from .models import OwnerNoticeDay
        row = OwnerNoticeDay.objects.filter(date=_today()).first()
        used = row.sent_total if row else 0
    except Exception:
        used = 0
    return max(0, BREVO_DAILY - BREVO_RESERVE - used)


def room_now(cfg=None):
    from .models import GreetingSettings
    cfg = cfg or GreetingSettings.load()
    return max(0, min(cfg.batch_size, cfg.daily_cap - _sent_today(), _brevo_room()))


def due_greetings(today=None):
    from .models import GreetingSettings, HolidayGreeting
    today = today or _today()
    cfg = GreetingSettings.load()
    if cfg.mode == 'auto':
        for g in HolidayGreeting.objects.filter(status='draft', date__lte=today,
                                                date__gte=today - timedelta(days=GRACE_DAYS)):
            occ = holidays.find(g.code)
            if occ and not occ.send:
                continue                  # mf. Boxing Day: inatumwa tu mmiliki akibonyeza "Kubali"
            g.status, g.approved_at = 'approved', timezone.now()
            g.save(update_fields=['status', 'approved_at'])
    # Zilizopitwa na muda: rasimu ambazo hazikukubaliwa, na zilizobaki baada ya siku za ziada
    old = today - timedelta(days=GRACE_DAYS)
    for g in HolidayGreeting.objects.filter(status='draft', date__lt=old):
        g.status, g.note = 'skipped', 'Haikukubaliwa kabla ya muda wake kupita.'
        g.save(update_fields=['status', 'note'])
    for g in HolidayGreeting.objects.filter(status__in=('approved', 'sending'), date__lt=old):
        _finish(g, note='Muda wa kutuma umeisha; waliobaki hawakutumiwa (kikomo cha siku).')
    return list(HolidayGreeting.objects.filter(status__in=('approved', 'sending'), date__lte=today)
                .order_by('date'))


def _finish(g, note=''):
    from .models import GreetingDelivery
    g.sent_count = GreetingDelivery.objects.filter(greeting=g, status='sent').count()
    g.failed_count = GreetingDelivery.objects.filter(greeting=g, status='failed').count()
    g.status, g.finished_at = 'done', timezone.now()
    if note:
        g.note = note[:300]
    g.save(update_fields=['status', 'finished_at', 'sent_count', 'failed_count', 'note'])
    if not g.owner_told:
        g.owner_told = True
        g.save(update_fields=['owner_told'])
        _notify_owner(f'✅ Salamu ya {g.name} imekamilika: {g.sent_count} zimetumwa, '
                      f'{g.failed_count} zimeshindwa.' + (f' {note}' if note else ''))


def send_batch(force_hours=False, limit=None):
    """Tuma kundi moja la salamu zilizofika muda. Inarudisha idadi iliyotumwa."""
    from django.core.mail import get_connection
    from django.db import IntegrityError
    from .models import GreetingDelivery, GreetingSettings

    if not _lock.acquire(blocking=False):
        return 0
    try:
        cfg = GreetingSettings.load()
        if cfg.paused:
            return 0
        hour = timezone.localtime().hour
        if not force_hours and not (SEND_FROM_HOUR <= hour < SEND_UNTIL_HOUR):
            return 0
        sent = 0
        for g in due_greetings():
            room = room_now(cfg) if limit is None else min(limit, room_now(cfg))
            if room <= 0:
                break
            done = set(GreetingDelivery.objects.filter(greeting=g).values_list('email', flat=True))
            people = [p for p in recipients() if p['email'] not in done]
            if not people:
                _finish(g)
                continue
            if g.status != 'sending':
                g.status, g.started_at = 'sending', g.started_at or timezone.now()
                g.save(update_fields=['status', 'started_at'])
            conn = get_connection(fail_silently=True)
            for person in people[:room]:
                try:
                    d = GreetingDelivery.objects.create(greeting=g, email=person['email'], name=person['name'],
                                                        source=person['source'], status='failed')
                except IntegrityError:
                    continue                      # mchakato mwingine umemchukua tayari
                try:
                    ok = conn.send_messages([_message(g, person)]) == 1
                    err = '' if ok else 'Brevo haikukubali barua (angalia /manage/emails/)'
                except Exception as exc:
                    ok, err = False, f'{type(exc).__name__}: {exc}'[:500]
                d.status, d.error = ('sent', '') if ok else ('failed', err)
                d.email_log = _log_for(person['email'], g.subject, d.sent_at)
                d.save(update_fields=['status', 'error', 'email_log'])
                sent += ok
                time.sleep(PAUSE_BETWEEN)
            g.sent_count = GreetingDelivery.objects.filter(greeting=g, status='sent').count()
            g.failed_count = GreetingDelivery.objects.filter(greeting=g, status='failed').count()
            g.save(update_fields=['sent_count', 'failed_count'])
            if len(people) <= room:
                _finish(g)
        return sent
    finally:
        _lock.release()


def send_now_in_background():
    """Kitufe cha "Kubali na tuma sasa": kundi la kwanza linaanza papo hapo, bila kusubiri ratiba."""
    def run():
        from django.db import connection
        try:
            send_batch(force_hours=True)
        except Exception:
            logger.exception('Greeting: send now failed')
        finally:
            connection.close()
    threading.Thread(target=run, name='jamiitek-greetings', daemon=True).start()


def run():
    """Kazi ya ratiba (apps/daily_tasks.py): andaa + tuma kundi moja."""
    made = prepare()
    sent = send_batch()
    return len(made), sent
