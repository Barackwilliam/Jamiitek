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
docs/claude/MAAMUZI-KAMILI.md  # maelezo KAMILI ya kila uamuzi na historia; soma sehemu husika tu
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
- `DATABASE_URL` au `DB_NAME DB_USER DB_PASSWORD DB_HOST DB_PORT`: database (`DB_PORT=6543` = transaction pooler; `DB_POOL_MODE` hiari); `REDIS_URL`: cache (lazima prod)
- `FERNET_KEY`: inasimba credentials za integrations (ikipotea, hazisomeki tena); `CRON_TOKEN TASKS_TOKEN`: kulinda endpoints za ratiba
- `JAMIITEK_PHONE JAMIIBOT_DEMO_WHATSAPP JAMIITEK_LEGAL_NAME JAMIITEK_REG_NO JAMIITEK_TIN`: mawasiliano na usajili
- `AI_PROVIDER GROQ_* GEMINI_* UNSPLASH_ACCESS_KEY`: AI na picha
- `GUNICORN_WORKER_CLASS GUNICORN_THREADS`: hiari (default gthread / 4)
- `JAMIIBOT_GEMINI_API_KEY` (key ya Gemini ya bure ya JamiiBot peke yake, project tofauti ya AI Studio) na `JAMIIBOT_AI` (`groq` = zima Gemini kwa bot): JamiiBot
- `BREVO_API_KEY BREVO_WEBHOOK_TOKEN EMAIL_* ALERT_EMAIL OWNER_NOTICE_* OWNER_COPY_FULL PAYMENTS_OWNER_EMAIL BLOG_REVIEW_EMAIL`: email
- `SUPABASE_URL SUPABASE_BUCKET SUPABASE_PRIVATE_BUCKET SUPABASE_STORAGE_LIMIT_MB STORAGE_ALERT_PERCENT SUPABASE_S3_*`, `CLOUDINARY_*`: storage
- `WHATSAPP_* WILLIAM_WHATSAPP WILLIAM_PHONE_NUMBER_ID BRIDGE_URL BRIDGE_API_KEY`: WhatsApp
- `PESAPAL_* NMB_ACCOUNT NMB_NAME`: malipo
- `TURNSTILE_* TELEGRAM_* GREEN_API_* RENDER_API_KEY RENDER_SERVICE_ID GSC_SITE_URL GSC_SERVICE_ACCOUNT_JSON BUILDER_* CHAT_LIMIT_* NEWSROOM_* SPOTLIGHT_AUTOPUBLISH DAWATI_EXTRA_FEEDS ACTIVITY_DIGEST_HOUR WORKERS_* WILIFE_URL SOCIAL_*`: nyinginezo
- `LEADSCOUT_ADMIN_URL LEADSCOUT_ADMIN_KEY STUDIO_ADMIN_URL STUDIO_ADMIN_KEY`: Manage → Huduma (admin ya scan na studio); kila key = `JAMIITEK_ADMIN_KEY` ya huduma husika
- `LEADSCOUT_SSO_SECRET STUDIO_SSO_SECRET`: kuingia admin ya scan/studio kwa akaunti ya Manage; kila moja = `MANAGE_SSO_SECRET` ya huduma husika (siri tofauti na `*_ADMIN_KEY`)
- `GSC_SERVICE_ACCOUNT_JSON` ni siri: Render tu, kamwe isitumwe chat/email/WhatsApp/GitHub.

