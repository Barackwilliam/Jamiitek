# CLAUDE.md — JamiiTek

## 1. What this is
JamiiTek (www.jamiitek.com) is a Tanzanian digital agency's platform: public marketing site, client
portal, staff "Manage" back-office (invoices, receipts, contracts, proposals, company profile, hosting/
domain tracking), JamiiBot (AI WhatsApp chatbot SaaS) and a website Builder. Owner: William Eliya
Chipindi (Founder/CEO). Legal entity: **Jamii Digital Solutions**, BRELA business-name reg. no. **723586**.

## 2. Tech stack
- Python 3.12, **Django 5.1**, gunicorn, WhiteNoise (static, Brotli), django-jazzmin (admin).
- DB: **PostgreSQL on Supabase** (pooler); SQLite for tests. Cache: Redis in prod (`REDIS_URL`).
- Hosting: **Render** (`render.yaml`, `build.sh` = pip install → collectstatic → migrate).
- Storage: **Supabase Storage via S3 keys** (`apps/storage.py`) — bucket is PUBLIC.
- AI: Groq (default), Gemini, Anthropic (per-client keys for JamiiBot).
- PDFs: xhtml2pdf/reportlab (invoices, receipts, contracts); Playwright/Chromium only for the
  company-profile PDF build (offline, not on Render).
- Email: Brevo HTTP API (Render blocks SMTP); payments: Pesapal; WhatsApp: Cloud API + Baileys
  bridge (`bridge/`, Node); alerts: Telegram / Green API; captcha: Cloudflare Turnstile.

## 3. Project structure
- `jamiitek/` — settings (`settings.py`, `test_settings.py`), urls, wsgi.
- `apps/` — main app: models, views (`views.py`, `docs_views.py`, `management_views.py`,
  `receipt_views.py`, `contract_views.py`, `proposal_views.py`, `company_docs_views.py`…),
  `contact.py` (single source of phone numbers + legal name/reg no), `seo/schema.py` (JSON-LD),
  `profile_brochure.py`, `domain_checker.py` (`TLD_PRICES` = single source of domain prices),
  `management/commands/` (cron-like jobs, seeds, `build_profile_pdf`), `templates/`, `static/`.
- `apps/chatbot/` — JamiiBot. `apps/wafanyakazi/` — AI "staff" agents. `builder/` — site builder.
- `bridge/` — Node Baileys WhatsApp bridge (separate Render service).
- `website_types/` — JSON templates for the builder. `docs/` — contract clauses, credit kit.
- Root `*.md` (SOMA-KWANZA, DEPLOY, INTEGRATIONS, PESAPAL-DEPLOY…) — older ops notes in Swahili.

## 4. Run / build / test
```bash
pip install -r requirements.txt
cp .env.example .env            # fill locally; never commit .env
python manage.py migrate
python manage.py runserver
# Tests (offline: sqlite + locmem). Run collectstatic first in a fresh checkout.
export DJANGO_SETTINGS_MODULE=jamiitek.test_settings DEBUG=true
python manage.py collectstatic --noinput -v0 && python manage.py test      # ~415 tests
# makemigrations must also use test settings (default settings need SECRET_KEY)
python manage.py makemigrations apps --settings=jamiitek.test_settings
# Rebuild company-profile PDFs (needs playwright + chromium) after editing the brochure:
python manage.py build_profile_pdf [--lang en|sw|all] [--chromium /path/to/chrome]
```

## 5. Environment variables (names only — see `.env.example`)
Core: `SECRET_KEY DEBUG ALLOWED_HOSTS SITE_URL SITE_BASE_URL SSL_REDIRECT HSTS_SECONDS HSTS_SUBDOMAINS
SESSION_COOKIE_AGE STAFF_2FA_REQUIRED REDIS_URL` · DB: `DATABASE_URL | DB_NAME DB_USER DB_PASSWORD DB_HOST DB_PORT`
Security/cron: `FERNET_KEY` (losing it = integration credentials unreadable) `CRON_TOKEN TASKS_TOKEN`
Company: `JAMIITEK_PHONE JAMIIBOT_DEMO_WHATSAPP JAMIITEK_LEGAL_NAME JAMIITEK_REG_NO JAMIITEK_TIN`
AI: `AI_PROVIDER GROQ_API_KEY GROQ_MODEL GROQ_WHISPER_MODEL GEMINI_API_KEY GEMINI_MODEL UNSPLASH_ACCESS_KEY`
Email: `BREVO_API_KEY BREVO_WEBHOOK_TOKEN EMAIL_HOST EMAIL_PORT EMAIL_HOST_USER EMAIL_HOST_PASSWORD EMAIL_USE_SSL
EMAIL_TIMEOUT ALERT_EMAIL OWNER_NOTICE_EMAIL OWNER_NOTICE_DAILY_LIMIT OWNER_COPY_FULL PAYMENTS_OWNER_EMAIL BLOG_REVIEW_EMAIL`
Storage/media: `SUPABASE_URL SUPABASE_BUCKET SUPABASE_S3_ACCESS_KEY SUPABASE_S3_SECRET_KEY SUPABASE_S3_REGION CLOUDINARY_*`
WhatsApp: `WHATSAPP_MASTER_TOKEN WHATSAPP_WEBHOOK_VERIFY_TOKEN WHATSAPP_APP_SECRET WILLIAM_WHATSAPP
WILLIAM_PHONE_NUMBER_ID BRIDGE_URL BRIDGE_API_KEY` · Payments: `PESAPAL_* NMB_ACCOUNT NMB_NAME`
Other: `TURNSTILE_SITEKEY TURNSTILE_SECRET TELEGRAM_* GREEN_API_* RENDER_API_KEY RENDER_SERVICE_ID GSC_SITE_URL
GSC_SERVICE_ACCOUNT_JSON BUILDER_* CHAT_LIMIT_* NEWSROOM_* SPOTLIGHT_AUTOPUBLISH ACTIVITY_DIGEST_HOUR
WORKERS_* WILIFE_URL SOCIAL_FACEBOOK SOCIAL_LINKEDIN SOCIAL_INSTAGRAM SOCIAL_GITHUB SOCIAL_TWITTER SOCIAL_YOUTUBE`
**Secrets live only in Render → Environment.** `GSC_SERVICE_ACCOUNT_JSON` must never be pasted in chat,
email, WhatsApp or GitHub.

