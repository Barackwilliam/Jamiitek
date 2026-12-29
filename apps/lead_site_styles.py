"""Mitindo 8 ya tovuti za mfano za leads, na aina za biashara (Des 29 2026).

Mmiliki: prompt ya "Nakili prompt ya biashara hii" ilitoa tovuti zinazofanana kwa
kila mteja, na "website ziwe za kisasa na za kuvutia sana ... iwe premium".
Sababu: prompt ilifunga muundo mmoja (hero ya picha pembeni, menyu ya pembeni,
FAQ, gallery, footer) kwa kila biashara, na AI inaona biashara moja tu kwa wakati,
kwa hiyo haiwezi kuzitofautisha yenyewe.

Sasa Manage inachagua aina ya biashara (kutoka category, au jina) na mtindo mmoja
kati ya 8 unaofaa aina hiyo, pamoja na rangi zake. Chaguo ni lilelile kila mara
kwa lead ileile (hash ya id yake), na mmiliki anaweza kubadilisha kwa `?mtindo=`.
Kizuizi hiki kinaandikwa ndani ya prompt kama "DESIGN DIRECTION".
"""
import hashlib
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Style:
    key: str
    name: str
    name_sw: str
    mood: str
    hero: str
    menu: str
    fonts: str
    palettes: tuple      # (jina, maelezo ya rangi), 3 kila mtindo
    rhythm: str
    signature: str
    avoid: str


