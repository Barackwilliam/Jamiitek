"""Lugha ya dashboard ya JamiiBot: English au Kiswahili (kitufe cha EN/SW).

JamiiBot inauzwa pia nje ya Tanzania, kwa hiyo usajili na dashboard vina
lugha mbili. Kiolezo kinaandika maandishi kwa English:

    {% load jb_i18n %}{% t "Upgrade plan" %}

na mteja aliyechagua Kiswahili anaona tafsiri iliyo hapa chini. Maandishi
yasiyo na tafsiri yanabaki English (hayavunjiki).

Lugha inachaguliwa hivi (ya kwanza inayopatikana):
  1. kitufe cha EN/SW (session `jb_lang`)
  2. `ChatbotClient.ui_language` (mmiliki aliyeingia)
  3. mgeni: Cloudflare `CF-IPCountry: TZ` au browser ya Kiswahili -> sw,
     vinginevyo English (wageni wa nje wanaanza na English).
"""
SESSION_KEY = 'jb_lang'
LANGS = ('en', 'sw')

SW = {
    # ── Menyu ya pembeni ──
    'Dashboard': 'Dashibodi',
    'Conversations': 'Mazungumzo',
    'Inbox': 'Inbox',
    'Visitors': 'Wageni',
    'Tickets': 'Tiketi',
    'Contacts': 'Wateja',
    'Deals': 'Mauzo',
    'Reports': 'Ripoti',
    'Products': 'Bidhaa',
    'Orders': 'Oda',
    'Appointments': 'Miadi',
    'Knowledge': 'Maarifa',
    'Bot Settings': 'Mipangilio ya Bot',
    'Add to Website': 'Weka kwenye Tovuti',
    'Connect WhatsApp': 'Unganisha WhatsApp',
    'Billing': 'Malipo',
    'Billing & Plan': 'Malipo na Kifurushi',
    'My Bots': 'Bot Zangu',
    'Team': 'Timu',
    'Account': 'Akaunti',
    'Sign out': 'Toka',
    'Sign Out': 'Toka',
    'Overview': 'Muhtasari',
    'Bot Knowledge': 'Maarifa ya Bot',
    'Configure Bot': 'Sanidi Bot',
    'Setup Wizard': 'Hatua za Kuanza',
    'Bot Setup': 'Kuanzisha Bot',
    'Complete Setup': 'Kamilisha Kuanzisha',
    'Needs a higher plan': 'Inahitaji kifurushi cha juu',
    'Language': 'Lugha',
    # ── Vifurushi na malipo ──
    'Plans': 'Vifurushi',
    'Choose a plan': 'Chagua kifurushi',
    'Current plan': 'Kifurushi cha sasa',
    'Your plan': 'Kifurushi chako',
    'Free': 'Bure',
    'per month': 'kwa mwezi',
    '/mo': '/mwezi',
    'messages a month': 'jumbe kwa mwezi',
    'Messages used': 'Jumbe zilizotumika',
    'Extra messages': 'Jumbe za ziada',
    'Renews': 'Inaisha',
    'Never': 'Haiishi',
    'Select': 'Chagua',
    'Selected': 'Imechaguliwa',
    'Billing period': 'Muda wa malipo',
    '1 month': 'Mwezi 1',
    '3 months (5% off)': 'Miezi 3 (punguzo 5%)',
    '6 months (10% off)': 'Miezi 6 (punguzo 10%)',
    '12 months (pay 10, get 12)': 'Miezi 12 (lipa 10, pata 12)',
    'Pay Online — Instant': 'Lipa Mtandaoni — Papo Hapo',
    'Pay': 'Lipa',
    'Now': 'Sasa',
    'Pay by card (Visa, Mastercard). Your plan starts the moment payment clears.':
        'Lipa kwa kadi (Visa, Mastercard). Kifurushi kinaanza malipo yakikamilika.',
    'Card · M-Pesa · Airtel Money · Tigo Pesa · Halopesa.': 'Kadi · M-Pesa · Airtel Money · Tigo Pesa · Halopesa.',
    'Your bot activates the moment payment clears — no waiting, no verification.':
        'Bot yako inawaka malipo yakikamilika — bila kusubiri uthibitisho.',
    'Prefer to pay by M-Pesa or bank transfer?': 'Unapenda kulipa kwa M-Pesa au benki?',
    'Buy extra messages': 'Nunua jumbe za ziada',
    'Extra messages never expire. They are used after your monthly messages run out.':
        'Jumbe za ziada haziishi muda. Zinatumika baada ya jumbe za mwezi kwisha.',
    'messages': 'jumbe',
    'Buy': 'Nunua',
    'Payment history': 'Historia ya malipo',
    'You have used all your messages for this month. Your bot is not answering with AI until you upgrade or buy extra messages.':
        'Umetumia jumbe zote za mwezi huu. Bot haijibu kwa AI mpaka upandishe kifurushi au ununue jumbe za ziada.',
    'Invite a friend': 'Mkaribishe rafiki',
    'is on a higher plan': 'iko kwenye kifurushi cha juu',
    'It comes with the': 'Inakuja na kifurushi cha',
    'plan': '',
    'a month': 'kwa mwezi',
    'and every plan above it.': 'na vifurushi vyote vya juu yake.',
    "You're on": 'Uko kwenye',
    'now.': 'sasa.',
    'See plans': 'Angalia vifurushi',
    'Choose a bigger plan to use it.': 'Chagua kifurushi kikubwa zaidi kuitumia.',
    # ── Usajili na kuingia ──
    'Free plan': 'Kifurushi cha Bure',
    'Free to start · Upgrade when you need more': 'Anza bure · Boresha ukihitaji zaidi',
    'Create my free account': 'Fungua akaunti yangu ya bure',
    'Your bot is ready on the Free plan. Add it to your website now. Upgrade any time for WhatsApp and more messages.': 'Bot yako iko tayari kwenye kifurushi cha Bure. Iweke kwenye website yako sasa. Boresha wakati wowote upate WhatsApp na jumbe zaidi.',
    'Swahili and English': 'Kiswahili na English',
    'Replies in whichever language your customer writes in.': 'Inajibu kwa lugha ambayo mteja ameandika.',
    'Works while you sleep': 'Inafanya kazi ukiwa umelala',
    'A message at 11pm gets an answer, not silence.': 'Ujumbe wa saa 5 usiku unajibiwa, si kimya.',
    'Keep your own number': 'Tumia namba yako mwenyewe',
    'Scan a QR code — your WhatsApp stays on your phone.': 'Scan QR tu — WhatsApp yako inabaki kwenye simu yako.',
    'You stay in control': 'Wewe ndiye unaongoza',
    'When a customer needs you, the bot hands over to you.': 'Mteja akikuhitaji, bot inakukabidhi.',
    'Create your account': 'Fungua akaunti yako',
    'Your WhatsApp, answering customers': 'WhatsApp yako, ikijibu wateja',
    'JamiiBot replies in Swahili and English, shares your prices and takes orders — while you run your business.':
        'JamiiBot inajibu kwa Kiswahili na English, inatoa bei zako na kupokea oda — wewe ukiendelea na biashara.',
    'Free plan forever': 'Kifurushi cha bure milele',
    'No card needed': 'Hakuna kadi inayohitajika',
    'Set up in 10 minutes': 'Tayari ndani ya dakika 10',
    'Free plan · No payment today': 'Kifurushi cha bure · Hakuna malipo leo',
    'You & your business': 'Wewe na biashara yako',
    'Your name': 'Jina lako',
    'Business name': 'Jina la biashara',
    'Email': 'Barua pepe',
    'WhatsApp number': 'Namba ya WhatsApp',
    'Optional': 'Si lazima',
    'Country': 'Nchi',
    'Sign-in details': 'Taarifa za kuingia',
    'Username': 'Jina la mtumiaji',
    'Password': 'Nenosiri',
    'Create my free account': 'Fungua akaunti yangu ya bure',
    'Creating your account…': 'Tunafungua akaunti yako…',
    'Already have an account?': 'Una akaunti tayari?',
    'Sign in': 'Ingia',
    'By continuing you agree to our': 'Kwa kuendelea unakubali',
    'Terms': 'Masharti',
    'and': 'na',
    'Privacy Policy': 'Sera ya Faragha',
    'Prices are shown in US dollars and paid by card.': 'Bei zinaonyeshwa kwa dola na kulipwa kwa kadi.',
    'Prices are shown in Tanzanian shillings.': 'Bei zinaonyeshwa kwa shilingi za Kitanzania.',
    'Welcome back': 'Karibu tena',
    'New to JamiiBot?': 'Mgeni kwenye JamiiBot?',
    'Create free account →': 'Fungua akaunti bure →',
    'Sign In to Dashboard': 'Ingia kwenye Dashibodi',
    'Create Account — Start Free': 'Fungua Akaunti — Anza Bure',
    '← Back to JamiiBot': '← Rudi JamiiBot',
    'Need help?': 'Unahitaji msaada?',
    'Free plan · No card needed': 'Kifurushi cha Bure · Hakuna kadi',
    'Please complete the security check and try again.': 'Tafadhali kamilisha ukaguzi wa usalama ujaribu tena.',
    'Please fill in all required fields.': 'Tafadhali jaza sehemu zote zinazohitajika.',
    'That username is already taken.': 'Jina hilo la mtumiaji limeshachukuliwa.',
    'That email is already registered.': 'Barua pepe hiyo imeshasajiliwa.',
    'Welcome! Now create your first bot.': 'Karibu! Sasa tengeneza bot yako ya kwanza.',
    'A technical error occurred. Please try again.': 'Kumetokea hitilafu. Tafadhali jaribu tena.',
    'Sign in to your JamiiBot dashboard': 'Ingia kwenye dashibodi yako ya JamiiBot',
    'Username or email': 'Jina la mtumiaji au barua pepe',
    'Forgot password?': 'Umesahau nenosiri?',
    "Don't have an account?": 'Huna akaunti?',
    'Create one free': 'Fungua bure',
    # ── Miadi ──
    'Upcoming': 'Zijazo',
    'Past': 'Zilizopita',
    'All': 'Zote',
    'Booking settings': 'Mipangilio ya miadi',
    'Let customers book on WhatsApp and website chat': 'Wateja waweke miadi kwenye WhatsApp na chat ya tovuti',
    'Services (one per line)': 'Huduma (moja kwa kila mstari)',
    'Working days': 'Siku za kazi',
    'Opens': 'Inafunguliwa',
    'Closes': 'Inafungwa',
    'Each appointment takes': 'Kila miadi inachukua',
    'minutes': 'dakika',
    'Save settings': 'Hifadhi mipangilio',
    'Mark done': 'Imekamilika',
    'Cancel': 'Ghairi',
    'Booked': 'Imewekwa',
    'Done': 'Imekamilika',
    'Cancelled': 'Imeghairiwa',
    'No bookings here yet.': 'Hakuna miadi hapa bado.',
    'Reminder sent': 'Kumbusho limetumwa',
    # ── Bot na timu ──
    'Add a bot': 'Ongeza bot',
    'Manage': 'Simamia',
    'Managing now': 'Unaisimamia sasa',
    'Agents': 'Wahudumu',
    'Add an agent': 'Ongeza mhudumu',
    'Name': 'Jina',
    'Add agent': 'Ongeza mhudumu',
    'Active': 'Hai',
    'Disabled': 'Imezimwa',
    'Disable': 'Zima',
    'Enable': 'Washa',
    # Malipo, miadi, bot na timu
    'Agent added. Share the username and password with them yourself.': 'Mhudumu ameongezwa. Mpe jina la kuingia na nenosiri wewe mwenyewe.',
    'Agent updated.': 'Mhudumu amebadilishwa.',
    "Agents sign in with their own username and see your conversations, tickets and contacts. They can't see billing or change the bot.": 'Wahudumu wanaingia kwa majina yao na kuona mazungumzo, tiketi na contacts zako. Hawaoni malipo wala kubadilisha bot.',
    'Available plans': 'Vifurushi vilivyopo',
    'Booking settings saved.': 'Mipangilio ya miadi imehifadhiwa.',
    'Booking updated.': 'Miadi imebadilishwa.',
    'Cancel this booking?': 'Ughairi miadi hii?',
    "Card payments are not open yet. Please contact us on WhatsApp and we'll help you pay.": 'Malipo ya kadi bado hayajafunguliwa. Wasiliana nasi WhatsApp tukusaidie kulipa.',
    'Customers can book on WhatsApp': 'Wateja wanaweza kuweka miadi kupitia WhatsApp',
    'Days left': 'Siku zilizobaki',
    'Expires': 'Kinaisha',
    'Free forever': 'Bure milele',
    'Haircut': 'Kunyoa',
    'It comes with the plan': 'Kinapatikana kwenye kifurushi',
    'Leave empty if you offer one kind of appointment.': 'Acha wazi kama una aina moja tu ya miadi.',
    'Messages': 'Jumbe',
    'Need billing help?': 'Unahitaji msaada wa malipo?',
    'New bot created. Set it up below.': 'Bot mpya imeundwa. Iweke tayari hapa chini.',
    'No agents yet. Add someone who answers customers with you.': 'Bado hakuna wahudumu. Ongeza mtu anayejibu wateja pamoja nawe.',
    'No bookings here yet. Customers book on WhatsApp by writing "booking" or "miadi".': 'Bado hakuna miadi hapa. Wateja huweka miadi WhatsApp kwa kuandika "miadi" au "booking".',
    'No payments yet.': 'Bado hakuna malipo.',
    'Now managing': 'Sasa unasimamia',
    'Only the account owner can change booking settings.': 'Mmiliki wa akaunti pekee ndiye anayeweza kubadilisha mipangilio ya miadi.',
    'Only the account owner can open that page.': 'Mmiliki wa akaunti pekee ndiye anayeweza kufungua ukurasa huo.',
    'Or pay by M-Pesa:': 'Au lipa kwa M-Pesa:',
    'Pay for': 'Lipia',
    'Payment details': 'Maelezo ya malipo',
    'Plan': 'Kifurushi',
    'Please pay by card using the Pay button.': 'Tafadhali lipa kwa kadi ukitumia kitufe cha Lipa.',
    'Renew': 'Ongeza muda',
    'Save': 'Hifadhi',
    'Select plan': 'Chagua kifurushi',
    'Submit Payment for Verification': 'Tuma malipo yathibitishwe',
    'Submit top-up for verification': 'Tuma ombi la jumbe lithibitishwe',
    'The bot only offers free times, and sends a WhatsApp reminder about a day before.': 'Bot inatoa nafasi zilizo wazi tu, na inatuma kumbusho la WhatsApp takriban siku moja kabla.',
    'Turn off': 'Zima',
    'Turn on': 'Washa',
    'Turn on bookings on the right, and customers can book on WhatsApp.': 'Washa miadi upande wa kulia, na wateja wataweza kuweka miadi WhatsApp.',
    'Up to': 'Hadi',
    "You've reached the number of agents on your plan.": 'Umefikia idadi ya wahudumu wa kifurushi chako.',
    'Your messages for this month are used up, so the bot has stopped replying with AI. Add messages below or choose a bigger plan.': 'Jumbe za mwezi huu zimekwisha, kwa hiyo bot imeacha kujibu kwa AI. Ongeza jumbe hapa chini au chagua kifurushi kikubwa.',
    'Your plan allows': 'Kifurushi chako kinaruhusu',
    "Your plan doesn't allow another bot. The Pro plan includes 3 bots.": 'Kifurushi chako hakiruhusu bot nyingine. Kifurushi cha Pro kina bot 3.',
    'Your plan now:': 'Kifurushi chako sasa:',
    'bot(s). Every bot shares the messages of your plan.': 'bot. Bot zote zinatumia jumbe za kifurushi chako.',
    'extra messages (used after the monthly ones run out)': 'jumbe za ziada (zinatumika baada ya za mwezi kwisha)',
    'main bot': 'bot kuu',
    'month': 'mwezi',
    'reminder sent': 'kumbusho limetumwa',
    'total': 'jumla',
    'turned off': 'imezimwa',
    'used': 'zimetumika',
    'Monday': 'Jumatatu',
    'Tuesday': 'Jumanne',
    'Wednesday': 'Jumatano',
    'Thursday': 'Alhamisi',
    'Friday': 'Ijumaa',
    'Saturday': 'Jumamosi',
    'Sunday': 'Jumapili',
    'Pick your working days again.': 'Chagua siku za kazi tena.',
    'Hours must look like 08:00.': 'Saa ziandikwe kama 08:00.',
    'Closing time must be after opening time.': 'Saa ya kufunga iwe baada ya saa ya kufungua.',
    'Pick how long each appointment takes.': 'Chagua muda wa kila miadi.',
    'Pick at least one working day.': 'Chagua angalau siku moja ya kazi.',
    "Your plan doesn't include more agents. The Pro plan includes 10.": 'Kifurushi chako hakina wahudumu zaidi. Kifurushi cha Pro kina 10.',
    'Fill in the name, username and password.': 'Jaza jina, jina la kuingia na nenosiri.',
    # ── Muundo mpya wa dashibodi (Des 21 2026) ──
    'Sell': 'Mauzo',
    'Your bot': 'Bot yako',
    'Paused': 'Imesimamishwa',
    'Live': 'Hai',
    'Bot is live': 'Bot iko hai',
    'Menu': 'Menyu',
    'Main': 'Kuu',
    'Home': 'Nyumbani',
    'Chats': 'Mazungumzo',
    'Setup': 'Kuanzisha',
    'Sign out?': 'Unataka kutoka?',
    'Paused by you': 'Umeisimamisha',
    'Live and replying': 'Iko hai na inajibu',
    'Suspended': 'Imesimamishwa na JamiiTek',
    'Open chats': 'Fungua mazungumzo',
    'Teach your bot': 'Fundisha bot yako',
    'Pause your bot? It will stop replying to customers until you press Resume.': 'Simamisha bot yako? Haitawajibu wateja mpaka ubonyeze Endelea.',
    'Resume bot': 'Endelea na bot',
    'Pause bot': 'Simamisha bot',
    'Your bot is paused': 'Bot yako imesimamishwa',
    'since': 'tangu',
    "Customers' messages are still saved here. Reply to them yourself, or press Resume bot any time.": 'Ujumbe wa wateja bado unahifadhiwa hapa. Wajibu mwenyewe, au bonyeza Endelea na bot wakati wowote.',
    'Your bot is being connected to WhatsApp': 'Bot yako inaunganishwa na WhatsApp',
    'Waiting': 'Inasubiri',
    'Number': 'Namba',
    'We are linking your number': 'Tunaunganisha namba yako',
    'Your bot starts replying': 'Bot yako inaanza kujibu',
    'This usually takes less than 24 hours. We will message you on WhatsApp when it is ready.': 'Kawaida inachukua chini ya masaa 24. Tutakutumia ujumbe wa WhatsApp ikiwa tayari.',
    'Bot suspended': 'Bot imesimamishwa',
    'Pay now': 'Lipa sasa',
    'Your free trial has ended': 'Majaribio yako ya bure yameisha',
    'You have used all your messages for this month': 'Umetumia jumbe zote za mwezi huu',
    'Your plan has ended': 'Kifurushi chako kimeisha',
    'Your bot has stopped replying. Customers can still message you.': 'Bot yako imeacha kujibu. Wateja bado wanaweza kukutumia ujumbe.',
    'Your free trial ends in': 'Majaribio yako ya bure yanaisha baada ya',
    'day(s)': 'siku',
    'Choose a plan to keep your bot answering customers.': 'Chagua kifurushi ili bot iendelee kuwajibu wateja.',
    'today': 'leo',
    'Today': 'Leo',
    'Messages today': 'Jumbe za leo',
    'All messages': 'Jumbe zote',
    'Customers': 'Wateja',
    'Customer messages, last 7 days': 'Jumbe za wateja, siku 7 zilizopita',
    'this week': 'wiki hii',
    'Latest conversations': 'Mazungumzo ya karibuni',
    'See all': 'Ona yote',
    'Website visitor': 'Mgeni wa tovuti',
    'Website': 'Tovuti',
    'Needs you': 'Inakuhitaji',
    'No conversations yet. Customers appear here as soon as they message your bot.': 'Bado hakuna mazungumzo. Wateja wataonekana hapa wakiitumia bot yako ujumbe.',
    'Free trial': 'Majaribio ya bure',
    'Everything unlocked, nothing to pay yet.': 'Kila kitu kiko wazi, hakuna malipo bado.',
    'days left': 'siku zimebaki',
    'No end date': 'Haina tarehe ya mwisho',
    'left': 'zimebaki',
    'Unlimited messages': 'Jumbe bila kikomo',
    'Renew or upgrade': 'Lipia au panda kifurushi',
    'Quick actions': 'Njia za haraka',
    'waiting': 'zinasubiri',
    'WhatsApp Cloud API (advanced)': 'WhatsApp Cloud API (ya kitaalamu)',
    'Copy': 'Nakili',
    'Copied': 'Imenakiliwa',
    "Only needed if you use Meta's WhatsApp Cloud API: add these in Meta Developer Console under WhatsApp, Webhooks.": 'Inahitajika tu ukitumia WhatsApp Cloud API ya Meta: weka hizi kwenye Meta Developer Console, sehemu ya WhatsApp, Webhooks.',
    'Mon': 'Jtt',
    'Tue': 'Jnn',
    'Wed': 'Jtn',
    'Thu': 'Alh',
    'Fri': 'Iju',
    'Sat': 'Jms',
    'Sun': 'Jpl',
    # ── Kurasa zilizopewa muundo mpya (Des 21 2026) ──
    'Activity': 'Shughuli',
    'Add deal': 'Ongeza mauzo',
    'All tags': 'Tag zote',
    'Banned': 'Waliozuiwa',
    'Customer': 'Mteja',
    'Customers who needed a person': 'Wateja waliohitaji mtu',
    'Deals still open': 'Mauzo yanayoendelea',
    'Deals won': 'Mauzo yaliyofanikiwa',
    'Everyone who chatted with your bot': 'Kila aliyezungumza na bot yako',
    'Export CSV': 'Pakua CSV',
    'Happy customers': 'Wateja walioridhika',
    'Identity': 'Utambulisho',
    'Last 30 days': 'Siku 30 zilizopita',
    'Last 7 days': 'Siku 7 zilizopita',
    'Left without a reply from your team': 'Waliondoka bila jibu la timu yako',
    'Messages by hour': 'Jumbe kwa saa',
    'Messages from customers': 'Jumbe kutoka kwa wateja',
    'Name, e.g. price': 'Jina, mfano bei',
    'Name, number, email or note': 'Jina, namba, email au maelezo',
    'New chats': 'Mazungumzo mapya',
    'New chats per day': 'Mazungumzo mapya kwa siku',
    'New today': 'Mapya leo',
    'No conversations match this filter.': 'Hakuna mazungumzo yanayolingana na kichujio hiki.',
    'No customers match.': 'Hakuna mteja anayelingana.',
    'No customers yet. They appear here after their first chat with your bot.': 'Bado hakuna wateja. Wataonekana hapa baada ya kuzungumza na bot yako mara ya kwanza.',
    'No number or email yet': 'Bado hakuna namba wala email',
    'No quick replies yet.': 'Bado hakuna majibu ya haraka.',
    'Orders placed': 'Oda zilizowekwa',
    "Phone numbers and emails are collected from chats, tickets and orders. Add tags and notes from a customer's chat, and download the list for Excel.": 'Namba za simu na email zinakusanywa kutoka kwenye mazungumzo, tiketi na oda. Ongeza tag na maelezo kwenye mazungumzo ya mteja, na pakua orodha kwa Excel.',
    'Quick replies': 'Majibu ya haraka',
    'Reach them': 'Wasiliana nao',
    'Replies sent by the bot': 'Majibu yaliyotumwa na bot',
    'Reply text': 'Maandishi ya jibu',
    'Sales': 'Mauzo',
    'Save answers you send often. In any conversation, type / in the reply box and pick one.': 'Hifadhi majibu unayotuma mara nyingi. Kwenye mazungumzo yoyote, andika / kwenye kisanduku cha jibu kisha uchague.',
    'Search': 'Tafuta',
    'Search name, number or message': 'Tafuta jina, namba au ujumbe',
    'Services': 'Huduma',
    'Show everyone': 'Onyesha wote',
    'Showing the most recent customers. Search to find older ones, or export the list.': 'Wateja wa karibuni tu ndio wanaonekana. Tafuta kupata wa zamani, au pakua orodha.',
    'Showing your latest': 'Yanaonyeshwa ya karibuni',
    'Tags and notes': 'Tag na maelezo',
    'Tickets opened': 'Tiketi zilizofunguliwa',
    'Typical time to first reply': 'Muda wa kawaida wa jibu la kwanza',
    'Website and WhatsApp in one inbox': 'Tovuti na WhatsApp mahali pamoja',
    'Website visitors': 'Wageni wa tovuti',
    'When customers write': 'Wateja wanaandika saa ngapi',
    'Your team': 'Timu yako',
    'deals': 'mauzo',
    'orders': 'oda',
    'saved': 'zimehifadhiwa',
    'tickets': 'tiketi',
}


