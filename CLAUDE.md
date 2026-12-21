# CLAUDE.md — JamiiTek

Faili hili ni "kumbukumbu" ya project. Linasomwa kiotomatiki mwanzoni mwa kila session. Ni chanzo kikuu cha ukweli kuhusu project hii: lisome kwanza, liamini, na liweke likiwa sahihi.

## 🔒 SHERIA ZA KUDUMU (Claude: soma na fuata hizi kila session)

**A. Mwanzo wa session**
1. Soma faili hili lote kabla ya kufanya kitu chochote.
2. Kama sehemu zilizo chini bado zina `[placeholders]`: project hii haijaandikiwa bado. Chunguza code (folders, package.json/requirements, config files), jaza kila sehemu, commit na push, kisha nieleze kwa ufupi ulichojaza.
3. Kama faili tayari limejazwa: nieleze kwa mistari 3-5 hali ilivyo sasa na hatua inayofuata, kisha niulize tuanze na nini. Usianze kazi kabla sijajibu.
4. Usisome files nyingi bila sababu. Soma tu zinazohitajika kwa kazi iliyopo, ili kuokoa token.

**B. Wakati wa kazi**
1. Fuata Maamuzi muhimu na Conventions zilizo hapa chini. Usizijadili upya bila sababu.
2. Ukitaka kufanya kitu kinachopingana na faili hili, niulize kwanza.
3. Kabla ya mabadiliko makubwa (kufuta files, kubadilisha database schema, kubadilisha stack, ku-install dependencies mpya), nieleze mpango kwa ufupi na usubiri nikubali.
4. Kazi ikiwa na hatua nyingi, fanya hatua moja baada ya nyingine na uthibitishe kila moja inafanya kazi.
5. Majibu yawe mafupi na ya moja kwa moja. Usirudie code nzima kama umebadilisha mistari michache tu.

**C. Ku-update faili hili (kiotomatiki)**
1. Kila unapokamilisha kazi kamili (feature, bug fix, refactor, au badiliko la muundo), update faili hili KABLA ya ku-commit, na mabadiliko yake yaingie kwenye commit ile ile.
2. Sehemu za ku-update: Hali ilivyo sasa; Hatua zinazofuata; Maamuzi muhimu (uamuzi + sababu, mstari mmoja); Bugs zinazojulikana; Stack / Muundo / Commands / Env vars ikiwa zimebadilika.
3. Usi-update kwa kila badiliko dogo (typo, mstari mmoja). Ni kwa kila kazi iliyokamilika tu.
4. Nikisema "tumemaliza", fanya update ya mwisho, commit, push, kisha nionyeshe kwa ufupi ulichobadilisha.

**D. Ubora wa faili hili**
- Andika hali ya sasa tu, sio historia ("leo tulifanya…" hapana).
- Lisizidi mistari ~200. Likikaribia, fupisha na ondoa maelezo yaliyopitwa na wakati.
- Usiguse sehemu ambazo hazijabadilika.
- KAMWE usiweke password, API keys, tokens, au data binafsi humu.

**E. Git**
- Commit messages ziwe wazi, kwa mfano: `feat: ongeza login ya Google`, `fix: rekebisha hesabu ya bei`.
- Usi-push kwenye `main` moja kwa moja kama project inatumia branches. Angalia sehemu ya Conventions.
- Usi-commit `.env` au files zenye siri.

## 📌 Project ni nini
JamiiTek (www.jamiitek.com) ni mfumo wa kampuni ya kidijitali ya Kitanzania: website ya umma, client portal, back-office ya staff ("Manage": invoices, risiti, mikataba, proposals, company profile, hosting/domains), JamiiBot (SaaS ya AI WhatsApp chatbot) na Website Builder. Mmiliki: William Eliya Chipindi (Founder/CEO). Jina la kisheria: **Jamii Digital Solutions**, BRELA Reg. No. **723586**.

## 🛠️ Tech stack
- Lugha: Python 3.12 (Node kwa `bridge/` tu)
- Frontend: Django templates + CSS/JS za kawaida (hakuna framework ya JS); admin ni django-jazzmin
- Backend: Django 5.1, gunicorn, WhiteNoise (static + Brotli)
- Database: PostgreSQL kwenye Supabase (pooler); SQLite kwa tests. Cache: Redis (prod)
- Auth: Django auth; staff wana 2FA (`apps/two_factor.py`)
- Hosting / Deploy: Render (`render.yaml`, `build.sh` = pip install → collectstatic → migrate)
- Huduma za nje: Supabase Storage (S3 keys, bucket ni PUBLIC), Groq/Gemini/Anthropic (AI), Brevo (email — Render inazuia SMTP), Pesapal (malipo), WhatsApp Cloud API + Baileys bridge, Telegram/Green API (alerts), Cloudflare Turnstile, Google Search Console. PDF: xhtml2pdf/reportlab; Playwright/Chromium kwa PDF ya company profile tu (offline).

## 📁 Muundo wa project
```
jamiitek/              # settings.py, test_settings.py, urls, wsgi
apps/                  # app kuu: models, views (views, docs_views, management_views, receipt/contract/proposal_views, company_docs_views…)
apps/contact.py        # chanzo KIMOJA: namba za simu, jina la kisheria, reg no, TIN
apps/domain_checker.py # TLD_PRICES = chanzo KIMOJA cha bei za domain
apps/seo/schema.py     # JSON-LD (Organization, legalName, sameAs, Service)
apps/seo/landing.py    # kurasa za huduma kwa Google EN /services/<slug>/ + SW /sw/huduma/<slug>/
apps/profile_brochure.py + templates/docs/profile_brochure.html, brochure_pages_{en,sw}.html  # company profile
apps/management/commands/  # kazi za ratiba, seeds, build_profile_pdf
apps/templates/, apps/static/  # templates na static (profile/, images/, fonts/)
apps/chatbot/          # JamiiBot
apps/wafanyakazi/      # "timu ya AI" (agents)
builder/               # website builder
bridge/                # Node Baileys WhatsApp bridge (service tofauti Render)
website_types/         # JSON templates za builder
docs/                  # vifungu vya mkataba, credit kit
*.md (root)            # maelezo ya zamani ya ops (SOMA-KWANZA, DEPLOY, PESAPAL-DEPLOY…)
```

## ▶️ Jinsi ya ku-run
```
pip install -r requirements.txt && cp .env.example .env
```
```
python manage.py migrate && python manage.py runserver
```
```
./build.sh   # Render: install → collectstatic → migrate
```
```
export DJANGO_SETTINGS_MODULE=jamiitek.test_settings DEBUG=true
python manage.py collectstatic --noinput -v0 && python manage.py test   # ~698 tests
```
- `makemigrations` itumie `--settings=jamiitek.test_settings` (settings za kawaida zinahitaji SECRET_KEY).
- PDF za company profile: `python manage.py build_profile_pdf [--lang en|sw|all] [--chromium <path>]` (inahitaji playwright).

