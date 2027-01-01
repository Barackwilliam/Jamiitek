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
    'To unlock': 'Ili kufungua',
    'pay for the plan': 'lipia kifurushi',
    'The payment form is open below.': 'Fomu ya malipo iko wazi hapa chini.',
    'and unlock': 'na ufungue',
    'Upgrade and pay': 'Panda kifurushi na ulipie',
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
    # Kufuta bot (Des 21 2026)
    'Delete bot': 'Futa bot',
    'This removes the bot and everything in it, for good:': 'Hii inafuta bot na kila kitu chake, kabisa:',
    "All chats and messages, and the customers' details": 'Mazungumzo na jumbe zote, na taarifa za wateja',
    'Knowledge, FAQs, products, orders, deals, tickets and bookings': 'Maarifa, maswali, bidhaa, oda, deals, tiketi na miadi',
    'Its WhatsApp number is disconnected and its website chat code stops working': 'Namba yake ya WhatsApp inatenganishwa na msimbo wa chat wa tovuti unaacha kufanya kazi',
    "Type the bot's name to confirm:": 'Andika jina la bot kuthibitisha:',
    'Delete this bot forever': 'Futa bot hii kabisa',
    "This bot carries your plan and payments, so it can't be deleted.": 'Bot hii inabeba kifurushi na malipo yako, kwa hiyo haiwezi kufutwa.',
    "This bot carries your plan and payments, so it can't be deleted. You can delete your other bots.": 'Bot hii inabeba kifurushi na malipo yako, kwa hiyo haiwezi kufutwa. Unaweza kufuta bot zako nyingine.',
    'Bot deleted.': 'Bot imefutwa.',
    'That bot was not found.': 'Bot hiyo haikupatikana.',
    "Type the bot's name exactly to delete it.": 'Andika jina la bot sawasawa ili kuifuta.',
    "This is your only bot, so it can't be deleted.": 'Hii ndiyo bot yako pekee, kwa hiyo haiwezi kufutwa.',
    "This bot has payment history, so it can't be deleted.": 'Bot hii ina historia ya malipo, kwa hiyo haiwezi kufutwa.',
    # Dashibodi mpya (Des 21 2026): muonekano, online live, Nyumbani
    'People on your website now': 'Watu kwenye tovuti yako sasa',
    'online': 'online',
    'Look': 'Muonekano',
    'New message': 'Ujumbe mpya',
    'needs you': 'anakuhitaji',
    'New order': 'Oda mpya',
    'Reply': 'Jibu',
    'View': 'Fungua',
    'Customer': 'Mteja',
    'Close': 'Funga',
    'Design': 'Muundo',
    'Theme': 'Rangi',
    'Pick the layout that suits you. This device remembers it.': 'Chagua mpangilio unaokufaa. Kifaa hiki kitaukumbuka.',
    'Side menu and roomy cards': 'Menyu ya pembeni na kadi pana',
    'Top menu, more on one screen': 'Menyu ya juu, vingi kwenye skrini moja',
    'Big, round and easy to tap': 'Vikubwa, vya mviringo, rahisi kugusa',
    'Good morning': 'Habari za asubuhi',
    'Good afternoon': 'Habari za mchana',
    'Good evening': 'Habari za jioni',
    'JamiiBot is paused, so new chats wait for you.': 'JamiiBot imesimama, kwa hiyo mazungumzo mapya yanakusubiri wewe.',
    'customers are waiting for you.': 'wateja wanakusubiri.',
    '1 customer is waiting for you.': 'Mteja 1 anakusubiri.',
    'Nobody is waiting. JamiiBot is handling every chat.': 'Hakuna anayesubiri. JamiiBot inajibu kila mazungumzo.',
    'Longest wait': 'Aliyesubiri zaidi',
    'min': 'dk',
    'waiting for': 'anasubiri',
    'The bot answered': 'Bot imejibu',
    'of chats by itself this week.': 'ya mazungumzo yenyewe wiki hii.',
    'Open inbox': 'Fungua mazungumzo',
    'people on your website right now': 'watu kwenye tovuti yako sasa hivi',
    'See who': 'Ona ni akina nani',
    'Chats today': 'Mazungumzo leo',
    'New customers': 'Wateja wapya',
    'Sales today': 'Mauzo leo',
    'Answered by bot': 'Yamejibiwa na bot',
    'last 7 days': 'siku 7 zilizopita',
    'vs yesterday': 'ukilinganisha na jana',
    'Most urgent first': 'La haraka zaidi kwanza',
    'more': 'zaidi',
    'Review': 'Kagua',
    'Asked': 'Imeulizwa mara',
    'times and the bot had no answer': 'na bot haikuwa na jibu',
    'Teach bot': 'Fundisha bot',
    'All clear. Nothing needs you right now.': 'Kila kitu kiko sawa. Hakuna kinachokusubiri sasa.',
    'Bot health': 'Hali ya bot',
    'All good': 'Iko sawa',
    'Connect': 'Unganisha',
    'Website chat': 'Chat ya tovuti',
    'Get the code': 'Pata msimbo',
    'Questions without an answer': 'Maswali yasiyo na jibu',
    # ── Hatua za kuanza (wizard, Des 22) ──
    'Set up your bot': 'Anzisha bot yako',
    'Apps': 'Programu',
    'Step 1 of 3': 'Hatua 1 kati ya 3',
    'Step 2 of 3': 'Hatua 2 kati ya 3',
    'Step 3 of 3': 'Hatua 3 kati ya 3',
    'Tell us about your business': 'Tueleze kuhusu biashara yako',
    'Your bot learns from this to answer customers on WhatsApp, day and night.':
        'Bot yako inajifunza kutokana na haya ili kujibu wateja WhatsApp, mchana na usiku.',
    'No payment today': 'Hakuna malipo leo',
    'Change anything later': 'Badilisha chochote baadaye',
    'What do you sell?': 'Unauza nini?',
    'Add your main products or services with prices, so your bot can answer “bei gani?” correctly.':
        'Weka bidhaa au huduma zako kuu na bei zake, ili bot yako ijibu “bei gani?” kwa usahihi.',
    'Your bot is ready to launch': 'Bot yako iko tayari kuanza',
    "Next you'll link your WhatsApp by scanning a QR code. It takes about 30 seconds.":
        'Hatua inayofuata ni kuunganisha WhatsApp yako kwa kuskani QR code. Inachukua kama sekunde 30.',
    'Setup progress': 'Maendeleo ya kuanzisha',
    'Business': 'Biashara',
    'Launch': 'Anza',
    'e.g. Duka la Juma': 'mf. Duka la Juma',
    'Enter your business name.': 'Andika jina la biashara yako.',
    'Bot name': 'Jina la bot',
    'e.g. Amina': 'mf. Amina',
    'Give your bot a name.': 'Ipe bot yako jina.',
    'What does your business do?': 'Biashara yako inafanya nini?',
    'e.g. We sell building materials in Kariakoo: cement, steel and iron sheets. We deliver in Dar es Salaam. Open Monday to Saturday, 8am to 6pm.':
        'mf. Tunauza vifaa vya ujenzi Kariakoo: saruji, nondo na mabati. Tunaleta popote Dar es Salaam. Tuko wazi Jumatatu hadi Jumamosi, saa 2 asubuhi hadi saa 12 jioni.',
    'Tell the bot what your business does.': 'Ieleze bot biashara yako inafanya nini.',
    "Write it the way you'd explain it to a new customer: what you sell, where you are, and your hours.":
        'Andika kama unavyomweleza mteja mpya: unauza nini, uko wapi, na saa zako za kazi.',
    'Start from an example:': 'Anza na mfano:',
    'We sell building materials in Kariakoo: cement, steel and iron sheets. We deliver anywhere in Dar es Salaam. Open Monday to Saturday, 8am to 6pm.':
        'Tunauza vifaa vya ujenzi Kariakoo: saruji, nondo na mabati. Tunaleta popote Dar es Salaam. Tuko wazi Jumatatu hadi Jumamosi, saa 2 asubuhi hadi saa 12 jioni.',
    'Hardware shop': 'Duka la vifaa',
    'Beauty salon in Sinza offering braids, haircuts, manicure and pedicure. Walk-ins are welcome and you can book on WhatsApp. Open every day, 9am to 8pm.':
        'Saluni ya urembo Sinza: kusuka, kunyoa, manicure na pedicure. Unaweza kuja moja kwa moja au kuweka miadi WhatsApp. Tuko wazi kila siku, saa 3 asubuhi hadi saa 2 usiku.',
    'Salon': 'Saluni',
    'Restaurant in Mikocheni serving pilau, chips, grilled chicken and fresh juice. We deliver nearby. Open every day, 10am to 10pm.':
        'Mgahawa Mikocheni: pilau, chipsi, kuku wa kuchoma na juisi fresh. Tunaleta maeneo ya karibu. Tuko wazi kila siku, saa 4 asubuhi hadi saa 4 usiku.',
    'Restaurant': 'Mgahawa',
    "We sell women's clothes and shoes online and deliver across Tanzania. Customers pay by M-Pesa or cash on delivery.":
        'Tunauza nguo na viatu vya wanawake mtandaoni na kuleta popote Tanzania. Wateja wanalipa kwa M-Pesa au wakipokea mzigo.',
    'Online shop': 'Duka la mtandaoni',
    'Business WhatsApp number': 'Namba ya WhatsApp ya biashara',
    "This WhatsApp number doesn't look right. Example: +255 712 345 678":
        'Namba hii ya WhatsApp haionekani sawa. Mfano: +255 712 345 678',
    "The bot shares this when a customer wants to talk to a person. Leave it empty and the bot won't give out a number.":
        'Bot inaitoa mteja akitaka kuongea na mtu. Ukiiacha wazi, bot haitatoa namba yoyote.',
    'How the bot talks': 'Jinsi bot inavyoongea',
    'Swahili + English': 'Kiswahili + Kiingereza',
    'Swahili': 'Kiswahili',
    'English': 'Kiingereza',
    'Tone': 'Mtindo',
    'Friendly': 'Kirafiki',
    'Professional': 'Kitaalamu',
    'Casual': 'Kawaida',
    'Very formal': 'Rasmi sana',
    'Saving…': 'Inahifadhi…',
    'Continue': 'Endelea',
    'Three or four is enough to start.': 'Tatu au nne zinatosha kuanza.',
    "You can add more, or upload a price list, after you've seen your bot reply.":
        'Unaweza kuongeza zaidi, au kupakia orodha ya bei, baada ya kuona bot yako ikijibu.',
    'Remove': 'Ondoa',
    'No products yet. Add your first one below.': 'Bado hakuna bidhaa. Weka ya kwanza hapa chini.',
    'Product or service': 'Bidhaa au huduma',
    'e.g. Saruji Twiga': 'mf. Saruji Twiga',
    'Enter the product or service name.': 'Andika jina la bidhaa au huduma.',
    'Price': 'Bei',
    'e.g. TZS 18,000': 'mf. TZS 18,000',
    'Short detail': 'Maelezo mafupi',
    'e.g. 50 kg bag, delivery available': 'mf. mfuko wa kilo 50, tunaleta',
    "Add a short detail, for example the size or what's included.":
        'Weka maelezo mafupi, mfano ukubwa au kilichomo.',
    'Adding…': 'Inaongeza…',
    'Add to list': 'Ongeza kwenye orodha',
    'Back': 'Rudi',
    'One moment…': 'Subiri kidogo…',
    'Skip for now': 'Ruka kwa sasa',
    'Edit': 'Hariri',
    'added': 'zimewekwa',
    'None yet, you can add them later': 'Bado hakuna, unaweza kuziweka baadaye',
    'AI replies in Swahili and English': 'Majibu ya AI kwa Kiswahili na Kiingereza',
    'A chat box for your website': 'Kisanduku cha chat kwa tovuti yako',
    'Hands the chat to you when a customer needs a person': 'Inakupa chat mteja akihitaji kuongea na mtu',
    'Learns from the questions your customers ask': 'Inajifunza kutokana na maswali ya wateja wako',
    'No payment today.': 'Hakuna malipo leo.',
    'You start on the Free plan (250 messages a month on your website chat). Upgrade any time for WhatsApp and more messages.':
        'Unaanza na kifurushi cha Bure (jumbe 250 kwa mwezi kwenye chat ya tovuti). Panda kifurushi wakati wowote upate WhatsApp na jumbe zaidi.',
    'Launching your bot…': 'Inaanzisha bot yako…',
    'Launch my bot': 'Anzisha bot yangu',
    'Live preview': 'Muonekano wa moja kwa moja',
    # ── Wizard muundo B "swali moja kwa wakati" (Jan 1 2027) ──
    "What's your business called?": 'Biashara yako inaitwaje?',
    'Customers will see this name when they chat with your bot.': 'Wateja wataliona jina hili wakiongea na bot yako.',
    'What should your bot be called?': 'Bot yako iitwe nani?',
    'A friendly name makes customers feel welcome.': 'Jina la kirafiki linawafanya wateja wajisikie wamekaribishwa.',
    'Or start from an example': 'Au anza na mfano',
    'Your business WhatsApp number?': 'Namba ya WhatsApp ya biashara?',
    'Which language should it reply in?': 'Bot ijibu kwa lugha gani?',
    'Most customers in Tanzania mix both.': 'Wateja wengi Tanzania huchanganya zote mbili.',
    'How should it sound?': 'Iongee kwa mtindo gani?',
    'You can change this any time.': 'Unaweza kubadilisha wakati wowote.',
    'Skip': 'Ruka',
    'or press Enter ↵': 'au bonyeza Enter ↵',
    'A little more helps the bot answer better.': 'Ongeza kidogo, bot itajibu vizuri zaidi.',
    'Great, that is enough to start.': 'Safi, inatosha kuanza.',
    'Teach your bot your prices': 'Ifundishe bot yako bei zako',
    'This is how customers see your bot on WhatsApp. It updates as you type.':
        'Hivi ndivyo wateja wanavyoiona bot yako WhatsApp. Inabadilika unapoandika.',
    'your business': 'biashara yako',
    'Please wait…': 'Tafadhali subiri…',
    'characters · a little more helps': 'herufi · ongeza kidogo zaidi',
    'characters': 'herufi',
    "We couldn't reach the server. Check your internet and try again.":
        'Hatukuweza kufikia seva. Angalia intaneti yako kisha ujaribu tena.',
    'Your session has expired. Please refresh the page and try again.':
        'Muda wako wa kuingia umeisha. Pakia ukurasa upya kisha ujaribu tena.',
    'Something went wrong. Please try again.': 'Kuna tatizo limetokea. Tafadhali jaribu tena.',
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