def detect(request):
    """Lugha ya mgeni ambaye hajachagua: sw kwa Tanzania, en kwa wengine."""
    country = (request.META.get('HTTP_CF_IPCOUNTRY') or '').upper()
    if country == 'TZ':
        return 'sw'
    accept = (request.META.get('HTTP_ACCEPT_LANGUAGE') or '').lower()
    if accept.startswith('sw'):
        return 'sw'
    return 'en'


def detect_country(request):
    """Nchi ya mgeni kwa fomu ya usajili ('Tanzania' au '')."""
    country = (request.META.get('HTTP_CF_IPCOUNTRY') or '').upper()
    if country == 'TZ':
        return 'Tanzania'
    return COUNTRY_BY_CODE.get(country, '')


def lang_of(request):
    if request is None:
        return 'en'
    cached = getattr(request, '_jb_lang', None)
    if cached:
        return cached
    lang = None
    session = getattr(request, 'session', None)
    if session is not None:
        lang = session.get(SESSION_KEY)
    if lang not in LANGS:
        user = getattr(request, 'user', None)
        if user is not None and user.is_authenticated:
            client = getattr(request, '_portal_client', None)
            if client is not None:      # tayari imesomwa na account.resolve
                lang = client.ui_language
            else:
                from .models import ChatbotClient
                lang = (ChatbotClient.objects.filter(user=user)
                        .values_list('ui_language', flat=True).first())
        if lang not in LANGS:
            lang = detect(request)
    request._jb_lang = lang
    return lang