## 🧩 Bidhaa za JamiiTek na jinsi zinavyounganishwa
Sheria ya mmiliki (Des 31 2026): "Studio, leadscout, JamiiTek zote zipo kwenye repo tofauti na zimehostiwa render kwa account tofauti zikiwa na database tofauti pia ila zote zimeunganishwa na manage ya JamiiTek ... hata nikiongeza kitu kingine nitafanya hivyo". Bidhaa mpya = repo + Render + database yake, kisha iunganishwe na Manage.
| Bidhaa | Repo | Anwani | Inavyounganishwa na Manage |
|---|---|---|---|
| JamiiTek (hii) | `Barackwilliam/Jamiitek` | www.jamiitek.com | Manage yenyewe (`/manage/`), portal, blog, builder |
| JamiiBot | ndani ya repo hii (`apps/chatbot/`) + `bridge/` | www.jamiitek.com/chatbot/ | sehemu ya monolith; bridge ni service tofauti `jamiitek-bridge` (Render account nyingine) |
| LeadScout | `Barackwilliam/leadscout` | scan.jamiitek.co.tz | `/manage/huduma/scan/`, `/manage/wateja/` kwa `LEADSCOUT_ADMIN_URL/KEY` (`X-Admin-Key`); SSO `/manage/sso/scan/` kwa `LEADSCOUT_SSO_SECRET` |
| AI Marketing Studio | `Barackwilliam/jamiitek-studio` | studio.jamiitek.co.tz | `/manage/huduma/studio/` kwa `STUDIO_ADMIN_URL/KEY`; SSO `/manage/sso/studio/` kwa `STUDIO_SSO_SECRET` |
| JamiiKadi (jina la mmiliki Jan 2 2027, si "Michango") | `Barackwilliam/card` | (pendekezo: kadi.jamiitek.co.tz, haijawa hewani) | ukurasa `/services/digital-wedding-cards-tanzania/` + `/sw/huduma/kadi-za-harusi-tanzania/` (`landing.py` `'kadi'`, `KADI_*`); Manage bado: Awamu 2 ni kuongeza `'kadi'` kwenye `SERVICES` za `apps/services_admin.py` + `apps/services_sso.py` |
| JamiiLite 5G | `Barackwilliam/jamiilite-5g` (+ `jamiilite-app`) | wifi.jamiitek.co.tz | haijaunganishwa na Manage; jamiitek.com inaiunganisha kwa link tu (`/jisajili/`, `apps/seo/landing.py`) |
| wILife | `Barackwilliam/wILife` | www.wlife.online | `apps/wafanyakazi/wilife.py`: ripoti/idhini za timu ya AI kwa `WILIFE_URL` + `WORKERS_API_TOKEN` |
Header ina menyu moja ya **Products** (`site/_header.html` `.nav__dd`, `site/_side.html` sehemu "Products"): JamiiBot, JamiiLite 5G, JamiiKadi, Scan, AI Studio; bidhaa mpya iongezwe kwenye zote mbili. Kila huduma ina `GET /api/admin/summary/` (header `X-Admin-Key`); Manage haisubiri huduma (nakala ya RAM, upya kwa thread). Mpango ni kuunganisha `SERVICES` mbili kuwa orodha moja (pendekezo, halijafanyika).