STYLES = (
    Style(
        'editorial', 'Editorial Luxe', 'Jarida la kifahari',
        'Quiet luxury, like a high-end magazine spread: confident, calm, expensive-looking.',
        'Asymmetric. An oversized serif headline spans about 7 of 12 columns and overlaps a '
        'tall-cropped photo on the right that bleeds off the edge of the page. Above the headline, '
        'a small-caps eyebrow with a thin rule. On phones the photo sits under the headline, full '
        'width, and the headline stays huge.',
        'A minimal top bar (wordmark centred on desktop, links split left and right). On phones a '
        'full-screen overlay that fades in, with large serif links numbered 01, 02, 03.',
        'Cormorant Garamond (display, 500-600, italic for one emphasised word) + Inter (body). '
        'Display size clamp(2.6rem, 7vw, 6.5rem), line-height about 0.95, slight negative '
        'letter-spacing.',
        (('Brass', 'ivory #F7F3EC background, ink #1A1A1A text, brass #B08D57 accent'),
         ('Emerald', 'ivory #F6F4EF background, ink #16191A text, deep emerald #1F4D3F accent'),
         ('Oxblood', 'warm white #FAF7F2 background, ink #1C1917 text, oxblood #6B1F2A accent')),
        'Wide margins. Sections alternate one large image with a narrow text column. Numbered '
        'section labels ("01 - Rooms"), 1px hairline rules, one short pull-line about the '
        'experience (never a fake quote from a customer).',
        'Images reveal with a clip-path wipe on scroll, a slow hover zoom (scale 1.04), link '
        'underlines that draw in on hover, generous letter-spaced small caps.',
        'Pill buttons, drop shadows, icons in circles, bright saturated colours.'),
    Style(
        'showroom', 'Dark Showroom', 'Ukumbi wa maonyesho (giza)',
        'Cinematic, high-energy and premium, like a night-time showroom under spotlights.',
        'A dark full-width band. The main photo (a vehicle, product or space) is large and centred '
        'with a soft radial spotlight glow behind it. A giant condensed uppercase headline sits '
        'above it and partly behind it. Under the hero, a slim strip of facts taken only from the '
        'data (area, "WhatsApp us", "Visit us") - never invented numbers.',
        'A transparent dark bar. On phones a bottom sheet that slides up from the bottom edge, with '
        'big tap rows and the WhatsApp button at the top of the sheet.',
        'Bebas Neue or Anton (display, uppercase) + Manrope (body). Display size '
        'clamp(3rem, 10vw, 8rem).',
        (('Signal red', 'near-black #0B0B0D and #141418 surfaces, off-white #F5F5F4 text, signal red #E63946 accent'),
         ('Amber', 'near-black #0C0C0E and #16161A surfaces, off-white #F4F4F5 text, amber #FFB703 accent'),
         ('Electric blue', 'near-black #0A0B10 and #13151D surfaces, off-white #F1F5F9 text, electric blue #3A86FF accent')),
        'Horizontal scroll-snap carousels for categories, full-bleed dark sections broken once by '
        'a bright accent band, giant outlined "ghost" section numbers behind the headings.',
        'A subtle spotlight that follows the pointer on desktop (a CSS variable set by a few lines '
        'of JS), buttons with a sliding colour fill, the headline rising in word by word, '
        'category cards that tilt slightly on hover.',
        'Light pastel sections, serif fonts, busy backgrounds behind the main photo.'),
    Style(
        'swiss', 'Swiss Precision', 'Usahihi wa Kiswisi',
        'Precise, trustworthy and international-grade, like a top consultancy or airline.',
        'Typographic. A huge headline on the left of a strict 12-column grid, a short paragraph '
        'and the two actions on the right, then a wide photo strip spanning the full width '
        'underneath with a thin caption line.',
        'A top bar with links and a solid action button. On phones a panel that drops down from '
        'the header and covers the page, with the links as a 2-column grid of large tiles.',
        'Space Grotesk (display) + IBM Plex Sans (body), tabular figures.',
        (('Cobalt', 'white #FFFFFF and #F2F2F0 surfaces, black #0A0A0A text, cobalt #1D4ED8 accent'),
         ('Signal orange', 'white #FFFFFF and #F3F2EF surfaces, black #111111 text, signal orange #F25C05 accent'),
         ('Forest', 'white #FFFFFF and #F1F3F2 surfaces, black #0B0F0E text, forest #0F766E accent')),
        'Everything aligns to the grid. Services are a numbered list of large full-width rows '
        '(01 / name / one line / arrow), not cards. Steps sit on a horizontal timeline. A sticky '
        'section index on desktop.',
        'Rows that invert colour on hover, arrows that slide, crisp 150ms transitions, a thin '
        'progress line at the top of the page while scrolling.',
        'Rounded blobs, gradients, playful shapes, more than one accent colour.'),
    Style(
        'warm', 'Warm Local', 'Joto la nyumbani',
        'Welcoming, lively and proudly Tanzanian: the place everyone in the area loves.',
        'The photo sits inside a large organic shape (an arch or a soft blob) with two or three '
        'slightly rotated sticker badges ("Dar es Salaam", "Order on WhatsApp"), and the headline '
        'has one hand-drawn SVG underline under its key word.',
        'A rounded pill header. On phones a drawer from the left with a warm coloured background '
        'and large friendly links with simple line icons.',
        'Fraunces (display, soft optical size) + DM Sans (body).',
        (('Terracotta', 'cream #FFF4E6 background, espresso #2B1D14 text, terracotta #C8553D accent, leaf #2D6A4F second accent'),
         ('Mango', 'cream #FFF8EC background, espresso #3E2723 text, mango #F4A259 accent, deep teal #1B4D4A second accent'),
         ('Chilli', 'sand #F6EBD9 background, charcoal #222222 text, chilli red #D62828 accent, mustard #E9A23B second accent')),
        'Cards with big rounded corners (24px), a slow marquee strip of what they offer (from '
        'categories only), a collage-style gallery with mixed sizes, wavy SVG section dividers, '
        'one big friendly action card at the end of each page.',
        'Stickers that wobble gently on hover, cards that lift, the underline drawing itself in '
        'on load.',
        'Cold corporate greys, thin luxury hairlines, dark mode.'),
    Style(
        'calm', 'Calm Care', 'Utulivu na usafi',
        'Calm, clean and reassuring: very easy to use for a worried or busy visitor.',
        'A centred headline on a soft tinted background, then the photo in a large rounded '
        'rectangle with two or three floating info chips (the area, "Ask on WhatsApp", the type of '
        'service) overlapping its edges.',
        'A clear header with one solid action button. On phones a sidebar that slides in from the '
        'right over a blurred backdrop.',
        'Plus Jakarta Sans (two or three weights only), or Manrope.',
        (('Teal', 'white #FFFFFF and mint tint #E6F4F1 surfaces, slate #0F172A text, teal #0E7C7B accent'),
         ('Sky', 'white #FFFFFF and sky tint #EAF2FF surfaces, slate #0F172A text, blue #2563EB accent'),
         ('Plum', 'white #FFFFFF and lavender tint #F3EEFF surfaces, slate #1E1B2E text, plum #6D28D9 accent')),
        'Lots of white space. Service cards with a small tinted icon square, a 3-step "how to '
        'visit / how it works" strip, and an FAQ accordion (important for this kind of visitor).',
        'Soft fade-up on scroll, very visible focus states, nothing flashy or fast.',
        'Dark mode, aggressive type, tight spacing, flashing motion.'),
    Style(
        'bento', 'Bento Modern', 'Gridi ya kisasa (bento)',
        'Smart, current and app-like, the way the best new tech brands look in 2026.',
        'A bento grid of tiles in different sizes: one large tile with the headline and the two '
        'actions, a photo tile, a tile with the area and the directions button, a tile with the '
        'WhatsApp action. On phones the tiles stack, headline tile first.',
        'A floating pill navigation centred at the top with a blurred glass background. On phones '
        'the pill expands into a dropdown card under it.',
        'Sora or Outfit (display) + Inter (body).',
        (('Lime', 'graphite #18181B page, white #FFFFFF and #F4F4F5 tiles, ink text, lime #C6F432 accent'),
         ('Coral', 'soft grey #F4F4F5 page, white tiles, ink #18181B text, coral #FF6B5B accent'),
         ('Violet', 'white page, #F5F3FF tiles, ink #1E1B4B text, violet #7C3AED accent')),
        'Tile grids across the site (mixed spans), glass surfaces with subtle 1px borders, '
        'categories as a horizontal row of chips, short text in every tile.',
        'Tiles that raise and tilt a little on hover, a gentle animated gradient border on the main '
        'tile only, smooth staggered entrance of tiles.',
        'Long text blocks, a classic centred hero, heavy shadows.'),
    Style(
        'cinematic', 'Cinematic Journey', 'Safari ya picha (sinema)',
        'Immersive storytelling with emotion, like the opening of a travel film.',
        'A full-width photo band (edge to edge, height still within the image limits below) with '
        'a deep gradient at the bottom and a large serif italic headline over its lower third, '
        'then a small scroll cue.',
        'A transparent header. On phones a full-screen overlay menu over a dimmed photo, with '
        'large links.',
        'Playfair Display (italic for emphasis) + Karla (body).',
        (('Savannah', 'sand #F5EDE0 background, earth #3B2F2F text, savannah gold #C99A2E accent'),
         ('Ocean', 'shell #F2E9DF background, night #10212B text, ocean teal #0B6E79 accent'),
         ('Sunset', 'cream #FBF3EA background, dusk #2B1E2F text, sunset #D9603B accent')),
        'Chapter-like sections (for example "Arrive", "Explore", "Rest") alternating full-width '
        'image bands with short text, horizontal scrolling cards for experiences, a big mosaic '
        'gallery.',
        'Subtle parallax on the image bands, text that fades in line by line, a slow Ken Burns zoom '
        'on the hero photo (all off under prefers-reduced-motion).',
        'Dense grids, icon rows, small timid photos.'),
    Style(
        'industrial', 'Industrial Bold', 'Nguvu ya viwanda',
        'Strong, practical and built to last: the supplier serious builders trust.',
        'Split with a diagonal edge: a photo cut on a diagonal, and a heavy condensed uppercase '
        'headline on a solid colour block, with a bold Call and WhatsApp pair and a thin '
        'safety-stripe accent line.',
        'A solid header bar. On phones a full-width dropdown under the header with big block links '
        'separated by thick lines.',
        'Barlow Condensed (700-800, uppercase display) + Barlow (body).',
        (('Safety yellow', 'white #FFFFFF and concrete #EDEDED surfaces, black #111111 text, safety yellow #FFC300 accent'),
         ('Orange steel', 'steel #2B2D42 dark sections, white and #F1F1F1 light sections, orange #F77F00 accent'),
         ('Red concrete', 'concrete #E5E5E5 and white surfaces, black #0D0D0D text, red #D00000 accent')),
        'Thick 2-3px borders, categories as a numbered grid of square tiles, a scrolling marquee of '
        'categories, a "why buy here" strip that uses only facts from the data, diagonal section '
        'edges.',
        'Buttons with a hard offset shadow that press in on tap, a marquee, tiles that flip to the '
        'accent colour on hover.',
        'Thin elegant serifs, pastel colours, soft blur effects.'),
)
STYLE_BY_KEY = {s.key: s for s in STYLES}


