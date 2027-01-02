"""
Kurasa za huduma kwa ajili ya Google (landing pages) — EN + SW.

Kila huduma ina ukurasa wake unaolenga maneno ambayo wateja Tanzania
wanayatafuta ("website design Tanzania", "kutengeneza website", "WhatsApp
chatbot Tanzania", "WiFi hotspot billing system" n.k.). Kabla ya hapa huduma
zote zilikuwa ukurasa mmoja (/service/), kwa hiyo Google haikuwa na ukurasa
mahususi wa kuonyesha kwa kila utafutaji.

Bei hazijaandikwa hapa moja kwa moja: zinatoka kwenye vyanzo vyake
(apps/profile_brochure.py, SubscriptionPlan ya JamiiBot).
"""
from apps.profile_brochure import DEFAULT_PACKAGES, TEMPLATE_HOSTING_PER_MONTH, WEBSITE_FROM

TEMPLATE_FROM = DEFAULT_PACKAGES[0]['price']
SYSTEM_FROM = DEFAULT_PACKAGES[2]['price']
APP_FROM = DEFAULT_PACKAGES[3]['price']

WIFI_URL = "https://wifi.jamiitek.co.tz/"
WIFI_SIGNUP = "https://wifi.jamiitek.co.tz/jisajili/"

# JamiiKadi (repo Barackwilliam/card): huduma tofauti yenye Render na DB yake.
# Subdomain ni pendekezo (Jan 2 2027); ukurasa usiunganishwe kabla haijawa hewani.
KADI_URL = "https://kadi.jamiitek.co.tz/"
KADI_SIGNUP = "https://kadi.jamiitek.co.tz/jisajili/"
KADI_FREE_GUESTS = 10      # = Harusi.RASIMU_WAGENI_MAX kule card
KADI_FROM = 20_000         # kifurushi cha bei ndogo (Kifurushi "kadi"); PENDEKEZO, mmiliki athibitishe
# False mpaka kadi.jamiitek.co.tz iwe hewani (mmiliki Jan 2 2027: "Badilisha kwa sasa"):
# kitufe kinaelekeza /get-started/ na link za kadi.jamiitek.co.tz hazionyeshwi. Ikifunguka, weka True.
KADI_LIVE = False


def _tzs(n):
    return f"TZS {n:,}"