## 🧭 Maamuzi muhimu
Mstari mmoja kwa kila uamuzi; maelezo kamili (sababu, files, tarehe, maneno ya mmiliki): `docs/claude/MAAMUZI-KAMILI.md`.
- Brand ni JamiiTek, jina la kisheria Jamii Digital Solutions (BRELA 723586); nyaraka zitumie `{% contact "legal_line" %}`; KAMWE "JamiiTek Ltd".
- Bei (TZS, mmiliki Des 12): template 180,000; hosting ya template mwaka 1 bure kisha 15,000/mwezi (`BuilderPricing.yearly_hosting_price`=180,000); website kamili 450,000 (`WEBSITE_FROM`, "Acha 450,000"); mfumo 500,000; app 650,000; domain `TLD_PRICES` (.co.tz 22,000, .com 36,000); JamiiBot Bure/1,000/5,000/10,000. `OnePricePerThingTest` inazilinda.
- Namba za simu, jina la kisheria, bei za domain: chanzo KIMOJA (`apps/contact.py`, `TLD_PRICES`), usiandike moja kwa moja kwenye templates.
- Vifurushi vya JamiiBot (`chatbot/plans.py`): Bure/Starter `mwanzo`/Business `basic`/Pro `pro`, $2/$5/$10 nje ya TZ; hakuna majaribio, usajili unaanza Bure; kikomo kinasimamisha AI kweli; `gates.requires` kwa kufuli.
- JamiiBot AI: Gemini Flash ya bure kwanza, Groq akiba (429 = pumzika dak 10); `brain.py` BM25 maarifa yanayohusika tu; `guard.py` inazuia bei/namba zisizo kwenye maarifa; default `gemini-3.8-flash` + `thinkingLevel`.
- JamiiBot: inaona picha (`vision.py`, ≤1.5MB, haihifadhiwi); haibadilishi jina usilolijua; maarifa yanachambuliwa kwa `digest.py`; salamu ya mmiliki peke yake mwanzoni, jina/namba vinaulizwa mara moja tu (`flow.py`).
- Inbox/tags/ban ni sehemu za `Conversation` (si `metadata`, ambayo `_process_message` inaandika upya); livechat, tickets, triggers, CRM ni hatua 2-6 za "kama tawk.to" (`chatbot/inbox|livechat|tickets|triggers|crm.py`).
- Dashibodi ya JamiiBot na Manage zinatumia `static/js/jt-fast.js` (hakuna kupakia ukurasa mzima); muonekano kwenye cookie `jb_look`; "online" iko RAM (`chatbot/pulse.py`) kwa sababu ni gunicorn worker MOJA. Ukiongeza workers, pulse/session/cache lazima zihamie Redis/DB.
- Kasi: lengo la mmiliki "Kila page kwenye mfumo mzima wa JamiiTek ifunguke chini ya sekunde 0.8" (Des 16); kurasa za umma kutoka RAM (`apps/page_cache.py`), panel `panel_cache` stale-while-revalidate (`apps/speed.py`); `[slow]` kwenye logs = > 0.8s; `PAGE_CACHE=off` inazima.
- Seva Render Oregon + DB Supabase Stockholm (~0.2s kwa swali): mmiliki alisema "Tuache" (Des 16), tusihamishe region.
- DB: `DB_PORT=6543` (transaction pooler) imewekwa Render Des 24 kwa "Weka" ya mmiliki (kurudisha = 5432); `jamiitek/db_pool.py` inazima server-side cursors; usitumie `SET`/advisory locks/LISTEN; `page_cache` inajenga nyuma kurasa 2 tu (`PAGE_CACHE_MAX_REFRESHES`).
- Bandwidth ya Render free (5GB/mwezi, Des 31): `apps/head_requests.py` ni middleware ya KWANZA (gunicorn inatuma mwili kwa HEAD; UptimeRobot ~28MB/siku); `/company-profile/pdf/` → 302 kwa `/static/profile/…<hash>.pdf` (Cloudflare inaihifadhi, jina safi kutoka `settings._static_headers`); `WHITENOISE_MAX_AGE` siku 1 (picha ya jina lile lile ikibadilika, purge Cloudflare). Usirudishe FileResponse ya PDF.
- `jamiitek.onrender.com` na `jamiitek.com` → 301 `www.jamiitek.com` (`apps/seo/canonical_host.py`); webhooks/API/cron/tasks/pay/bridge/admin/manage/portal/POST HAZIELEKEZWI. Njia mpya ya mashine → `SKIP_PREFIXES`.
- Kila huduma kuu ina ukurasa EN + SW (`apps/seo/landing.py`, hreflang + schema); Kiingereza ni default. Ongeza huduma hapo, si template mpya.
- Company profile: brochure ya kurasa 11 "design D", EN + SW; PDF zinatengenezwa (`build_profile_pdf`) na kuwekwa git; timu (majina/picha) HAIONYESHWI tena (mmiliki Des 22).
- Nyaraka za kampuni ziko DB (`CompanyDocument`), si bucket (ya umma) wala git.
- Picha & Faili za wateja (`apps/client_files_views.py`, `ClientFile`): bucket ya SIRI ya Supabase, staff tu kupitia Django (kuangalia picha/PDF = redirect kwa link ya muda ya Supabase, kupakua kunapita Django); tahadhari ya storage 80/90/95% (`apps/storage_usage.py`); picha moja tu inafunguliwa kwa wakati (RAM 512MB).
- Sehemu ya siri (`apps/client_vault_views.py`): `ClientFile.hidden`, `ClientFile.objects` haizioni kamwe; inafunguliwa kwa namba (hash `FileVaultPin`) kwenye Tafuta; mmiliki anaiweka mwenyewe `/manage/files/siri/namba/`, isitumwe kwa Claude.
- Credentials za wateja (`apps/vault_*.py`): superuser tu, `FERNET_KEY`, 2FA kufungua dak 15, `VaultLog`, hakuna export.
- Fomu `/fomu/chatbot-shule/`: hakuna sehemu ya lazima, haisemi "hiari"; majibu kwanza, faili baadaye. Usitumie `data-count` kwenye kurasa za `site/`.
- Newsletter: JS ya footer tu, ≥2s, kikomo kwa IP; spam inajibiwa "ok" bila kuhifadhi.
- Homepage (mmiliki Des 24): hero ya asili ibaki; kadi za bluu "Bluu ya chapa" (`.bleed`), simu "Bluu laini" (2A), kompyuta "Pande mbili" (A); AI core "B + B1"; ramani ya JamiiLite "kioo 3D"; card ya Website "Hatua 4"; card 8 za huduma: simu A, kompyuta B. Usibadilishe bila agizo.
- Blog (mmiliki Jan 1 2027: "ivutie zaidi" ya The Citizen): mtindo wa gazeti, vichwa serif nzito, ticker nyeusi, "In the headlines" = kadi za picha kubwa, "Latest" kadi ya krimu; makala isiyo na picha inapata jalada lililoundwa (`blog/_cover.html`, rangi `cover_hue`), KAMWE herufi moja; picha iliyoshindwa = rangi, si alt iliyovunjika. Picha hazikatwi: umbo likitofautiana >8% na kisanduku, `.fit` (contain + nakala iliyofifishwa nyuma, JS ya `_styles.html`); picha kuu ya makala = umbo lake halisi.
- Footer/`sameAs`: akaunti za JamiiTek tu (FB, IG, TikTok, YouTube `@jamiitek`, WhatsApp); GitHub ya mmiliki iliondolewa, usiirudishe.
- Bot za WhatsApp: bridge inajaribu milele; `check_bot_sessions` kila dak 10. Bridge ni service tofauti: ukibadilisha `bridge/`, deploy `jamiitek-bridge` pia.
- Blog: makala za Kiswahili kwa data migration (Render free haina Shell); FAQ = h2 "Maswali/FAQ" + h3 + aya (`apps/blog_seo.py`); newsroom inaandika kutoka habari kamili na `check_facts`; slug ikibadilika ongeza `OLD_SLUGS`. Newsroom haipendelei chanzo: vichwa kwa zamu (`interleave`), chanzo kimoja ≤ `MAX_PER_SOURCE` (2) kwa siku (`cap_per_source`); zamani TechCabal ilijaza nafasi zote. The Citizen ni `discover:` (link ya RSS inatafutwa kwenye ukurasa wao, cache siku 1); ripoti ya newsroom inaonyesha vichwa kwa kila chanzo.
- Social (Grace): vionjo vya makala FB + IG (`grace:kionjo:<pk>`), "Soma makala kamili", bila raw links; kila post inaonyeshwa kwa mmiliki kwanza; WhatsApp 0750 910 158 kwenye posts za mauzo tu. Dawati la Jamii linaandaa rasimu tu, halichapishi.
- Fomu ya maoni `/feedback/`: kila mteja anaonyeshwa link ya review ya Google (hakuna review gating).
- Login mara mbili: `apps/csrf_failure.py` + `@never_cache` + `js/form-once.js`; login mpya iongezwe `LOGIN_VIEWS`.
- Admin za scan/studio ziko ndani ya Manage (read-only + SSO ya superuser, HMAC token dak 2); hakuna DB ya pamoja kati ya huduma.
- Manage → Wateja: ubao wa leads wa LeadScout; HAKUNA ujumbe unaotumwa na seva (wa.me/mailto, staff anatuma mwenyewe).
- Portfolio: tumia `p.display_name` na `p.secure_url` kwenye templates.
- Salamu za sikukuu (`apps/holidays.py`, `apps/greetings.py`): sikukuu zote za TZ, ripoti kwa kila mpokeaji; email bila bendi nzito za rangi (dark mode).