## 6. Key decisions (don't re-litigate)
- **Brand vs legal name:** "JamiiTek" is the brand; legal docs show "JamiiTek — a brand of Jamii Digital
  Solutions · BRELA Reg. No. 723586" via `{% contact "legal_line" %}` / `legal_short` (EN + `_sw`).
  Never write "JamiiTek Ltd" (it is not a limited company). TIN appears automatically once `JAMIITEK_TIN` is set.
- **Prices (TZS):** template website 180,000 + hosting 15,000/month; custom website from 350,000; system from
  500,000; mobile app from 650,000. Domains from `TLD_PRICES` (.tz 22,000, .co.tz 25,000, .com 36,000).
- **Company profile** = 12-page brochure "design D" (white, blue #2E5BFF, orange #FF6B2C, navy #0B1530, Space
  Grotesk + DM Sans), blue "style B" cover. EN + SW: `docs/profile_brochure.html` (shell/CSS) +
  `docs/brochure_pages_{en,sw}.html`. PDFs are **pre-built and committed** (`apps/static/profile/
  JamiiTek-Company-Profile[-SW].pdf`) because xhtml2pdf can't render it → rebuild + commit after any edit.
  Team and packages editable in admin (CompanyProfile → Brochure, `*_sw` keys for Swahili).
- **Company documents** (BRELA certificate etc.) are stored in the DB (`CompanyDocument`, staff-only,
  Manage → Documents → Company Documents), NOT in Supabase (public bucket) and NOT in git.
- **Homepage hero:** keep the original hero (`hero-devices.webp` + JamiiBot bubble). A redesign
  (silk-wave background) was shipped in PR #113 and reverted in PR #114 at the owner's request.
- Phone numbers, legal name, domain prices each have ONE source (`apps/contact.py`, `TLD_PRICES`) —
  never hard-code them in templates.
- YouTube channel `@jamiitek` (channel id `UCc3sqibSgctHd2gshbb_vOg`) is in footer + `sameAs` schema.

## 7. Conventions
- Owner communicates in **Swahili**; reply naturally in Swahili. Code comments, commit messages and
  docstrings are mostly Swahili — follow that. UI copy is English with Swahili variants (`?lang=sw`).
- **Workflow:** show screenshots before pushing UI changes → commit on branch `claude/youthful-cerf-1oynuh`
  (reset it from `origin/main` after each merge) → ask "Nikufungulie PR?" → open PR only on "fungua".
  The owner merges quickly; anything pushed after a merge needs a NEW PR.
- Run the full test suite before pushing; add tests for new behaviour in `apps/tests.py` (or app tests).
- Staff views use `@staff_required` (management_views); 2FA middleware applies to staff in prod.
- Static images: WebP, compressed; templates use `{% static %}`; avoid AI-generated images with fake text.
- Never commit secrets, `.env`, certificates or client documents.

## 8. Current state
Done (merged): company profile brochure EN/SW + PDFs + mobile layout + floating download button;
sidebar Company Profile link; YouTube link + schema; BRELA legal identity on footer/invoices/contracts/
receipts/proposals/privacy policy/schema; Company Documents in Manage; smaller team photos; domain prices
on homepage from `TLD_PRICES`; hero redesign reverted.
Known issues / inconsistencies:
- Homepage hero slide text (DB, admin → Hero slides) may still say "from TZS 150,000" → should be 350,000.
- `apps/templates/index.html`: JamiiBot "Starting from Tsh 5,000 /mo" vs hero "from TZS 15,000/month";
  "Domains from Tsh 15,000 /yr" (cheapest is now 22,000); "Templates from Tsh 15,000 /mo" (template is
  180,000 + 15,000/mo hosting). Confirm correct values with owner before changing.
- `apps/chatbot/demo_seed.py` still says "Kuanzia TZS 150,000" (demo data).
- Service prices on Services page come from DB `Service` rows — may be outdated.
- YouTube phone verification failed (Tanzanian SMS); retry later — not a code issue.

## 9. Next steps (priority order)
1. Owner: upload BRELA certificate in Manage → Company Documents (prod).
2. Fix remaining price inconsistencies above (after owner confirms JamiiBot/template prices).
3. Add `JAMIITEK_TIN` on Render once TIN is issued; add business bank account (Jamii Digital Solutions)
   to invoices next to M-Pesa.
4. YouTube: content plan (2 videos/week), embed Shorts on site, 16:9 thumbnails for long videos.
5. Meta ads: run video (4:5 feed, 9:16 reels) vs thumbnail image A/B; build a 15s cut / sector-specific ad
   based on results. Ad assets were generated outside the repo (not committed).
6. Consider registering "JamiiTek" as a trademark at BRELA.