@dataclass(frozen=True)
class Industry:
    key: str
    label: str           # Kiingereza, kwa prompt
    label_sw: str        # kwa Manage
    words: tuple         # maneno ya category (au jina); 'x*' = neno linaloanza na x
    pages: str
    action: str
    notes: str
    styles: tuple        # mitindo inayofaa, kwa mpangilio


# Mpangilio ni muhimu: maalum kwanza (car_rental na car_repair kabla ya car, barber
# kabla ya bar, driving school kabla ya school).
INDUSTRIES = (
    Industry('car_rental', 'Car hire', 'Kukodisha magari', ('car rental', 'car hire', 'vehicle rental'),
             'Home, Vehicles (by type), How hiring works, About, Contact',
             'WhatsApp to ask which car is free for their dates',
             'Show vehicle types (saloon, SUV, van) as ways to ask, never named models, prices or a fleet size.',
             ('showroom', 'bento', 'cinematic')),
    Industry('garage', 'Garage and car service', 'Gereji na huduma za magari',
             ('car repair', 'auto repair', 'mechanic', 'garage', 'car wash', 'tyre', 'tire', 'automotive'),
             'Home, Services, How it works, About, Visit us',
             'WhatsApp to book a check or ask about a problem',
             'Show service categories (service, diagnosis, tyres, body work) only as kinds of help to ask about.',
             ('industrial', 'showroom', 'bento')),
    Industry('car_dealer', 'Car dealer', 'Muuzaji wa magari',
             ('auto dealer', 'car dealer', 'vehicle dealer', 'used car', 'motorcycle dealer', 'car',
              'cars', 'automobile', 'motors', 'auto'),
             'Home, Vehicles (by type), How buying works, About, Visit the yard, Contact',
             'WhatsApp to ask what is in stock now',
             'Show vehicle types (SUVs, saloon cars, pickups, vans) as categories with "Ask what is in stock", '
             'never specific models, years, mileage, prices, financing or import services the data does not mention. '
             'A strong "How buying works" section (ask, come and inspect, drive away) works well.',
             ('showroom', 'swiss', 'editorial')),
    Industry('hardware', 'Hardware and building supplies', 'Vifaa vya ujenzi (hardware)',
             ('hardware', 'building supplies', 'building material', 'doityourself', 'paint', 'tiles',
              'construction supply', 'timber', 'cement'),
             'Home, Products (by category), For builders and contractors, Visit us, Order on WhatsApp',
             'WhatsApp a list of what they need',
             'Product categories (cement, roofing, plumbing, electrical, paint, tools) as ways to ask, no prices or stock.',
             ('industrial', 'swiss', 'warm')),
    Industry('construction', 'Construction and trades', 'Ujenzi na mafundi',
             ('construct*', 'contractor', 'builder', 'plumb*', 'electric*', 'carpent*', 'weld*', 'roofing',
              'craft', 'home service'),
             'Home, Services, Types of work, How we work, Contact',
             'WhatsApp to describe the job and get a visit',
             'Show types of work, never invented past projects, clients or licences.',
             ('industrial', 'swiss', 'editorial')),
    Industry('hotel', 'Hotel or lodge', 'Hoteli na malazi',
             ('hotel', 'lodg*', 'guest house', 'guesthouse', 'resort', 'hostel', 'motel', 'accommodation',
              'apartment', 'bed and breakfast', 'inn', 'campground'),
             'Home, Rooms, Facilities, Dining, Gallery, Location, Book',
             'WhatsApp to check dates and book',
             'Room types, facilities and prices only if the data gives them; otherwise invite them to ask.',
             ('editorial', 'cinematic', 'bento')),
    Industry('tour', 'Tour operator', 'Safari na utalii',
             ('tour*', 'safari*', 'travel*', 'excursion'),
             'Home, Safaris, Destinations, Experiences, Gallery, Enquire',
             'WhatsApp to plan a trip',
             'Destinations can be real Tanzanian places, but never invented itineraries, prices or durations.',
             ('cinematic', 'editorial', 'bento')),
    Industry('salon', 'Salon, barber or spa', 'Saluni, kinyozi na spa',
             ('salon', 'beauty', 'barber', 'hairdress*', 'hair', 'spa', 'nail', 'cosmetic*', 'massage'),
             'Home, Services, Looks gallery, Book, Visit us',
             'WhatsApp to book a time',
             'Service categories (hair, braids, nails, grooming) as things to book, no prices or stylist names.',
             ('editorial', 'bento', 'showroom')),
    Industry('nightlife', 'Bar, lounge or club', 'Baa, lounge na klabu',
             ('bar', 'pub', 'lounge', 'night club', 'nightclub', 'club'),
             'Home, Drinks and food, Nights, Gallery, Visit us',
             'WhatsApp to reserve a table',
             'No invented events, DJs or drink prices; invite them to ask what is on this week.',
             ('showroom', 'bento', 'editorial')),
    Industry('bakery', 'Bakery or cake shop', 'Mikate na keki',
             ('bakery', 'cake', 'pastr*', 'confection*'),
             'Home, Cakes and bakes, Orders for events, Gallery, Visit us',
             'WhatsApp to order a cake',
             'Categories (birthday cakes, wedding cakes, bread, pastries) to ask about, no prices.',
             ('warm', 'calm', 'bento')),
    Industry('restaurant', 'Restaurant or cafe', 'Mgahawa na chakula',
             ('restaurant', 'cafe', 'coffee', 'grill', 'fast food', 'pizza', 'eatery', 'food', 'ice cream',
              'juice', 'canteen', 'kitchen', 'nyama choma'),
             'Home, Menu, Experience, Gallery, Visit us, Order',
             'WhatsApp to order or reserve',
             'Menu as categories with "Ask for today\'s menu", never dishes with prices the data does not give.',
             ('warm', 'editorial', 'bento')),
    Industry('pharmacy', 'Pharmacy', 'Duka la dawa (famasi)',
             ('pharmacy', 'chemist', 'drug'),
             'Home, Services, Ask a pharmacist, Visit us, Contact',
             'WhatsApp to ask if a medicine is available',
             'No medical claims, no medicine names or prices, no opening hours the data does not give.',
             ('calm', 'bento', 'warm')),
    Industry('dentist', 'Dental clinic', 'Kliniki ya meno',
             ('dentist', 'dental'),
             'Home, Treatments, Your first visit, About, Appointments, Contact',
             'WhatsApp to book an appointment',
             'No invented doctors, qualifications or prices.',
             ('calm', 'bento', 'swiss')),
    Industry('clinic', 'Clinic or hospital', 'Kliniki na hospitali',
             ('hospital', 'clinic', 'doctor', 'medical', 'health', 'dispensary', 'laboratory', 'diagnostic*',
              'physio*', 'outpatient', 'optic*', 'maternity'),
             'Home, Services, Departments, Patient information, Appointments, Contact',
             'WhatsApp or call to book',
             'No invented doctors, departments, equipment or accreditations; describe the care calmly.',
             ('calm', 'swiss', 'bento')),
    Industry('vet', 'Vet or pet care', 'Daktari wa wanyama',
             ('veterinar*', 'animal', 'pet'),
             'Home, Services, For farmers, For pets, Contact',
             'WhatsApp to ask for help with an animal',
             'No invented vets, medicines or prices.',
             ('warm', 'calm', 'bento')),
    Industry('college', 'College or training centre', 'Chuo na mafunzo',
             ('college', 'university', 'training', 'institute', 'academy', 'driving', 'tutor', 'language',
              'educat*', 'place of learning'),
             'Home, Courses, How to join, Student life, About, Contact',
             'WhatsApp to ask about the next intake',
             'Course areas only as ways to ask, no invented courses, fees, accreditation or intake dates.',
             ('bento', 'swiss', 'editorial')),
    Industry('school', 'School', 'Shule',
             ('school', 'kindergarten', 'nursery', 'primary', 'secondary', 'daycare', 'pre school'),
             'Home, About, Academics, Admissions, Student life, Contact',
             'WhatsApp to ask about admission',
             'No invented exam results, fees, staff names or years.',
             ('calm', 'bento', 'warm')),
    Industry('gym', 'Gym or fitness', 'Gym na mazoezi',
             ('gym', 'fitness', 'yoga', 'boxing'),
             'Home, Training, Classes, Gallery, Join, Visit us',
             'WhatsApp to ask about joining',
             'No invented trainers, class times or membership prices.',
             ('showroom', 'bento', 'industrial')),
    Industry('fashion', 'Fashion, boutique or tailor', 'Mitindo, boutique na ushonaji',
             ('fashion', 'boutique', 'cloth*', 'tailor*', 'shoe', 'textile', 'kitenge',
              'bag', 'jewel*'),
             'Home, Collections, Made for you, Lookbook, Visit us',
             'WhatsApp to ask about a piece or a fitting',
             'Collections as categories, never named products with prices.',
             ('editorial', 'bento', 'warm')),
    Industry('electronics', 'Electronics and phones', 'Elektroniki na simu',
             ('electronic*', 'mobile phone', 'phone', 'computer', 'appliance', 'laptop', 'gadget'),
             'Home, Products (by category), Repairs and support, About, Visit us',
             'WhatsApp to ask if an item is in stock',
             'Categories (phones, laptops, accessories, appliances), no models, prices or warranties.',
             ('bento', 'showroom', 'swiss')),
    Industry('furniture', 'Furniture and interiors', 'Samani na mapambo ya ndani',
             ('furniture', 'interior', 'home decor', 'decor', 'mattress', 'curtain'),
             'Home, Collections, Custom made, Gallery, Visit the showroom',
             'WhatsApp to ask about a piece',
             'Rooms and styles as categories, no products with prices.',
             ('editorial', 'swiss', 'warm')),
    Industry('grocery', 'Supermarket or shop', 'Supamaketi na maduka',
             ('supermarket', 'grocery', 'convenience', 'market', 'general store', 'mini market', 'store',
              'shop', 'retail', 'wholesale'),
             'Home, Products, About, Visit us, Order on WhatsApp',
             'WhatsApp a shopping list',
             'Aisles as categories, no prices, brands or delivery promises the data does not give.',
             ('warm', 'bento', 'swiss')),
    Industry('real_estate', 'Real estate', 'Nyumba na viwanja',
             ('real estate', 'estate agent', 'property', 'properties', 'housing'),
             'Home, Properties (by type), Sell or let with us, About, Contact',
             'WhatsApp to ask about available properties',
             'Property types (houses, plots, apartments, offices) to ask about, never listings or prices.',
             ('editorial', 'swiss', 'cinematic')),
    Industry('logistics', 'Logistics and transport', 'Usafirishaji na mizigo',
             ('logistic*', 'transport*', 'courier', 'freight', 'clearing', 'moving', 'cargo', 'shipping',
              'delivery', 'truck'),
             'Home, Services, How it works, Coverage, About, Contact',
             'WhatsApp to ask for a quote',
             'No invented routes, fleet sizes, clients or delivery times.',
             ('swiss', 'industrial', 'showroom')),
    Industry('creative', 'Printing, media or digital agency', 'Uchapishaji, matangazo na media',
             ('print*', 'advertising', 'marketing', 'media', 'design', 'it service', 'software',
              'branding', 'photograph*', 'studio'),
             'Home, Services, Work types, How we work, About, Contact',
             'WhatsApp to start a job',
             'Show kinds of work, never invented portfolio clients.',
             ('bento', 'swiss', 'showroom')),
    Industry('events', 'Events and weddings', 'Sherehe na harusi',
             ('event', 'wedding', 'catering', 'party', 'tent', 'decoration'),
             'Home, Services, Celebrations, Gallery, Plan with us',
             'WhatsApp to check a date',
             'No invented past events, couples or packages with prices.',
             ('cinematic', 'editorial', 'warm')),
    Industry('faith', 'Church or faith community', 'Kanisa na jumuiya ya imani',
             ('church', 'place of worship', 'mosque', 'ministr*', 'parish', 'cathedral'),
             'Home, About, Services and gatherings, Ministries, Visit us, Contact',
             'WhatsApp or call to ask about gatherings',
             'No invented service times, leaders or ministries.',
             ('cinematic', 'calm', 'editorial')),
    Industry('agro', 'Agriculture and agro supplies', 'Kilimo na pembejeo',
             ('agricultur*', 'agro*', 'farm*', 'seed', 'fertili*', 'agrovet', 'irrigation', 'poultry'),
             'Home, Products (by category), For farmers, Visit us, Order on WhatsApp',
             'WhatsApp to ask what is available',
             'Categories (seeds, fertiliser, crop protection, tools), no product names or prices.',
             ('warm', 'industrial', 'swiss')),
    Industry('office', 'Professional services', 'Huduma za kitaalamu (ofisi)',
             ('lawyer', 'legal', 'attorney', 'law firm', 'advocate*', 'account*', 'tax',
              'consult*', 'insurance', 'financ*', 'bank', 'architect*', 'office', 'company',
              'professional service', 'agency', 'supplier', 'b2b'),
             'Home, Services, How we work, About, Contact',
             'WhatsApp or call to book a meeting',
             'No invented qualifications, registrations, years or clients.',
             ('swiss', 'editorial', 'calm')),
)
DEFAULT_INDUSTRY = Industry(
    'general', 'Local business', 'Biashara nyingine', (),
    'Home, Services or products, How it works, About, Contact',
    'WhatsApp to ask a question',
    'Describe what they offer only at the level the data gives.',
    ('swiss', 'bento', 'warm'))