## 📐 Conventions
- Naming: snake_case (Python), majina ya views/urls yanayoeleweka; CSS ya ukurasa iko ndani ya template yake.
- Mtindo wa code: comments, docstrings na commit messages kwa Kiswahili; kila view ya staff ina `@staff_required`; tests mpya kwenye `apps/tests.py` (au tests za app husika); endesha tests zote kabla ya ku-push.
- Lugha ya UI: Kiingereza, na toleo la Kiswahili (`?lang=sw`) pale lilipopo. Mmiliki anawasiliana kwa Kiswahili.
- Git workflow: kazi kwenye branch `claude/youthful-cerf-1oynuh` (ianze upya kutoka `origin/main` baada ya kila merge) → onyesha screenshots kabla ya ku-push mabadiliko ya UI → uliza "Nikufungulie PR?" → fungua PR tu akisema "fungua". Mmiliki anamerge haraka; kitu kilichopushiwa baada ya merge kinahitaji PR mpya.
- Epuka: picha za AI zenye maandishi bandia; bei/namba zilizoandikwa moja kwa moja; kuweka siri, `.env`, vyeti au nyaraka za wateja kwenye git; picha nzito (tumia WebP iliyobanwa).


## ✅ Hali ilivyo sasa
Imekamilika (orodha kamili: `docs/claude/MAAMUZI-KAMILI.md`):
- Salamu ya Mwaka Mpya 2027 (fataki + kadi, SW/EN, mara moja kwa kila kikao, inajifunga baada ya sekunde 8): `apps/static/js/newyear.js` + `includes/newyear.html` (base.html, site/base.html, ukurasa wa JamiiBot; si proposal_preview, Manage wala portal). Template inaipakia tarehe 1-7 Jan 2027 tu (saa za EAT, wiki 1 kwa ombi la mmiliki), JS inajizima 8 Jan 00:00 EAT; ondoa baada ya hapo.
- Tovuti ya umma EN/SW yenye kurasa 8 za huduma kwa SEO, blog (makala za Kiswahili + newsroom), redirect ya www, kasi ~0.4s kutoka Tanzania
- Manage: invoices, risiti, mikataba, proposals, company profile EN/SW (web + PDF), Company Documents, Picha & Faili (+ sehemu ya siri), Credentials, Salamu za sikukuu, Punguza picha, Scan/Wateja/Studio
- JamiiBot: vifurushi + Pesapal (TZS/USD), dashibodi mpya (design 3 × rangi 4), wizard, inbox, livechat, tickets, triggers, visitors, CRM, maarifa kutoka tovuti/faili, picha
- Bandwidth ya Render imepunguzwa (PR #246, Jan 1 2027): HEAD bila mwili, PDF ya company profile kupitia Cloudflare, picha za Picha & Faili kwa link ya Supabase; hatua 4 za Cloudflare (proxy, SSL Full strict, Cache Rule `/static/`, Tiered Cache) ni za mmiliki
- Fomu za `/feedback/` na `/fomu/chatbot-shule/`; timu ya AI (Grace n.k.) yenye vionjo vya social na Dawati la Jamii
Inaendelea:
- Mmiliki kupakia cheti cha BRELA kwenye Company Documents (prod); kuthibitisha channel ya YouTube
- PDF za company profile zinaweza bado kusema JamiiBot TZS 15,000 (haijathibitishwa tena) — tengeneza upya kama ndivyo

## 🐛 Bugs zinazojulikana
- `NewsSitemapNeverEmptyTest.test_quiet_days_keep_the_newest_post` inafeli hata kwenye main (Des 14 2026): inategemea tarehe.
- Maandishi ya DB (Services, Hero slides) yaliyoandikwa kwa mkono yanaweza kuwa na bei za zamani; migration 0072 ilirekebisha zilizojulikana (website 450,000, JamiiBot 5,000). Ukibadilisha bei, angalia admin pia.
- Tests 3 zinashindwa kwenye `main` (BentoBillingTest, NewsSitemapNeverEmptyTest, MessageLimitTest expired plan) — zinaonekana kutegemea tarehe; hazihusiani na audit log.
- Bei kwenye ukurasa wa Services zinatoka DB (`Service`) — huenda zimepitwa na wakati.
- Screenshots za portfolio za zamani (Sep 2026) ni PNG ~500KB kila moja; homepage inapakia ~5MB. Rekebisho: Manage → Punguza picha → "Punguza sasa" (superuser; inaendesha `optimize_images --apply` nyuma, kwa sababu Render free plan haina Shell; faili za zamani hazifutwi).
- Kazi 4 za portfolio ziko chini (Agrohub, Mudandaza — suspended; kilimocom.ct.ws — error; nalalahouse.com — domain imeisha): ondoa `is_featured` admin au zirudishe hewani.
- Hakuna ukurasa wa Terms & Conditions (vifungu vya mkataba viko `docs/vifungu-vya-mkataba.md`).


## 🎯 Hatua zinazofuata (kwa kipaumbele)
1. Unganisha PR #246 ukisema ndiyo, kisha hatua 4 za Cloudflare (dashboard ni ya mmiliki); hiari: UptimeRobot ielekeze `www.jamiitek.com` badala ya onrender (inakula ~28MB/siku).
2. JamiiKadi (repo `card`): merge ukurasa + Products BAADA ya kadi.jamiitek.co.tz kuwa hewani (CTA inaelekeza `KADI_SIGNUP`); mmiliki athibitishe `KADI_FROM` (20,000 ni pendekezo). Awamu 2: `/api/admin/summary/` + SSO kule, `'kadi'` kwenye `SERVICES` hapa, env `KADI_ADMIN_URL/KEY/SSO_SECRET` (majina ni pendekezo).
3. Deploy `jamiitek-bridge` (Render account nyingine) baada ya mabadiliko ya `bridge/`; hakikisha `/health` connected = sessions.
4. Search Console: request indexing kwa kurasa mpya/makala mpya; futa spam za newsletter admin.
5. Portfolio: ondoa `is_featured` kwa kazi 4 zilizo chini au zirudishe hewani.
6. TIN ikipatikana: `JAMIITEK_TIN` Render + akaunti ya benki kwenye invoices.
7. YouTube (video 2/wiki, Shorts), Meta ads, trademark ya "JamiiTek" BRELA (mawazo, hayajaanza).

Ilisasishwa mwisho: 2027-01-02