## 🔑 Environment variables
Majina tu, bila values. Values zinakaa kwenye `.env` / Render → Environment (orodha kamili: `.env.example`).
- `SECRET_KEY DEBUG ALLOWED_HOSTS SITE_URL SITE_BASE_URL SSL_REDIRECT HSTS_* SESSION_COOKIE_AGE STAFF_2FA_REQUIRED`: msingi wa Django
- `DATABASE_URL` au `DB_NAME DB_USER DB_PASSWORD DB_HOST DB_PORT`: database; `REDIS_URL`: cache (lazima prod)
- `FERNET_KEY`: inasimba credentials za integrations (ikipotea, hazisomeki tena); `CRON_TOKEN TASKS_TOKEN`: kulinda endpoints za ratiba
- `JAMIITEK_PHONE JAMIIBOT_DEMO_WHATSAPP JAMIITEK_LEGAL_NAME JAMIITEK_REG_NO JAMIITEK_TIN`: mawasiliano na usajili
- `AI_PROVIDER GROQ_* GEMINI_* UNSPLASH_ACCESS_KEY`: AI na picha
- `GUNICORN_WORKER_CLASS GUNICORN_THREADS`: hiari (default gthread / 4)
- `JAMIIBOT_GEMINI_API_KEY` (key ya Gemini ya bure ya JamiiBot peke yake, project tofauti ya AI Studio) na `JAMIIBOT_AI` (`groq` = zima Gemini kwa bot): JamiiBot
- `BREVO_API_KEY BREVO_WEBHOOK_TOKEN EMAIL_* ALERT_EMAIL OWNER_NOTICE_* OWNER_COPY_FULL PAYMENTS_OWNER_EMAIL BLOG_REVIEW_EMAIL`: email
- `SUPABASE_URL SUPABASE_BUCKET SUPABASE_S3_*`, `CLOUDINARY_*`: storage
- `WHATSAPP_* WILLIAM_WHATSAPP WILLIAM_PHONE_NUMBER_ID BRIDGE_URL BRIDGE_API_KEY`: WhatsApp
- `PESAPAL_* NMB_ACCOUNT NMB_NAME`: malipo
- `TURNSTILE_* TELEGRAM_* GREEN_API_* RENDER_API_KEY RENDER_SERVICE_ID GSC_SITE_URL GSC_SERVICE_ACCOUNT_JSON BUILDER_* CHAT_LIMIT_* NEWSROOM_* SPOTLIGHT_AUTOPUBLISH DAWATI_EXTRA_FEEDS ACTIVITY_DIGEST_HOUR WORKERS_* WILIFE_URL SOCIAL_*`: nyinginezo
- `GSC_SERVICE_ACCOUNT_JSON` ni siri: Render tu, kamwe isitumwe chat/email/WhatsApp/GitHub.