# key -> lugha -> maudhui. 'slug' ndiyo sehemu ya mwisho ya URL.
PAGES = {
    'website': {
        'en': {
            'slug': 'website-design-tanzania',
            'name': 'Website Design & Development',
            'title': 'Website Design Company in Dar es Salaam, Tanzania | JamiiTek',
            'desc': (f'Professional website design in Tanzania from {_tzs(WEBSITE_FROM)}. '
                     'Mobile-first, English & Kiswahili, SEO-ready, hosting and .co.tz domain. '
                     'JamiiTek, Dar es Salaam.'),
            'h1': 'Website design and development in Tanzania',
            'lead': ('We design and build fast, mobile-first websites for businesses, schools, NGOs '
                     'and tour companies across Tanzania, from our base in Dar es Salaam.'),
            'points': [
                ('Built for phones first', 'Most of your customers will open your site on a phone. '
                 'We design for that screen first and keep pages light so they load on 3G.'),
                ('English and Kiswahili', 'Your site can speak both languages, so local customers '
                 'and visitors from abroad both understand you.'),
                ('Ready for Google', 'Clean titles, descriptions, a sitemap and structured data are '
                 'part of every build, so search engines can find and understand your pages.'),
                ('Hosting, domain and email', 'We register your .co.tz or .com domain, host the site '
                 'with SSL and backups, and set up email at your own domain.'),
            ],
            'price_rows': [
                ('Ready-made template website', f'from {_tzs(TEMPLATE_FROM)}, first year of hosting free, then {_tzs(TEMPLATE_HOSTING_PER_MONTH)} a month'),
                ('Custom website', f'from {_tzs(WEBSITE_FROM)}'),
                ('Custom system (school, loans, stock, booking)', f'from {_tzs(SYSTEM_FROM)}'),
            ],
            'faqs': [
                ('How much does a website cost in Tanzania?',
                 f'At JamiiTek a ready-made template website starts from {_tzs(TEMPLATE_FROM)} and a '
                 f'custom website starts from {_tzs(WEBSITE_FROM)}. Larger systems are priced after '
                 'a short conversation about what you need.'),
                ('How long does it take to build a website?',
                 'A template website can be online in a few days. A custom website usually takes '
                 'two to four weeks, depending on how many pages and features it has.'),
                ('Do you register .co.tz domains?',
                 'Yes. We register .co.tz, .tz and .com domains and connect them to your website and email.'),
                ('Can I update the website myself?',
                 'Yes. Custom websites come with a dashboard where you can change text, photos and prices.'),
            ],
            'cta': 'Get a website quote',
        },
        'sw': {
            'slug': 'kutengeneza-website-tanzania',
            'name': 'Kutengeneza Website',
            'title': 'Kutengeneza Website Tanzania — Bei na Huduma | JamiiTek Dar es Salaam',
            'desc': (f'Tunatengeneza website za kitaalamu Tanzania kuanzia {_tzs(WEBSITE_FROM)}. '
                     'Zinafaa simu, Kiswahili na Kiingereza, tayari kwa Google, pamoja na hosting na domain.'),
            'h1': 'Kutengeneza website Tanzania',
            'lead': ('Tunabuni na kutengeneza website za haraka zinazofaa simu kwa biashara, shule, '
                     'taasisi na kampuni za utalii Tanzania nzima, kutoka Dar es Salaam.'),
            'points': [
                ('Zinafaa simu kwanza', 'Wateja wako wengi watafungua website kwa simu. Tunaanza na '
                 'skrini ya simu na kuweka kurasa nyepesi ili zifunguke haraka hata kwa 3G.'),
                ('Kiswahili na Kiingereza', 'Website yako inaweza kuwa na lugha zote mbili, kwa wateja '
                 'wa hapa nyumbani na wageni kutoka nje.'),
                ('Tayari kwa Google', 'Kila website inakuja na vichwa, maelezo, sitemap na structured '
                 'data, ili Google iweze kuipata na kuielewa.'),
                ('Hosting, domain na email', 'Tunakusajilia domain ya .co.tz au .com, tunaweka website '
                 'hewani na SSL na backup, na tunakuwekea email ya jina la kampuni yako.'),
            ],
            'price_rows': [
                ('Website ya template', f'kuanzia {_tzs(TEMPLATE_FROM)}, hosting bure mwaka wa kwanza, kisha {_tzs(TEMPLATE_HOSTING_PER_MONTH)} kwa mwezi'),
                ('Website kamili (custom)', f'kuanzia {_tzs(WEBSITE_FROM)}'),
                ('Mfumo maalum (shule, mikopo, stoo, booking)', f'kuanzia {_tzs(SYSTEM_FROM)}'),
            ],
            'faqs': [
                ('Bei ya kutengeneza website Tanzania ni kiasi gani?',
                 f'JamiiTek, website ya template inaanzia {_tzs(TEMPLATE_FROM)} na website kamili '
                 f'inaanzia {_tzs(WEBSITE_FROM)}. Mifumo mikubwa zaidi tunaipangia bei baada ya '
                 'mazungumzo mafupi kuhusu unachohitaji.'),
                ('Inachukua muda gani kutengeneza website?',
                 'Website ya template inaweza kuwa hewani ndani ya siku chache. Website kamili kwa '
                 'kawaida inachukua wiki mbili hadi nne, kutegemea idadi ya kurasa na vipengele.'),
                ('Mnasajili domain za .co.tz?',
                 'Ndiyo. Tunasajili domain za .co.tz, .tz na .com na kuziunganisha na website na email yako.'),
                ('Naweza kubadilisha website mwenyewe?',
                 'Ndiyo. Website kamili inakuja na dashboard ya kubadilisha maandishi, picha na bei.'),
            ],
            'cta': 'Pata bei ya website',
        },
    },
    'app': {
        'en': {
            'slug': 'mobile-app-development-tanzania',
            'name': 'Mobile App Development',
            'title': 'Mobile App Developers in Tanzania — Android & iOS | JamiiTek',
            'desc': (f'Android and iOS app development in Tanzania from {_tzs(APP_FROM)}. One app for '
                     'both stores, connected to your system and mobile money. JamiiTek, Dar es Salaam.'),
            'h1': 'Mobile app development in Tanzania',
            'lead': ('We build Android and iOS apps for Tanzanian businesses: delivery and logistics, '
                     'shops and point of sale, faith and media apps, and apps that sit on top of your '
                     'existing system.'),
            'points': [
                ('One app, both stores', 'We build with Flutter, so one codebase runs on Android and '
                 'iPhone and costs you less to build and to keep up to date.'),
                ('Connected to your system', 'Your app talks to your website, stock or customer system, '
                 'so data stays in one place.'),
                ('Mobile money and notifications', 'Customers can pay with mobile money and get push '
                 'notifications when something changes.'),
                ('Published for you', 'We prepare the store listing and publish the app to Google Play '
                 'and the App Store.'),
            ],
            'price_rows': [
                ('Mobile app (Android & iOS)', f'from {_tzs(APP_FROM)}'),
                ('App with a custom back-office system', 'priced after a short call'),
            ],
            'faqs': [
                ('How much does it cost to build an app in Tanzania?',
                 f'At JamiiTek a mobile app starts from {_tzs(APP_FROM)} as a one-time payment. The final '
                 'price depends on the screens, the back-office and the payments it needs.'),
                ('Do you build for both Android and iPhone?',
                 'Yes. We use Flutter, so the same app runs on Android and iOS.'),
                ('Can the app take mobile money payments?',
                 'Yes. We connect apps to mobile money and card payments through a payment gateway.'),
                ('How long does an app take?',
                 'A first version usually takes four to eight weeks, depending on its size.'),
            ],
            'cta': 'Talk about your app',
        },
        'sw': {
            'slug': 'kutengeneza-app-tanzania',
            'name': 'Kutengeneza App za Simu',
            'title': 'Kutengeneza App za Simu Tanzania — Android & iOS | JamiiTek',
            'desc': (f'Tunatengeneza app za Android na iOS Tanzania kuanzia {_tzs(APP_FROM)}. App moja kwa '
                     'maduka yote mawili, imeunganishwa na mfumo wako na malipo ya simu.'),
            'h1': 'Kutengeneza app za simu Tanzania',
            'lead': ('Tunatengeneza app za Android na iOS kwa biashara za Kitanzania: usafirishaji, maduka '
                     'na POS, app za dini na habari, na app zinazounganishwa na mfumo ulio nao tayari.'),
            'points': [
                ('App moja, maduka yote mawili', 'Tunatumia Flutter, kwa hiyo app moja inafanya kazi '
                 'Android na iPhone, na gharama ya kuitengeneza na kuitunza inapungua.'),
                ('Imeunganishwa na mfumo wako', 'App inazungumza na website, stoo au mfumo wa wateja '
                 'wako, ili taarifa zikae sehemu moja.'),
                ('Malipo ya simu na arifa', 'Wateja wanalipa kwa simu na wanapata arifa '
                 '(notifications) kitu kikibadilika.'),
                ('Tunaipakia kwa ajili yako', 'Tunaandaa maelezo ya app na kuipakia Google Play na App Store.'),
            ],
            'price_rows': [
                ('App ya simu (Android & iOS)', f'kuanzia {_tzs(APP_FROM)}'),
                ('App pamoja na mfumo wa ofisini', 'bei baada ya mazungumzo mafupi'),
            ],
            'faqs': [
                ('Gharama ya kutengeneza app Tanzania ni kiasi gani?',
                 f'JamiiTek, app ya simu inaanzia {_tzs(APP_FROM)} kwa malipo ya mara moja. Bei ya mwisho '
                 'inategemea idadi ya skrini, mfumo wa ofisini na malipo yanayohitajika.'),
                ('Mnatengeneza app za Android na iPhone?',
                 'Ndiyo. Tunatumia Flutter, kwa hiyo app ileile inafanya kazi Android na iOS.'),
                ('App inaweza kupokea malipo ya simu?',
                 'Ndiyo. Tunaunganisha app na malipo ya simu na kadi kupitia payment gateway.'),
                ('App inachukua muda gani?',
                 'Toleo la kwanza kwa kawaida linachukua wiki nne hadi nane, kutegemea ukubwa wake.'),
            ],
            'cta': 'Tuongee kuhusu app yako',
        },
    },
    'chatbot': {
        'en': {
            'slug': 'whatsapp-chatbot-tanzania',
            'name': 'WhatsApp Chatbot',
            'title': 'WhatsApp Chatbot for Business in Tanzania — Swahili & English | JamiiTek',
            'desc': ('JamiiBot is an AI WhatsApp chatbot for Tanzanian businesses. It answers customers in '
                     'Kiswahili and English, day and night. Free to start, upgrade when you need more.'),
            'h1': 'WhatsApp chatbot for businesses in Tanzania',
            'lead': ('JamiiBot answers your customers on WhatsApp in Kiswahili and English, any time of day, '
                     'and hands the chat to you when a person is needed.'),
            'points': [
                ('Speaks Kiswahili', 'Your customers write the way they talk. JamiiBot understands and '
                 'replies in Kiswahili and English.'),
                ('Knows your business', 'You give it your prices, products and opening hours, and it '
                 'answers from that information.'),
                ('Works at 2am', 'Customers get an answer even when your shop is closed, so you lose fewer sales.'),
                ('Hands over to you', 'When a customer needs a person, the chat comes to you on your phone.'),
            ],
            'price_rows': [],   # zinajazwa na view kutoka SubscriptionPlan
            'faqs': [
                ('What is a WhatsApp chatbot?',
                 'It is a program connected to your WhatsApp number that replies to customers automatically, '
                 'using information about your business.'),
                ('Does JamiiBot understand Kiswahili?',
                 'Yes. JamiiBot reads and replies in Kiswahili and English.'),
                ('Can I try it before paying?',
                 'Yes. Every new bot starts on the Free plan, and you upgrade only when you need WhatsApp or more messages.'),
                ('Will I still be able to reply myself?',
                 'Yes. You can take over any conversation, and the bot hands chats to you when a person is needed.'),
            ],
            'cta': 'Try JamiiBot free',
        },
        'sw': {
            'slug': 'chatbot-ya-whatsapp-tanzania',
            'name': 'Chatbot ya WhatsApp',
            'title': 'Chatbot ya WhatsApp kwa Biashara Tanzania — Kiswahili | JamiiTek',
            'desc': ('JamiiBot ni chatbot ya AI ya WhatsApp kwa biashara Tanzania. Inawajibu wateja kwa '
                     'Kiswahili na Kiingereza mchana na usiku. Anza bure, boresha ukihitaji zaidi.'),
            'h1': 'Chatbot ya WhatsApp kwa biashara Tanzania',
            'lead': ('JamiiBot inawajibu wateja wako WhatsApp kwa Kiswahili na Kiingereza wakati wowote, '
                     'na inakuletea mazungumzo pale mtu anapohitajika.'),
            'points': [
                ('Inaongea Kiswahili', 'Wateja wanaandika kama wanavyoongea. JamiiBot inaelewa na '
                 'kujibu kwa Kiswahili na Kiingereza.'),
                ('Inaijua biashara yako', 'Unaipa bei, bidhaa na saa za kazi, nayo inajibu kutoka kwenye taarifa hizo.'),
                ('Inafanya kazi hata saa 8 usiku', 'Wateja wanapata jibu hata duka likiwa limefungwa, '
                 'kwa hiyo unapoteza mauzo machache.'),
                ('Inakuachia wewe', 'Mteja akihitaji mtu, mazungumzo yanakuja kwenye simu yako.'),
            ],
            'price_rows': [],
            'faqs': [
                ('Chatbot ya WhatsApp ni nini?',
                 'Ni programu iliyounganishwa na namba yako ya WhatsApp inayowajibu wateja yenyewe, '
                 'kwa kutumia taarifa za biashara yako.'),
                ('JamiiBot inaelewa Kiswahili?',
                 'Ndiyo. JamiiBot inasoma na kujibu kwa Kiswahili na Kiingereza.'),
                ('Naweza kujaribu kabla ya kulipa?',
                 'Ndiyo. Kila bot mpya inaanza kwenye kifurushi cha Bure, na unaboresha pale tu unapohitaji WhatsApp au jumbe zaidi.'),
                ('Nitaweza kujibu mwenyewe pia?',
                 'Ndiyo. Unaweza kuchukua mazungumzo yoyote, na bot inakuachia pale mtu anapohitajika.'),
            ],
            'cta': 'Jaribu JamiiBot bure',
        },
    },
    'wifi': {
        'en': {
            'slug': 'wifi-hotspot-billing-system-tanzania',
            'name': 'WiFi Hotspot Billing System',
            'title': 'WiFi Hotspot Billing System for MikroTik in Tanzania | JamiiLite 5G',
            'desc': ('JamiiLite 5G: WiFi hotspot billing for MikroTik owners in Tanzania. Customers pay by '
                     'mobile money, get a voucher instantly and are cut off when time ends. Try free for 30 days.'),
            'h1': 'WiFi hotspot billing system for MikroTik in Tanzania',
            'lead': ('JamiiLite 5G lets you sell WiFi by the hour, day or week. Customers pay by mobile '
                     'money, get connected instantly, and are disconnected automatically when their time runs out.'),
            'points': [
                ('Pay by mobile money', 'Customers pick a package and pay from their phone. No cash, '
                 'no one needed at the counter.'),
                ('Vouchers issued automatically', 'A voucher is created the moment payment arrives, with '
                 'its own time and speed limit.'),
                ('No password sharing', 'Each voucher works only on the number of devices you allow.'),
                ('See and restart your routers', 'Check which MikroTik routers are online and restart them '
                 'remotely from your dashboard.'),
            ],
            'price_rows': [('Free trial', '30 days'), ('After the trial', 'TZS 10,000 / month')],
            'faqs': [
                ('What is a WiFi hotspot billing system?',
                 'It is software that sells internet access on your WiFi: customers pay, get a voucher and '
                 'are connected for the time they bought.'),
                ('Which routers does JamiiLite 5G work with?',
                 'JamiiLite 5G works with MikroTik routers.'),
                ('How do customers pay?',
                 'Customers pay by mobile money from their phone and the voucher is issued automatically.'),
                ('Can I try it first?',
                 'Yes. You can create an account and use JamiiLite 5G free for 30 days, then it costs TZS 10,000 a month.'),
            ],
            'cta': 'Start free for 30 days',
        },
        'sw': {
            'slug': 'mfumo-wa-wifi-hotspot-tanzania',
            'name': 'Mfumo wa WiFi Hotspot',
            'title': 'Mfumo wa Kuuza WiFi (Hotspot Billing) kwa MikroTik Tanzania | JamiiLite 5G',
            'desc': ('JamiiLite 5G: mfumo wa kuuza WiFi kwa wenye router za MikroTik Tanzania. Mteja analipa '
                     'kwa simu, anapata vocha papo hapo na anakatwa muda ukiisha. Jaribu bure siku 30.'),
            'h1': 'Mfumo wa kuuza WiFi (hotspot billing) kwa MikroTik Tanzania',
            'lead': ('JamiiLite 5G inakuwezesha kuuza WiFi kwa saa, siku au wiki. Mteja analipa kwa simu, '
                     'anaunganishwa papo hapo, na anakatwa mwenyewe muda wake ukiisha.'),
            'points': [
                ('Malipo kwa simu', 'Mteja anachagua kifurushi na kulipa kwa simu yake. Hakuna pesa taslimu, '
                 'hakuna haja ya mtu kaunta.'),
                ('Vocha zinatoka zenyewe', 'Vocha inatengenezwa malipo yakiingia tu, na muda na kasi yake.'),
                ('Hakuna kushirikiana password', 'Kila vocha inafanya kazi kwenye idadi ya vifaa unayoruhusu tu.'),
                ('Ona na washa upya router', 'Angalia router zipi za MikroTik ziko hewani na uziwashe upya '
                 'ukiwa mbali kupitia dashboard.'),
            ],
            'price_rows': [('Majaribio bure', 'siku 30'), ('Baada ya majaribio', 'TZS 10,000 / mwezi')],
            'faqs': [
                ('Mfumo wa hotspot billing ni nini?',
                 'Ni programu inayouza intaneti kwenye WiFi yako: mteja analipa, anapata vocha na anaunganishwa '
                 'kwa muda aliolipia.'),
                ('JamiiLite 5G inafanya kazi na router gani?',
                 'JamiiLite 5G inafanya kazi na router za MikroTik.'),
                ('Wateja wanalipaje?',
                 'Wateja wanalipa kwa simu na vocha inatoka yenyewe.'),
                ('Naweza kujaribu kwanza?',
                 'Ndiyo. Unaweza kufungua akaunti na kutumia JamiiLite 5G bure kwa siku 30, kisha ni TZS 10,000 kwa mwezi.'),
            ],
            'cta': 'Anza bure siku 30',
        },
    },
    'kadi': {
        'en': {
            'slug': 'digital-wedding-cards-tanzania',
            'name': 'JamiiKadi: Event Cards & Guests',
            'title': 'Digital Wedding Cards & Guest List on WhatsApp in Tanzania | JamiiKadi',
            'desc': ('JamiiKadi by JamiiTek: a card with each guest\'s name, sent on WhatsApp from your committee\'s '
                     'own number, with pledges, payments and reminders in one place. Weddings, send-offs and more.'),
            'h1': 'Digital wedding cards and guest list for event committees in Tanzania',
            'lead': ('JamiiKadi makes a card with each guest\'s name, sends it on WhatsApp from your committee\'s '
                     'own number, and keeps every pledge and payment in one place until the big day.'),
            'points': [
                ('A card for every guest', 'Upload your guest list once and JamiiKadi puts each guest\'s name on '
                 'their own card, ready to send.'),
                ('Sent from your own number', 'Cards, reminders and thank-you messages go out on WhatsApp from the '
                 'committee\'s own number, so guests know who is writing.'),
                ('Pledges and payments in one place', 'Record pledges and payments by M-Pesa, Mixx, Airtel, HaloPesa, '
                 'bank or cash, and see who still has a balance.'),
                ('Reminders go out on their own', 'Guests who still have a balance get a polite reminder, and '
                 'everyone who pays gets a thank-you message. You can print a PDF report at any time.'),
            ],
            'price_rows': [
                ('Try it free', f'up to {KADI_FREE_GUESTS} guests'),
                ('Packages per event', f'from {_tzs(KADI_FROM)}'),
                ('Works for', 'weddings, send-offs, kitchen parties, graduations, fundraisers'),
            ],
            'faqs': [
                ('What is JamiiKadi?',
                 'JamiiKadi is a JamiiTek service for event committees. It makes a card for each guest, sends it '
                 'on WhatsApp and keeps track of pledges and payments.'),
                ('Can I try it before paying?',
                 f'Yes. You can open an account and add up to {KADI_FREE_GUESTS} guests free. You pay for a package '
                 'when you are ready to send cards on WhatsApp.'),
                ('Are messages sent from my own WhatsApp number?',
                 'Yes. The committee connects its own WhatsApp number, and cards and reminders go out from it.'),
                ('Is it only for weddings?',
                 'No. It works for weddings, send-offs, kitchen parties, graduations, fundraisers and other events.'),
            ],
            'cta': 'Start free',
        },
        'sw': {
            'slug': 'kadi-za-harusi-tanzania',
            'name': 'JamiiKadi: Kadi na Wageni',
            'title': 'Kadi za Harusi za Kidijitali na Orodha ya Wageni kwa WhatsApp Tanzania | JamiiKadi',
            'desc': ('JamiiKadi ya JamiiTek: kadi yenye jina la kila mgeni, inatumwa WhatsApp kwa namba ya kamati '
                     'yenyewe, pamoja na ahadi, malipo na vikumbusho sehemu moja. Harusi, send-off na mengineyo.'),
            'h1': 'Kadi za harusi za kidijitali na orodha ya wageni kwa kamati Tanzania',
            'lead': ('JamiiKadi inatengeneza kadi yenye jina la kila mgeni, inaituma WhatsApp kwa namba ya kamati '
                     'yenyewe, na inahifadhi kila ahadi na malipo sehemu moja hadi siku ya sherehe.'),
            'points': [
                ('Kadi kwa kila mgeni', 'Unapakia orodha ya wageni mara moja na JamiiKadi inaweka jina la kila mgeni '
                 'kwenye kadi yake, tayari kutumwa.'),
                ('Inatumwa kwa namba yenu', 'Kadi, vikumbusho na ujumbe wa shukrani vinatoka WhatsApp kwa namba ya '
                 'kamati yenyewe, kwa hiyo mgeni anajua nani anamwandikia.'),
                ('Ahadi na malipo sehemu moja', 'Andika ahadi na malipo ya M-Pesa, Mixx, Airtel, HaloPesa, benki au '
                 'taslimu, na uone nani bado ana salio.'),
                ('Vikumbusho vinajituma vyenyewe', 'Mgeni mwenye salio anapata kikumbusho cha heshima, na kila '
                 'anayelipa anapata ujumbe wa shukrani. Unaweza kuchapisha ripoti ya PDF wakati wowote.'),
            ],
            'price_rows': [
                ('Jaribu bure', f'hadi wageni {KADI_FREE_GUESTS}'),
                ('Vifurushi kwa kila tukio', f'kuanzia {_tzs(KADI_FROM)}'),
                ('Inafaa kwa', 'harusi, send-off, kitchen party, mahafali, harambee'),
            ],
            'faqs': [
                ('JamiiKadi ni nini?',
                 'JamiiKadi ni huduma ya JamiiTek kwa kamati za shughuli. Inatengeneza kadi ya kila mgeni, inaituma '
                 'WhatsApp na inafuatilia ahadi na malipo.'),
                ('Naweza kujaribu kabla ya kulipa?',
                 f'Ndiyo. Unaweza kufungua akaunti na kuweka hadi wageni {KADI_FREE_GUESTS} bure. Unalipia kifurushi '
                 'ukiwa tayari kutuma kadi kwa WhatsApp.'),
                ('Ujumbe unatoka kwa namba yangu ya WhatsApp?',
                 'Ndiyo. Kamati inaunganisha namba yake ya WhatsApp, na kadi na vikumbusho vinatoka kwa namba hiyo.'),
                ('Ni kwa harusi tu?',
                 'Hapana. Inafaa harusi, send-off, kitchen party, mahafali, harambee na shughuli nyingine.'),
            ],
            'cta': 'Anza bure',
        },
    },
}

# Njia za URL kwa kila lugha
PREFIX = {'en': '/services/', 'sw': '/sw/huduma/'}

# slug -> (key, lang), kwa view
BY_SLUG = {PAGES[k][lang]['slug']: (k, lang) for k in PAGES for lang in ('en', 'sw')}


def page_url(key, lang):
    return f"{PREFIX[lang]}{PAGES[key][lang]['slug']}/"


def all_pages():
    """(key, lang) zote — kwa sitemap."""
    return [(k, lang) for k in PAGES for lang in ('en', 'sw')]
