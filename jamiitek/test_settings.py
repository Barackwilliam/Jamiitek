"""
Offline test settings — sqlite, locmem cache/email, DEBUG.
Kwa uhakiki wa haraka bila Postgres/Redis/env halisi.
    python manage.py check --settings=jamiitek.test_settings
"""
import os
os.environ.setdefault('SECRET_KEY', 'test-only-key')
os.environ.setdefault('DEBUG', 'True')
# Tests za zamani zinatumia force_login ya staff; tests za 2FA zinaiwasha zenyewe
os.environ.setdefault('STAFF_2FA_REQUIRED', 'False')

from jamiitek.settings import *  # noqa

DEBUG = True
ALLOWED_HOSTS = ['*', 'testserver', 'localhost', '127.0.0.1']
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'test_db.sqlite3',
    }
}
CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'},
          # apps/public_cache.py — cache ya RAM ya kurasa za umma (kama settings.py)
          'local': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'jamiitek-public'},
          'pages': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'jamiitek-pages'},
          'fast': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'jamiitek-fast'}}
# Cache za kasi zinazimwa kwa tests za kawaida (zinabadilisha data kwa .update() kisha kusoma);
# tests zake zinaziwasha zenyewe — apps/tests_speed.py
PAGE_CACHE_ENABLED = False
PANEL_CACHE_SECONDS = 0
PANEL_ASYNC = False   # tests: nakala mpya inajengwa papo hapo (thread haioni data ya test)
DEFERRED_COUNTS = False
EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
PDF_PREWARM = False  # usiandae PDF kwenye thread wakati wa tests