def tr(lang, text):
    if lang == 'sw':
        return SW.get(text, text)
    return text


def t(request, text):
    """Kwa jumbe za Python (messages.success n.k.)."""
    return tr(lang_of(request), text)


# Nchi za fomu ya usajili. Tanzania -> TZS; nyingine zote -> USD.
COUNTRIES = (
    'Tanzania', 'Kenya', 'Uganda', 'Rwanda', 'Burundi', 'DR Congo', 'Zambia', 'Malawi',
    'Mozambique', 'South Africa', 'Nigeria', 'Ghana', 'Ethiopia', 'Somalia', 'South Sudan',
    'United Arab Emirates', 'United Kingdom', 'United States', 'Other',
)
COUNTRY_BY_CODE = {
    'KE': 'Kenya', 'UG': 'Uganda', 'RW': 'Rwanda', 'BI': 'Burundi', 'CD': 'DR Congo',
    'ZM': 'Zambia', 'MW': 'Malawi', 'MZ': 'Mozambique', 'ZA': 'South Africa', 'NG': 'Nigeria',
    'GH': 'Ghana', 'ET': 'Ethiopia', 'SO': 'Somalia', 'SS': 'South Sudan',
    'AE': 'United Arab Emirates', 'GB': 'United Kingdom', 'US': 'United States',
}


def currency_for_country(country):
    return 'TZS' if (country or '').strip().lower() in ('tanzania', 'tz', '') else 'USD'