def _norm(text):
    return ' ' + re.sub(r'[^a-z0-9]+', ' ', (text or '').lower()).strip() + ' '


def _match(text):
    t = _norm(text)
    if not t.strip():
        return None
    for ind in INDUSTRIES:
        for w in ind.words:
            pat = (r'\s' + re.escape(w[:-1]) if w.endswith('*')          # mwanzo wa neno
                   else r'\s' + re.escape(w) + r'(?:s|es)?\s')           # neno zima
            if re.search(pat, t):
                return ind
    return None


def industry_for(lead):
    """Category kwanza; ikishindwa, jina la biashara; vinginevyo 'general'."""
    return (_match(lead.get('category')) or _match(lead.get('business_name'))
            or DEFAULT_INDUSTRY)


def _seed(lead):
    raw = str(lead.get('id') or lead.get('business_name') or '')
    return int(hashlib.sha256(raw.encode('utf-8')).hexdigest()[:12], 16)


def choose(lead, style_key=''):
    """(industry, style, palette). Lead ileile -> mtindo uleule, isipokuwa `style_key`."""
    ind = industry_for(lead)
    seed = _seed(lead)
    style = STYLE_BY_KEY.get(style_key or '') or STYLE_BY_KEY[ind.styles[seed % len(ind.styles)]]
    palette = style.palettes[(seed // 7) % len(style.palettes)]
    return ind, style, palette


def options_for(lead, style_key=''):
    """Kwa ukurasa wa lead: mitindo yote 8, inayofaa aina hii kwanza."""
    ind, chosen, _ = choose(lead, style_key)
    first = [STYLE_BY_KEY[k] for k in ind.styles]
    rest = [s for s in STYLES if s.key not in ind.styles]
    return [{'key': s.key, 'name': s.name, 'name_sw': s.name_sw, 'fits': s.key in ind.styles,
             'chosen': s.key == chosen.key} for s in first + rest]


def direction_block(lead, style_key=''):
    ind, style, (pal_name, pal) = choose(lead, style_key)
    return '\n'.join([
        '## DESIGN DIRECTION FOR THIS BUSINESS (JamiiTek chose it; follow it)',
        '',
        f'JamiiTek gives every business its own look, so that no two sites from this brief look alike. '
        f'This business is a **{ind.label}**, and its site uses the **{style.name}** direction. '
        f'Where anything above describes a fixed hero, header, menu, layout, page list or set of sections, '
        f'this direction replaces it. Every other rule above still applies in full: the language question, '
        f'mobile first, no sideways scrolling, image sizes, speed, accessibility, honest data only, '
        f'working contact links and the ZIP format.',
        '',
        f'- Mood: {style.mood}',
        f'- Hero: {style.hero}',
        f'- Header and phone menu: {style.menu} Whatever the pattern, it must open and close by button, '
        f'backdrop or Escape, lock the page behind it, move focus in and back, and use aria-expanded.',
        f'- Fonts (Google Fonts): {style.fonts}',
        f'- Colours ({pal_name}): {pal}. Keep text contrast at WCAG AA or better.',
        f'- Section rhythm: {style.rhythm}',
        f'- Signature details and motion: {style.signature} Respect prefers-reduced-motion.',
        f'- Avoid in this direction: {style.avoid}',
        '',
        f'For a {ind.label.lower()}:',
        f'- Pages: {ind.pages}. Adjust only if the data clearly calls for it.',
        f'- Primary action: {ind.action}.',
        f'- Content: {ind.notes}',
        '',
        'Premium bar: this must look like a 2026 award-winning site, not a template. Big confident type, '
        'a clear grid, real white space, one striking idea in the hero that suits this direction, and '
        'motion that feels smooth and expensive. Do not fall back to the usual look of AI-made sites '
        '(a centred headline with two buttons on a stock photo, three identical icon cards, a purple-blue '
        'gradient) unless this direction asks for it.',
    ])
