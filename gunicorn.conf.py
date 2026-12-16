"""
Mipangilio ya gunicorn. Gunicorn inasoma faili hili yenyewe (liko kwenye
folda inayoanzishwa) — linafanya kazi hata kama start command ya Render ni
`gunicorn jamiitek.wsgi` tu.

TIMEOUT: default ni sekunde 30. Kupakia ZIP ya website (picha nyingi kwenda
Supabase) kulizidi muda huo, gunicorn ikaua worker na mteja akaona
"Internal Server Error". Sasa ombi lina hadi sekunde 120.
"""
import os

timeout = int(os.getenv('GUNICORN_TIMEOUT', '120'))
graceful_timeout = 30
keepalive = 5

# THREADS: Render free ina worker MMOJA. Kwa worker ya "sync", ombi moja refu
# (bot ikiongea na Gemini sekunde 5–20, au kusoma link ya tovuti hadi dakika 1)
# lilikuwa linazuia kila ombi jingine — dashibodi ilisubiri hadi lile limalize.
# gthread: worker moja (RAM ile ile) lakini maombi 4 kwa wakati mmoja.
# Django ni salama kwa threads; kila thread ina muunganisho wake wa database.
# WORKERS: process moja. Session, mtumiaji wa login na kurasa za umma zinakaa
# kwenye RAM ya process hii (jamiitek/settings.py SINGLE_PROCESS). Settings
# zinasoma WEB_CONCURRENCY ile ile, kwa hiyo ukiiongeza zinajirekebisha.
workers = int(os.getenv('WEB_CONCURRENCY', '1'))
worker_class = os.getenv('GUNICORN_WORKER_CLASS', 'gthread')
threads = int(os.getenv('GUNICORN_THREADS', '4'))