## 🧭 Maamuzi muhimu
- JamiiTek ni brand, jina la kisheria ni Jamii Digital Solutions; nyaraka rasmi zinaonyesha `{% contact "legal_line" %}` / `legal_short` (EN + `_sw`), kwa sababu usajili ni business name. KAMWE "JamiiTek Ltd".
- Bei (TZS, zimethibitishwa na mmiliki Des 12 2026): template kuanzia 180,000, hosting ya template mwaka wa 1 bure kisha 15,000/mwezi (mfumo unalipisha kwa mwaka: `BuilderPricing.yearly_hosting_price` kwenye admin = 180,000; kurasa zinaonyesha kwa mwezi kupitia filter `per_month`), akihost kwingine hakuna ada; website kamili kuanzia 450,000 (`WEBSITE_FROM` kwenye `apps/profile_brochure.py`, chanzo KIMOJA); mfumo kuanzia 500,000; app kuanzia 650,000; domain kutoka `TLD_PRICES` (.tz 22,000, .co.tz 22,000, .com 36,000, .org/.net 30,000); JamiiBot Bure/1,000/5,000/10,000 kwa mwezi (pia defaults za `jamiibot_product_schema`). `OnePricePerThingTest` inalinda bei hizi zisitofautiane tena.
- Vifurushi vya JamiiBot (Des 17 2026, agizo la mmiliki; `chatbot/plans.py`, migrations 0028/0029): Bure (`free`, jumbe 250, chat ya tovuti tu, bot 1, ikoni + "Powered by"), Starter `mwanzo` 1,000 (1,500; ikoni/rangi, kuondoa branding, tickets, Visitors), Business `basic` 5,000 (7,000; WhatsApp, inbox, Contacts+CSV, tags, majibu ya haraka, katalogi na oda), Pro `pro` 10,000 (15,000; bot 3, wahudumu 10, Deals, Reports, miadi). Nje ya Tanzania: Bure/$2/$5/$10 (`price_usd`), kadi kupitia Pesapal tu, mwezi 1 au 12 tu. `enterprise` (15,000) imefichwa lakini wateja wake wanabaki tier 3. Kikomo kinasimamisha AI kweli (mgeni wa tovuti anapata ujumbe wa heshima, mmiliki anaarifiwa); kifurushi/majaribio yakiisha akaunti inashuka Bure (`ensure_current`). Kipengele kimefungwa kwa `gates.requires` (ukurasa wa kufuli / JSON 403). Bot zote za mteja zinatumia subscription ya bot ya kwanza (`account_sub`). Top-up 500/1,000/2,000/5,000 (`bonus_messages`, zinatumika baada ya za mwezi), mwaka = lipa 10 upate 12, rufaa +100 kwa wote wawili bot ya rafiki ikianza (kwa Bure tu). Hakuna majaribio (mmiliki, Des 17 2026): usajili mpya unaanza Bure moja kwa moja (deploy inapuuza `plan_id`), bot ya Bure inapelekwa kuwekwa kwenye website, na kurasa zote zinasema "anza bure, boresha ukihitaji zaidi"; subscription za zamani zenye `trial` zinaendelea hadi ziishe kisha zinashuka Bure. Migration chatbot 0030 (bot ya demo) na apps 0081 (makala ya chatbot) zinabadilisha maandishi ya zamani tu. Miadi (`appointments.py`) na duka hazitumii AI wala kikomo. Lugha ya dashibodi EN/SW (`i18n.py`, `{% t %}`), wageni wa nje wanaanza Kiingereza; maandishi mapya yaongezwe kwenye `SW`.
- Namba za simu, jina la kisheria na bei za domain zina chanzo KIMOJA (`apps/contact.py`, `TLD_PRICES`); usiandike moja kwa moja kwenye templates, kwa sababu zilitofautiana mahali tofauti.
- Company profile ni brochure ya kurasa 12 "design D" (bluu #2E5BFF, machungwa #FF6B2C, navy #0B1530, Space Grotesk + DM Sans), jalada la bluu "style B", EN + SW; PDF zinatengenezwa mapema na kuwekwa git (`apps/static/profile/JamiiTek-Company-Profile[-SW].pdf`), kwa sababu xhtml2pdf haiwezi kuichora — ukibadilisha brochure, tengeneza PDF upya na commit.
- Nyaraka za kampuni (cheti cha BRELA n.k.) zinahifadhiwa kwenye DB (`CompanyDocument`, staff tu), kwa sababu bucket ya Supabase ni ya umma; hazikai git.
- Credentials za wateja (Manage → Clients & Sites → Credentials, `apps/vault_*.py`): superuser tu; password + "ziada" zimesimbwa kwa `FERNET_KEY`; kuona/kunakili/kuhariri kunahitaji code ya 2FA (au password) inayofungua dakika 15; password inaonekana sekunde 30; kila kitendo kwenye `VaultLog`; hakuna export/email. Kwa sababu ni siri za wateja — FERNET_KEY ikipotea hazisomeki.
- Newsletter (footer) inakubali tu maombi ya JS ya footer (`nt` = muda wa kujaza ≥2s), max 3 kwa IP/saa na 20 wapya kwa saa; spam inajibiwa "ok" bila kuhifadhi wala kutuma barua, kwa sababu Des 2026 bot ilijaza mamia ya email (email bombing).
- Dashibodi ya JamiiBot: muonekano unahifadhiwa kwenye cookie `jb_look` (`muundo.rangi`) na kusomwa na `context_processors.look`, ili ukurasa uchorwe na rangi zake bila DB. Rangi zote ni vigezo vya `base.html` (`--ink`, `--panel`, `--acc`…); kurasa za portal zisitumie rangi ngumu. "Online" na taarifa za papo hapo (`chatbot/pulse.py`) ziko kwenye RAM, dashibodi inauliza `/chatbot/live/` kila sekunde 1 kwa tiketi iliyosainiwa yenye bot ZOTE za akaunti (`pulse.account_bots`, hakuna session wala DB; tovuti inaweza kutumia bot tofauti na iliyochaguliwa), jamiitek.com inatuma ishara ya kwanza kwa script ndogo juu ya `site/base.html` (kidirisha chenyewe kinapakiwa baadaye), kwa sababu seva ni process MOJA (gunicorn worker 1) na WebSocket/SSE zingeshika threads 4 pekee. Ukiongeza workers, pulse lazima ihamie Redis/DB.
- Hero ya homepage ibaki ya asili (`hero-devices.webp` + kiputo cha JamiiBot), kwa sababu mmiliki alikataa redesign (PR #113 ilirudishwa na PR #114).
- Kwenye simu, company profile inajipanga upya (si kupunguzwa ukubwa) na ina kitufe cha Download kinachoelea, kwa sababu maandishi yalikuwa madogo mno.
- Channel ya YouTube `@jamiitek` (id `UCc3sqibSgctHd2gshbb_vOg`) iko kwenye footer na `sameAs`, kwa SEO ya brand.
- Footer na `sameAs` zina akaunti za JamiiTek tu (Facebook, Instagram, TikTok, YouTube + kitufe cha WhatsApp kutoka `contact "wa"`); GitHub (akaunti binafsi ya mmiliki) iliondolewa Des 15 2026 kwa agizo lake. Usiirudishe.
- Bot za WhatsApp hazikati tamaa: bridge (`bridge/sessionManager.js`) inajaribu haraka mara 20 kisha kila dakika 5 milele, na `check_bot_sessions` (kila dakika 10) inawasha upya session iliyokatika >10 min (si logged_out/waiting_qr), kwa sababu Des 2026 bot 11/11 zilibaki chini baada ya bridge kusimama.
- Bridge (`bridge/`) ni service tofauti Render (`jamiitek-bridge`, haimo `render.yaml`): ukibadilisha code yake, deploy service hiyo pia.
- `jamiitek.onrender.com` na `jamiitek.com` (bila www) zinaelekezwa 301 kwenda `www.jamiitek.com` (`apps/seo/canonical_host.py`), kwa sababu Des 2026 search engines ziliorodhesha nakala ya onrender. Webhooks, API, cron, tasks, pay, bridge, admin/manage/portal na POST zote HAZIELEKEZWI (Meta/Pesapal/Brevo zimewekwa na URL ya onrender). Ukiongeza njia mpya ya mashine, iongeze kwenye `SKIP_PREFIXES`.
- Kila huduma kuu (website, app, chatbot, WiFi) ina ukurasa wake EN + SW (`apps/seo/landing.py`, hreflang + Service/FAQ schema); Kiingereza ndiyo chaguo-msingi (x-default, footer, viungo), kwa sababu mmiliki aliagiza hivyo, kwa sababu Des 2026 huduma zote zilikuwa `/service/` moja na Google haikuwa na ukurasa wa kuonyesha kwa kila utafutaji. Ongeza huduma mpya hapo, si template mpya.
- JamiiBot (`apps/chatbot/`): bot za default zinatumia Gemini Flash ya bure kwanza na Groq kama akiba (Gemini ikijibu 429 inapumzika dakika 10), kwa sababu mmiliki alichagua "ya bure" na Groq ina tokens 6,000/dakika kwa akaunti nzima. Prompt inabeba maarifa yanayohusika na swali tu (`brain.py`, BM25 bila maktaba mpya; maarifa madogo yanaenda yote), bidhaa + stock, oda za mteja na muda wa EAT. `guard.py` inakagua kila jibu: bei au namba ya simu isiyo kwenye maarifa → jibu linaandikwa upya mara moja, likishindwa tena → jibu salama. Nyaraka (`BotDocument`, `documents.py`): link ya tovuti (ukurasa + kurasa 5 za site hiyo hiyo, IP za ndani zimezuiwa), PDF/DOCX/TXT/CSV ≤5MB au maandishi; tunahifadhi maandishi tu (max 10, 60k kila moja, 200k jumla).
- JamiiBot inaona picha (`vision.py`): bridge inapakua picha ≤1.5MB (body ya Django ina kikomo cha 2.5MB) na kuituma base64; Gemini Flash inaeleza picha na maelezo yanaingia kwenye ujumbe wa mteja na historia; picha ya malipo kwenye duka inasomwa namba ya muamala kwa ajili ya mmiliki. Picha haihifadhiwi. Gemini ikishindwa, jibu la zamani ("Nimepokea picha yako") linabaki.
- JamiiBot haibadilishi jina usilolijua (sheria ya 8 kwenye `build_system_prompt`): mteja aliuliza "JamiiLite" bot ikajibu kuhusu "JamiiTek". Sasa inatumia jina alilotaja, inasema haina taarifa na inaelekeza kwa timu. Demo seed (`demo_seed.py`) sasa ina JamiiLite 5G (WiFi hotspot).
- Ukurasa wa Knowledge unaonyesha kilichosomwa: kila ukurasa wa tovuti unaanza na mstari `Ukurasa: <link>` ndani ya `BotDocument.content` (hakuna mabadiliko ya DB), dashibodi inaorodhesha kurasa na herufi zake, inaonya chini ya herufi 400, inaonyesha maandishi yote na kitufe cha kusoma link upya. Kisanduku "Test what … knows" (`?jaribu=`) kinatumia `brain.explain` kuonyesha vipande vitakavyotumika, bila kuita AI. Kusoma tovuti kunaruka kurasa za login/jisajili/cart na kunachukua `meta description` (tovuti za JavaScript).
- Link na faili zinachambuliwa kabla ya kuhifadhiwa (`digest.py`): kwanza bila AI (menyu, vitufe, cookies na mistari inayojirudia kwenye kurasa zinaondolewa), kisha Gemini Flash (mara moja kwa kila link/faili) inachukua taarifa zinazomsaidia mteja tu na kuzipanga chini ya vichwa (huduma, bei, mawasiliano, saa...). Mstari wowote wenye namba isiyo kwenye chanzo unatupwa. AI ikisema hakuna taarifa → link inakataliwa; AI ikikosekana (429, hakuna key) → maandishi yaliyosafishwa yanahifadhiwa kama yalivyo. Maandishi aliyobandika mmiliki hayapangwi. `content` inaanza na `Imepangwa kutoka herufi: N` na `Ukurasa: <link> · N` (hakuna mabadiliko ya DB); bot inasoma `documents.body_of()` tu.
- Mtiririko wa JamiiBot (Des 21, 2026, `apps/chatbot/flow.py`): mazungumzo mapya yanaanza na salamu ya mmiliki PEKE YAKE (swali moja), WhatsApp na website — hakuna tena swali la jina la papo hapo ("Kwa njia, nikuite nani?", ambalo lilikuwa tafsiri ya "By the way" na swali la pili mfululizo). `flow.learn` (kabla ya AI) inakumbuka jina ("naitwa Asha", au jibu fupi baada ya bot kuuliza) na namba ya simu zilizotolewa wakati wowote; `flow.after_reply` inakumbuka kama AI imeshauliza jina/namba; `flow.context_text` inaiambia AI: usiulize jina kwenye jibu la swali la kwanza, uliza mara MOJA tu kwenye ujumbe usio na swali jingine, usiulize tena kilichokwisha tolewa, swali moja kwa ujumbe. `collect_name`/`collect_phone` za mmiliki bado zinaamua kama vinaombwa. Kanuni 22 ya `build_system_prompt`: AI isitafsiri misemo ya Kiingereza neno kwa neno. Migration 0031 inabadilisha salamu ya bot ya JamiiTek yenye "kuhudumia wateja wako".
- Gemini (Des 15, 2026): `gemini-2.5-*` inarudisha 404 kwa key mpya, na Gemini 3+ inakataa `thinkingBudget: 0` (HTTP 400). Default sasa ni `gemini-3.8-flash` (Pro: `gemini-3.1-pro-preview`); `llm.generation_config` inatuma `thinkingLevel` (`minimal` kwa Lite, `low` kwa nyingine) na ikipata 400 inajaribu tena bila `thinkingConfig`. Picha (`vision.py`) zinatumia `llm.resolved_model()` na config ile ile.
- Kupanga maarifa kunatumia `llm.gemini_chat` (njia ile ile ya majibu ya bot, inabadilisha model iliyoondolewa na Google) na mmiliki anaambiwa sababu kama AI ilishindwa (inapumzika baada ya 429, key imekataliwa, muda umeisha). Kurasa za lugha nyingine (`?lang=`, `?hl=`...) haziisomwi kwa sababu zinarudia ukurasa ule ule.
- Fomu ya maoni ya wateja `/feedback/` (`?lang=sw`, `apps/feedback_views.py`, model `ClientFeedback`): mmiliki anaituma kwa wateja aliowatengenezea website. Inahifadhi maoni + ruhusa ya kuonyesha maneno yao jamiitek.com (mmiliki aliamua Des 13 kutouliza kuhusu link ya "Website by JamiiTek"), kisha KILA mteja anaonyeshwa link ya review ya Google (`contact()['google_review']`, env `GOOGLE_REVIEW_URL` si lazima), kwa sababu Google inakataza kuchuja kwa nyota (review gating) na zawadi kwa review. Admin → Client feedback → action inatengeneza Testimonial iliyofichwa kwa walioruhusu tu. Ukurasa ni noindex.
- Makala za blog za Kiswahili zinaongezwa kwa data migration (mfano `0074_makala_za_kiswahili.py`, inaruka slug iliyopo, haifuti ikirudishwa nyuma), kwa sababu makala ziko DB na Render free plan haina Shell. Kila makala ijibu swali halisi la mteja, isirudie makala iliyopo (mmiliki aliagiza Des 13), itumie bei kutoka vyanzo vyake tu na iunganishe na kurasa za `/sw/huduma/`. Rasimu ziko folder ya project `jamiitek-seo/makala-za-kiswahili/`.
- FAQ ya makala iandikwe kama h2 yenye "Maswali" au "FAQ" ikifuatiwa na h3 (swali) + aya (jibu), kwa sababu body inasafishwa (`clean_html` inaondoa `<script>`), kwa hiyo FAQPage schema inajengwa na `apps/blog_seo.py` kutoka HTML hiyo.
- AI newsroom (`apps/news_blog.py`) inaandika kutoka habari KAMILI (RSS `content` au ukurasa wenyewe, bila menyu na maoni ya wasomaji), habari fupi kuliko `MIN_SOURCE_CHARS` (700) inarukwa, temperature 0.2, urefu 250-700 kulingana na ukweli, link ya chanzo inawekwa na code, na `check_facts` inaorodhesha sentensi zisizo kwenye chanzo kwenye sehemu ya mhariri ("Check before publishing"); uchaguzi unaruka maoni, tuzo, utalii na siasa zisizo na athari ya kibiashara. Kwa sababu Des 14 2026 rasimu zilibuni "Geneva" na mikataba: AI ilipewa kichwa na sentensi 1-2 tu ikatakiwa maneno 450-800.
- Vionjo vya makala (Des 16 2026, agizo la mmiliki): kila makala ya blog isiyo habari (`is_news=False`) iliyochapishwa tangu `grace.VIONJO_FROM` (16 Des 2026; makala za WhatsApp na iPhone ziko `SHARED_BY_HAND` kwa sababu vionjo vyake vilichapishwa kwa mkono) inapata kazi ya Grace `grace:kionjo:<pk>` (ref `blog:<pk>`): kisa kinaanza, kinasimama kwenye swali bila hatua, kisha "Soma makala kamili" + link, bila WhatsApp. Ukikubali: Facebook = kadi ya link; Instagram = jalada la makala (webp → JPEG kwa Pillow, linawekwa Facebook kama picha isiyochapishwa ili kupata link ya JPEG) na mstari "🌐 Soma makala kamili: www.jamiitek.com/blog". Post ya kila siku (`_blog`) inaruka makala zenye kionjo chake. Instagram ikishindwa, Facebook haiguswi.
- Dawati la Jamii (`apps/dawati_jamii.py`, Jumanne/Ijumaa kupitia `/tasks/news/`, au `manage.py dawati_jamii [--force|--ishara]`): ishara za bure (Google Trends TZ, Google News kwa Kiswahili, BBC Swahili, `DAWATI_EXTRA_FEEDS`, maswali ambayo JamiiBot ya JamiiTek haikujibu, comments za Facebook; namba na email zinaondolewa) → AI inachagua mada 3 → rasimu 1 ya Kiswahili (kisa cha mfano + hatua) yenye `EDITOR_MARKER` na vyanzo rasmi vya kukagua, kwa hiyo haichapishiki bila mhariri → kazi ya Grace `grace:jamii:<tarehe>` yenye mada zote 3. Haichapishi chochote yenyewe; bot za wateja haziguswi. Kwa sababu mmiliki alitaka timu ya blog iangalie changamoto za jamii na hisia za watu.
- Login iliyotumwa mara mbili (Des 15 2026 mteja alipata "Forbidden (403) CSRF verification failed" baada ya kubonyeza Sign in mara mbili; ya kwanza ilimwingiza na `login()` ikabadilisha token): `CSRF_FAILURE_VIEW = apps/csrf_failure.py` inampeleka aliyeshaingia kwenye `next` salama au ukurasa wa login (unaomrudisha dashboard), kwingine inaonyesha `403_csrf.html` ("Jaribu tena"); kurasa za login (portal, manage, builder, chatbot) zina `@never_cache`, na `auth/_shell.html` + `builder/auth.html` zinapakia `js/form-once.js` (fomu inatumwa mara moja). Ukiongeza ukurasa mpya wa login, uongeze kwenye `LOGIN_VIEWS`. Kitufe cha kutuma kinaandika maandishi ya `data-jt-wait` ("Signing in…") na kuzunguka. Kasi: dashboard ya portal inahesabu `health` kutoka orodha zilizoletwa (si COUNT), na `activity.rule_mode` iko kwenye cache dakika 10 (inafutwa `ActivityRule.save()`); nenosiri ni Argon2id ya OWASP (`apps/hashers.py`, 19 MiB t=2 p=1, ~10x haraka kuliko PBKDF2 kwenye CPU ndogo ya Render; mmiliki alikubali Des 16 2026); PBKDF2 inabaki kwenye `PASSWORD_HASHERS` kwa akaunti za zamani, zinasasishwa zikiingia.
- Portfolio: tumia `p.display_name` (si `p.title` — kazi nyingi zina title ya ".") na `p.secure_url` (https) kwenye templates.
- Dashibodi ya JamiiBot ni ya haraka: `static/js/jt-fast.js` (bila maktaba) inabadilisha `.jt-main`, topbar, sidebar na CSS/JS ya ukurasa (kati ya alama `jtCssA/B`, `jtJsA/B` kwenye `portal/base.html`) badala ya kupakia ukurasa mzima, inapakua mapema link kipanya kikikaa juu yake, na fomu zinatumwa kwa fetch. Link zenye `data-jt-modal` (mazungumzo) zinafunguka kwenye popup. Script za ukurasa zinaendeshwa ndani ya `{ }` ili `const` isirudiwe. Login/logout/setup/connect/export hupakiwa kawaida; link au fomu yenye `data-jt-full` pia. Sidebar inasoma bot mara moja (`chatbot/context_processors.portal`). Des 17 2026 (lengo < 0.8s): `account.bots_with_extras` inaleta bot + kifurushi + bot ya kwanza ya akaunti (`_jb_primary`, kwa `plans.account_sub`) + beji ya oda (`_jb_open_orders`) kwa swali MOJA; hesabu nyingi za ukurasa ni subquery ndani ya SELECT moja (`chatbot/onetrip.py`: dashboard na chati ya siku 7, Conversations, Reports). Vikomo vya maswali kwa kila ukurasa viko `BUDGET` (`apps/tests_jamiibot_speed.py`); Des 21 Contacts (2), Bots (2), Knowledge (3), Conversations na mazungumzo moja (3). Muundo wa Des 21 (William: "premium… kila button ikiguswa ionekane imeguswa"): `portal/base.html` ina rangi/fonts za wizard, vichupo 5 chini kwenye simu (`#jtTabs`, jt-fast inavibadilisha), `.jt-pressed` kwenye pointerdown, spinner (`interaction.css/js`, sasa zinapakiwa kwenye portal), na `.jt-main` inafifia mpaka ukurasa ufike (`jt:done`). Dashibodi haina Chart.js tena (chati ni HTML). Gunicorn ni `gthread` threads 4 (`GUNICORN_WORKER_CLASS`, `GUNICORN_THREADS`) ili ombi refu la Gemini/link lisizuie wengine.
- Kasi (Des 16 2026, lengo la mmiliki: kila ukurasa < sekunde 0.8): seva Render Oregon, DB Supabase Stockholm, kwa hiyo kila swali ~0.2s na mtandao Tanzania → Oregon ~0.4s. Kurasa za umma zinatoka RAM kama HTML kamili (`apps/page_cache.py`, CSRF token mpya kwa kila mgeni, upya kwa toleo la `public_cache` + kujengwa nyuma baada ya 120s); session, mtumiaji wa login na data ya dashibodi za panel ziko RAM (`apps/speed.py`, `cached_db`), views za blog/templates zinaandikwa kila dakika (`apps/deferred_counts.py`). Zote zinadhani process MOJA ya gunicorn (`WEB_CONCURRENCY` haipo); ukiongeza workers, settings zinarudisha session DB. `PAGE_CACHE=off` kwenye env inazima cache ya kurasa. `[slow]` kwenye logs = ombi > 0.8s; staff wanaona `Server-Timing` kwenye DevTools.
- Wizard ya JamiiBot `/chatbot/setup/` (Des 16 2026, mmiliki: "iwe professional ... ifunguke chini ya 0.4 second"): GET haigusi database. Hali (client, bot, bidhaa) iko RAM kwenye `chatbot/wizard_state.py`, inajazwa kwa swali moja la JOIN na kufutwa na signals za `ChatbotClient`/`BotConfig`/`BotService` (`apps.py ready()`); usajili unaijaza mapema pamoja na mtumiaji (`prime`). Template `portal/wizard.html` inajitosheleza (CSS na JS ndani, fonts swap, hakuna faili la nje la kusubiri), hatua zote 3 ziko kwenye ukurasa mmoja: JS inabadilisha hatua papo hapo na kutuma kwa `fetch` yenye kichwa `X-JT-Wizard: 1`, view inajibu JSON (`{'ok', 'errors': {field: ujumbe}}`); bila JS fomu zinatuma kawaida (redirect/400 yenye makosa kwa kila sehemu). Ukurasa ni `never_cache` (CSRF token mpya kila mara). Mtu asiye na bot akifungua `/chatbot/dashboard/` anapelekwa wizard bila maswali ya dashboard. Kikomo kisichoepukika: safari Tanzania → Oregon ni ~0.45s kabla ya byte ya kwanza.
- Inbox ya JamiiBot (`chatbot/inbox.py`): tag/maelezo/ban ni sehemu za `Conversation`, si `metadata`, kwa sababu `_process_message` inaandika `metadata` yote kutoka nakala yake na ingefuta mabadiliko ya mmiliki. Mteja aliyezuiwa: ujumbe wake unahifadhiwa lakini bot haijibu, haitumii AI na mmiliki haarifiwi (ukaguzi uko baada ya amri za mmiliki); ban inamtoa kwenye handoff.
- Chat ya moja kwa moja ya JamiiBot (`chatbot/livechat.py`, kama tawk.to): mmiliki anamjibu mteja kutoka ukurasa wa mazungumzo (WhatsApp inatumwa kupitia bridge; tovuti inahifadhiwa) au kwa WhatsApp `jibu <kumbukumbu> ujumbe` (kumbukumbu = herufi 6 za mwisho za funguo ya mgeni; `endelea <kumbukumbu>` pia). Jibu ni `Message` yenye `ai_model='mtu'`, uokoaji `'rescue'`, alama ziko `metadata` (`human_replied_at`, `rescued_for`), bila migration. Kidirisha cha tovuti kinauliza `GET /chatbot/web/<id>/poll/` (sek 4 mgeni akisubiri binadamu na dirisha wazi, 15 wazi bila handoff, 20 limefungwa akisubiri, hakiulizi vinginevyo) kwa sababu hakuna websockets kwenye process moja ya gunicorn. Mmiliki akijibu, bot inasimama kwa mteja huyo mpaka "Hand back to bot"/`endelea`. Mgeni wa tovuti asipojibiwa na binadamu ndani ya dakika 3 (`RESCUE_AFTER_MINUTES`), bot inamwambia ukweli, inaomba namba/email na inarudi kumhudumia (mara moja kwa kila handoff; si kwa handoff aliyoanzisha mmiliki wala wateja wa WhatsApp).
- Mipangilio ya kidirisha cha JamiiBot (`chatbot/widget_settings.py`, hatua 3 ya tawk.to): rangi, upande, lugha (sw/en), saa za kazi, kuficha kitufe nje ya saa, ukadiriaji 👍/👎 na dakika za uokoaji (1–30) ni sehemu za `BotConfig` (migration 0024); maandishi yote ya kidirisha na ya server kwa wageni yako `ws.TEXT`. Nje ya saa za kazi mgeni akiomba muhudumu anaambiwa papo hapo aache namba (bila kusubiri dakika). Kuficha "Inaendeshwa na JamiiBot" ni kwa usajili unaolipiwa tu (`can_hide_branding`), kwa sababu ndiyo matangazo ya bure. Kiungo cha moja kwa moja `/chatbot/c/<id>/` (noindex) ni kwa wasio na tovuti. Script ya kidirisha inakaa cache sek 60 saa za kazi zikiwashwa (300 vinginevyo) ili kuficha/kuonyesha kufuate saa. Kupakia faili kumeachwa kwa sababu kunahitaji hifadhi.
- Tickets za JamiiBot (`chatbot/tickets.py`, hatua 4 ya tawk.to, migration 0025): ticket inaundwa mgeni wa tovuti akiacha namba au email ndani ya saa 24 baada ya uokoaji (`metadata.rescued_at`), na mteja wa WhatsApp akiomba muhudumu nje ya saa za kazi (anaambiwa ukweli na namba ya ombi badala ya "subiri"). Ticket moja iliyo wazi kwa kila mazungumzo; namba/email ya pili inaijaza bila taarifa nyingine. Mmiliki anapata taarifa moja WhatsApp, anaona ukurasa `/chatbot/tickets/`, na anatumia `tiketi` (orodha) na `funga 12` kwa WhatsApp. Kiungo cha Tickets kwenye sidebar hakina hesabu ili kisiongeze query kwa kila ukurasa. Kujibu kwa email kutoka dashboard kumeachwa kwa sababu hakuna huduma ya kutuma email kwa wateja wa wamiliki.
- Salamu za kiotomatiki na wageni walio mtandaoni za JamiiBot (`chatbot/triggers.py` na `chatbot/visitors.py`, hatua 5 ya tawk.to, migration 0026): mmiliki anaweka hadi salamu 5 (`BotConfig.widget_triggers`: maneno, sekunde 0–120, sehemu ya anwani ya ukurasa, wote/wapya/wanaorudi); kidirisha kinachagua ya kwanza inayolingana na kuionyesha juu ya kitufe mara moja kwa kipindi (si kwenye kiungo cha moja kwa moja). Ikibonyezwa inakuwa ujumbe wa kwanza wa bot (`ai_model='trigger'`); server inakubali tu maneno yaliyo kwenye orodha ya mmiliki. Kidirisha kinatuma `POST /chatbot/web/<id>/seen/` ukurasa ukifunguka na kila sek 60 ukiwa wazi (kinasimama baada ya saa 3); `WebVisitor` inahifadhi anwani bila ?query, host ya alikotoka na kurasa; mtandaoni = ishara ndani ya sek 120; wageni wa zamani ya siku 30 wanafutwa kidogo kidogo. Ukurasa `/chatbot/visitors/` unajisasisha kila sek 15; "Say hi" ni `livechat.human_reply` kwenye mazungumzo ya mgeni (yanaundwa kama hayapo), na `seen` inarudisha `wake` ili kidirisha kiulize; `initial_cursor` ya mgeni ambaye hajawahi kuandika inaanzia mazungumzo yalipoanza (si zaidi ya siku 1) ili salamu hiyo imfikie.
- CRM ya JamiiBot (`chatbot/crm.py`, hatua 6 ya tawk.to, migration 0027 `Deal`): Contacts ni mazungumzo moja = mteja mmoja (tovuti na WhatsApp hayaunganishwi); namba inatoka `customer_phone` halisi (si LID ya tarakimu 15+ wala funguo ya tovuti), `metadata.provided_phone`, ticket au oda, email kutoka ticket; ticket/oda zinasomwa kwa swali moja kwa ukurasa mzima, ukurasa unaonyesha 300 za karibuni na CSV (`?export=csv`) hadi 5,000. Kichujio cha tag kinachujwa kwa Python juu ya mazungumzo 2,000 ya karibuni (SQLite haiwezi `JSONField __contains`). Deal ina hatua new/talks/won/lost; `closed_at` inawekwa ikiingia Won/Lost na kufutwa ikirudi; ubao unaonyesha Won/Lost za siku 90 tu. Reports (`crm.report`): muda wa jibu la kwanza ni kutoka `handoff_at` hadi ujumbe wa kwanza wa `livechat.HUMAN` (handoff za `owner` hazihesabiwi), na kinachoonyeshwa ni median; asiyejibiwa = handoff bila ujumbe wa timu.

## 📐 Conventions
- Naming: snake_case (Python), majina ya views/urls yanayoeleweka; CSS ya ukurasa iko ndani ya template yake.
- Mtindo wa code: comments, docstrings na commit messages kwa Kiswahili; kila view ya staff ina `@staff_required`; tests mpya kwenye `apps/tests.py` (au tests za app husika); endesha tests zote kabla ya ku-push.
- Lugha ya UI: Kiingereza, na toleo la Kiswahili (`?lang=sw`) pale lilipopo. Mmiliki anawasiliana kwa Kiswahili.
- Git workflow: kazi kwenye branch `claude/youthful-cerf-1oynuh` (ianze upya kutoka `origin/main` baada ya kila merge) → onyesha screenshots kabla ya ku-push mabadiliko ya UI → uliza "Nikufungulie PR?" → fungua PR tu akisema "fungua". Mmiliki anamerge haraka; kitu kilichopushiwa baada ya merge kinahitaji PR mpya.
- Epuka: picha za AI zenye maandishi bandia; bei/namba zilizoandikwa moja kwa moja; kuweka siri, `.env`, vyeti au nyaraka za wateja kwenye git; picha nzito (tumia WebP iliyobanwa).

## ✅ Hali ilivyo sasa
Imekamilika:
- Company profile mpya EN/SW (web + PDF), mpangilio wa simu, kitufe cha Download kinachoelea, link kwenye sidebar
- Jina la kisheria + BRELA kwenye footer, invoices, mikataba, risiti, proposals, privacy policy, company profile na schema
- Manage → Company Documents (nyaraka salama kwenye DB)
- Manage → Credentials: vault ya logins za wateja (hosting, database, domain, email, admin) yenye 2FA + log
- Bot za WhatsApp zinajirudisha zenyewe (bridge haiachi kujaribu + Django inaziwasha upya)
- Link ya YouTube kwenye footer + schema; bei za domain na template kwenye homepage zinatoka vyanzo vyake (`TLD_PRICES`, `profile_brochure.py`)
- Kurasa 8 za huduma kwa SEO (website, app, chatbot ya WhatsApp, WiFi hotspot billing × EN/SW), ziko kwenye sitemap na footer
- Ukaguzi wa tovuti (Des 11): redirect ya domain rasmi, majina/https za portfolio, link ya Privacy (Terms iliondolewa — hakuna ukurasa), bei za "templates" (Home + Get started) kutoka vyanzo vyake, maandishi ya "QUANTUM_UI" yameondolewa

- JamiiBot yenye akili zaidi (branch `claude/jamiibot-smarter`): maarifa yanayohusika, bidhaa/oda, muda, ukaguzi wa bei na namba, Gemini ya bure + Groq akiba, kujifunza kwa link/faili (Knowledge → Teach from your website or files)
- JamiiBot inaona picha za wateja (bidhaa, ujumbe wa malipo) — inahitaji deploy ya bridge
- JamiiBot kama muuzaji (branch `claude/jamiibot-mauzo`, bado haijaunganishwa): sheria I.28–34 za huduma na mauzo kwa kila bot (pendekezo moja na bei, swali moja la kufuzu, hatua moja wazi, bila kushinikiza); `chatbot/leads.py` inaandika lead kwenye `Conversation.metadata['lead']` (anachotaka, bajeti, lini, hatua) bila jedwali jipya, na mteja "moto" anamfikia mmiliki kwa WhatsApp mara moja kwa siku 7 (swichi ile ile ya handoff); amri ya mmiliki `wateja`; taarifa ya handoff inaonyesha lead; Ibrahimu anatumia maneno ya nia ya `leads.BUYING`. Ufuatiliaji kwa wateja unabaki kwa Ibrahimu → Selvester (unasubiri idhini)
- Dashibodi mpya ya JamiiBot (branch `claude/jamiibot-muundo-mpya`, Des 21): design 3 (Studio, Pro, Bold) na rangi 4 (Royal Gold, Ivory Gold, Onyx Gold, Cobalt) kwenye kitufe "Look", Nyumbani mpya (nani anasubiri → hesabu za leo → yanayokusubiri → chati → hali ya bot), idadi ya wageni online na taarifa za ujumbe/handoff/oda papo hapo, akaunti mpya zinaanza Kiingereza
- Kufuta chat (branch `claude/jamiibot-delete-chats`, Des 21): mmiliki anafuta chat moja (kitufe Delete ndani ya chat) au nyingi (Select kwenye Conversations) na wageni (Select kwenye Visitors, hiari na chats zao) — `portal_extra_views.chatbot_conversations_delete` / `chatbot_visitors_delete`, mhudumu hawezi; mgeni wa tovuti anafuta chat upande wake (`web_clear`: bot inarudi, mmiliki anabaki na nakala, kitambulisho kipya); salamu juu ya kitufe ni kadi yenye pete ya rangi, picha na kitufe "Jibu"
- Mpangilio wa chat (branch `claude/jamiibot-chat-ui`, Des 21): kidirisha kinapanga ujumbe mfululizo wa mtu mmoja pamoja (jina juu ya wa kwanza tu), saa iko mwisho wa mstari, mstari "X amejiunga na mazungumzo" binadamu anapoingia; dashboard ya mazungumzo: mteja kushoto, wewe na bot kulia; "Say hi" ile ile mara mbili ndani ya saa 12 inakataliwa. Muundo 3 wa kidirisha (`BotConfig.widget_style`: classic, clean, royal; migration 0032), mmiliki anachagua kwenye Add to Website → Chat window settings; CSS ya kila muundo iko kwenye `STYLE()` ya webchat.py
- Dashibodi ya JamiiBot haipakii ukurasa mzima kila kubonyeza; mazungumzo yanafunguka kwenye popup; maswali ya database: Dashboard 3 (yalikuwa 9), Reports 5 (14), Conversations 4 (7), Billing 3 (7), Visitors 3 (6)
- Fomu ya maoni ya wateja `/feedback/` (EN/SW) yenye link ya review ya Google
- Makala 3 za Kiswahili za blog: bei ya website Tanzania, chatbot ya WhatsApp ni nini, kuanza biashara ya WiFi hotspot (migration 0074)
- Makala ya Kiswahili "Jinsi Ilivyokuwa Baada ya Kupoteza iPhone Yangu" (Find My iPhone; migrations 0077 + 0079, picha `static/images/blog/find-my-iphone-on-au-off.webp`). Slug ikibadilishwa, ongeza ya zamani kwenye `OLD_SLUGS` (`apps/blog_views.py`) ili ipate 301
- Makala ya Kiswahili "WhatsApp imedukuliwa? Jinsi ya kuirudisha" (migration 0078, picha `static/images/blog/whatsapp-imedukuliwa-jinsi-ya-kuirudisha.webp`)
- SEO ya makala: `apps/blog_seo.py` inatambua lugha (html lang, og:locale na `inLanguage` sw/en) na kugeuza sehemu ya "Maswali…"/"FAQ" (h2, kisha h3 = swali, aya = jibu) kuwa FAQPage schema
- Makala ya zamani ya MikroTik WiFi (EN) sasa inasema JamiiLite 5G iko hewani na jaribio la bure, si "coming soon" (migration 0075)
- JamiiLite 5G: majaribio bure siku 30, kisha TZS 10,000/mwezi (kama wifi.jamiitek.co.tz, ambayo inasoma siku kutoka kwenye mipangilio yake). Kurasa za huduma, homepage, makala na demo ya JamiiBot zinasema hivyo (migration 0076). Siku zikibadilishwa JamiiLite, badilisha hapa pia.
- Vionjo vya makala kwa Facebook + Instagram, na Dawati la Jamii la mada za blog (branch `claude/vionjo-na-mada-za-jamii`)
- JamiiBot hatua 1 ya tawk.to (PR #151, imeingia main): kujibu wageni wa tovuti na wateja wa WhatsApp kutoka dashboard, `jibu` kwa WhatsApp, kidirisha kinapokea majibu ya mtu, uokoaji wa chat baada ya dakika 3
- Wizard mpya ya JamiiBot: muonekano wa kitaalamu (hatua zenye namba, mifano, makosa kwa kila sehemu, hakikisho la WhatsApp kwenye kompyuta), haigusi database, hatua zinabadilika papo hapo
- JamiiBot hatua 2 ya tawk.to (branch `claude/jamiibot-inbox`): inbox moja (`chatbot/inbox.py`): kila safu inaonyesha kituo sahihi (tovuti · ref au WhatsApp) na ujumbe wa mwisho, vichujio Waiting/Website/WhatsApp/Banned + tag + utafutaji, safu 300 za karibuni; mmiliki anaweka tag, maelezo na ban kwa mteja (`Conversation.tags/notes/is_banned`, migration 0023) na majibu ya haraka (`BotConfig.quick_replies`, "/" kwenye kisanduku cha jibu)
- JamiiBot hatua 3 ya tawk.to (PR #156, iko hewani): kadi "Chat window settings" kwenye Add to Website yenye mfano unaobadilika, ukadiriaji kwenye inbox, kiungo cha chat cha moja kwa moja
- JamiiBot hatua 4 ya tawk.to (PR #157, iko hewani): tickets za ujumbe wa nje ya saa za kazi, ukurasa wa Tickets, amri `tiketi`/`funga N`, alama ya ticket kwenye mazungumzo
- JamiiBot hatua 5 ya tawk.to (PR #158, iko hewani): kadi "Welcome messages" kwenye Add to Website, salamu juu ya kitufe cha kidirisha, ukurasa wa Visitors wenye "Say hi"
- JamiiBot hatua 6 ya tawk.to (branch `claude/jamiibot-crm`, PR #159, inasubiri kuunganishwa): kurasa za Contacts (CSV), Deals (safu 4) na Reports (siku 7/30), kitufe "Add a deal" kwenye chat
- Kasi: kurasa za umma ~0.4s kutoka Tanzania (zilikuwa hadi 2.5s); panel inafunguka kutoka RAM ikitembelewa tena ndani ya dakika 2 bila badiliko
- Vifurushi vipya vya JamiiBot (branch `claude/jamiibot-plans`, PR moja, inasubiri "Unganisha"): Bure/1,000/5,000/10,000 + dola $2/$5/$10 kwa Pesapal, kikomo kinachosimamisha AI, kufuli za vipengele, top-up, mwaka, rufaa, miadi yenye kumbusho, bot 3 + wahudumu, usajili/kuingia/malipo kwa EN/SW
- "Switch app" (`includes/app_switcher.html`, portal · JamiiBot · builder) ni mstari mmoja mdogo unaofunguka (`<details>`, Esc/kubonyeza nje kunafunga) badala ya kadi 3 zilizo wazi, kwa sababu ilichukua nafasi kubwa kwenye sidebar (mmiliki, Des 16 2026); ndani ya popup za simu tumia `flat=1`

Inaendelea:
- Mmiliki kupakia cheti cha BRELA kwenye Company Documents (prod)
- PDF za company profile (`apps/static/profile/*.pdf`) bado zinasema JamiiBot TZS 15,000; ukurasa wa web umesasishwa — tengeneza PDF upya
- Kuthibitisha channel ya YouTube kwa simu (SMS ya Tanzania ilishindwa)

## 🐛 Bugs zinazojulikana
- `NewsSitemapNeverEmptyTest.test_quiet_days_keep_the_newest_post` inafeli hata kwenye main (Des 14 2026): inategemea tarehe.
- Maandishi ya DB (Services, Hero slides) yaliyoandikwa kwa mkono yanaweza kuwa na bei za zamani; migration 0072 ilirekebisha zilizojulikana (website 450,000, JamiiBot 5,000). Ukibadilisha bei, angalia admin pia.
- Bei kwenye ukurasa wa Services zinatoka DB (`Service`) — huenda zimepitwa na wakati.
- Screenshots za portfolio za zamani (Sep 2026) ni PNG ~500KB kila moja; homepage inapakia ~5MB. Rekebisho: Manage → Punguza picha → "Punguza sasa" (superuser; inaendesha `optimize_images --apply` nyuma, kwa sababu Render free plan haina Shell; faili za zamani hazifutwi).
- Kazi 4 za portfolio ziko chini (Agrohub, Mudandaza — suspended; kilimocom.ct.ws — error; nalalahouse.com — domain imeisha): ondoa `is_featured` admin au zirudishe hewani.
- Hakuna ukurasa wa Terms & Conditions (vifungu vya mkataba viko `docs/vifungu-vya-mkataba.md`).

## 🎯 Hatua zinazofuata (kwa kipaumbele)
0. Baada ya deploy ya redirect: wasilisha `https://www.jamiitek.com/sitemap.xml` Google Search Console (na URL Inspection → Request indexing kwa kurasa 8 za huduma), bonyeza Manage → Punguza picha → "Punguza sasa".
0. Baada ya merge ya JamiiBot: weka `JAMIIBOT_GEMINI_API_KEY` Render (key ya bure kutoka project mpya ya Google AI Studio, ili bot zisimalize quota ya blog/proposals); migration 0021 inaongeza `BotDocument`. Picha za wateja: baada ya merge, deploy `jamiitek-bridge` Render (code ya bridge imebadilika), la sivyo bot haitapokea picha.
0. Baada ya merge: hakikisha `FERNET_KEY` ipo Render (Credentials inaihitaji), kisha weka logins za wateja kwenye Credentials. Deploy `jamiitek-bridge` Render (code ya bridge imebadilika), kisha hakikisha `/health` inaonyesha connected = sessions.
0. Baada ya merge ya makala za Kiswahili: Search Console → Request indexing kwa makala 3 mpya; weka picha za cover admin (si lazima). Mada zinazofuata: gharama ya app Tanzania, domain .co.tz au .com.
0. Baada ya merge ya vifurushi: logs za Render ziwe na `Applying chatbot.0028`, `0029`, `0030` na `apps.0080`, `0081 ... OK`; akaunti ya Pesapal iwe imeruhusu malipo ya kadi kwa USD; maarifa ya bot ya demo (0768 146 230) yanaweza bado kuwa na bei za zamani kwenye DB (0030 inarekebisha sentensi za siku 7 tu) — yarekebishe kwenye dashibodi yake. Kurasa nyingine za dashibodi bado ni Kiingereza tu.
0. JamiiBot dashibodi mpya (branch `claude/jamiibot-muundo-mpya`) inasubiri "Weka" ya William. Baada ya deploy: angalia `[slow]` za `/chatbot/` kwenye logs (lengo < 0.8s), na kwamba `/chatbot/live/` inajibu haraka. Baadaye: taarifa za simu dashibodi ikiwa imefungwa (service worker + Web Push); kurasa za ndani (Conversations, Contacts, Reports, Billing, Config) zipangwe upya kama Nyumbani.
1. Baada ya deploy: futa spam za newsletter (Admin → Newsletter subscribers → chuja kwa tarehe → chagua zote → Delete). Angalia homepage ina "From TZS 450,000" (kadi ya Website Development).
2. TIN ikipatikana: weka `JAMIITEK_TIN` Render; ongeza akaunti ya benki ya Jamii Digital Solutions kwenye invoices karibu na M-Pesa.
3. YouTube: mpango wa video 2/wiki, kuweka Shorts kwenye website, thumbnails za 16:9 kwa video ndefu.
4. Meta ads: video (4:5 feed, 9:16 reels) dhidi ya picha (thumbnail); kisha tangazo la sekunde 15 au la sekta moja kulingana na matokeo. Mafaili ya matangazo hayako kwenye repo.
5. Kufikiria kusajili "JamiiTek" kama trademark BRELA.
6. JamiiBot kama tawk.to (mpango wa hatua 6, kila moja PR yake, mmiliki asema "Anza"): 2) inbox moja ya tovuti + WhatsApp (PR #154, iko hewani); 3) mipangilio ya kidirisha (PR #156, iko hewani); 4) tickets kutoka jumbe za offline (PR #157, iko hewani); 5) triggers/salamu + wageni walio mtandaoni (PR #158, iko hewani); 6) CRM/deals/ripoti (PR #159, inasubiri kuunganishwa).

Ilisasishwa mwisho: 2026-12-21
