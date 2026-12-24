"""Kasi ya tovuti: picha zinapunguzwa, kurasa za umma zinatoka cache, HTML inabanwa."""
from io import BytesIO
from unittest import mock

from django.core.cache import caches
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.db import connection
from PIL import Image

from apps import storage
from apps.models import Service


def _jpeg(w=3200, h=2400):
    import random
    img = Image.new('RGB', (w, h))
    px = img.load()
    for x in range(0, w, 8):                     # maudhui yenye kelele kama picha halisi
        for y in range(0, h, 8):
            px[x, y] = (random.randint(0, 255), random.randint(0, 255), random.randint(0, 255))
    buf = BytesIO()
    img.save(buf, 'JPEG', quality=95)
    return buf.getvalue()


class OptimizeImageTest(TestCase):
    def test_big_photo_becomes_smaller_webp_within_2000px(self):
        data = _jpeg()
        new, ext = storage.optimize_image(data, 'jpg')
        self.assertEqual(ext, 'webp')
        self.assertLess(len(new), len(data))
        self.assertLessEqual(max(Image.open(BytesIO(new)).size), storage.OPTIMIZE_MAX_SIDE)

    def test_gps_and_exif_are_removed(self):
        img = Image.new('RGB', (2400, 1600), 'orange')
        exif = Image.Exif()
        exif[0x010F] = 'PhoneMaker'                 # Make
        buf = BytesIO()
        img.save(buf, 'JPEG', quality=95, exif=exif.tobytes())
        new, ext = storage.optimize_image(buf.getvalue(), 'jpg')
        self.assertEqual(ext, 'webp')
        self.assertFalse(dict(Image.open(BytesIO(new)).getexif()))

    def test_gif_pdf_and_broken_files_are_left_alone(self):
        self.assertEqual(storage.optimize_image(b'GIF89a...', 'gif'), (b'GIF89a...', 'gif'))
        self.assertEqual(storage.optimize_image(b'%PDF-1.4', 'pdf'), (b'%PDF-1.4', 'pdf'))
        self.assertEqual(storage.optimize_image(b'\xff\xd8\xffjunk', 'jpg'), (b'\xff\xd8\xffjunk', 'jpg'))

    def test_tiny_png_kept_when_webp_would_not_help(self):
        buf = BytesIO()
        Image.new('RGBA', (40, 40), (0, 0, 0, 0)).save(buf, 'PNG')
        data = buf.getvalue()
        self.assertEqual(storage.optimize_image(data, 'png'), (data, 'png'))

    @mock.patch.object(storage, 'is_configured', return_value=True)
    @mock.patch.object(storage, '_put', side_effect=lambda path, data, ct: {
        'success': True, 'url': path, 'path': path, 'size': len(data), 'ct': ct})
    def test_upload_stores_optimized_webp(self, _put, _cfg):
        from django.core.files.uploadedfile import SimpleUploadedFile
        f = SimpleUploadedFile('photo.jpg', _jpeg(), content_type='image/jpeg')
        r = storage.upload(f, folder='portfolio')
        self.assertTrue(r['success'])
        self.assertTrue(r['path'].endswith('.webp'))
        self.assertEqual(r['ct'], 'image/webp')


@override_settings(SUPABASE_URL='https://proj.supabase.co', SUPABASE_BUCKET='media')
class OptimizeImagesCommandTest(TestCase):
    def setUp(self):
        self.url = 'https://proj.supabase.co/storage/v1/object/public/media/services/2026/01/a.jpg'
        self.svc = Service.objects.create(service_type='Web', description='x', image=self.url)

    def _get(self, *a, **k):
        return mock.Mock(content=_jpeg(), headers={'Content-Type': 'image/jpeg'},
                         raise_for_status=lambda: None)

    def test_dry_run_changes_nothing(self):
        with mock.patch('requests.get', side_effect=self._get):
            call_command('optimize_images', stdout=BytesIO_text())
        self.svc.refresh_from_db()
        self.assertEqual(self.svc.image, self.url)

    def test_apply_uploads_and_updates_url(self):
        with mock.patch('requests.get', side_effect=self._get), \
             mock.patch.object(storage, 'is_configured', return_value=True), \
             mock.patch.object(storage, 'upload_bytes',
                               return_value={'success': True, 'url': 'https://proj.supabase.co/storage/v1/object/public/media/optimized/service/x.webp'}) as up:
            call_command('optimize_images', '--apply', stdout=BytesIO_text())
        self.svc.refresh_from_db()
        self.assertTrue(self.svc.image.endswith('.webp'))
        self.assertEqual(up.call_args[0][2], 'webp')

    def test_foreign_urls_are_ignored(self):
        Service.objects.filter(pk=self.svc.pk).update(image='https://elsewhere.com/a.jpg')
        with mock.patch('requests.get') as get:
            call_command('optimize_images', stdout=BytesIO_text())
        get.assert_not_called()


@override_settings(SUPABASE_URL='https://proj.supabase.co', SUPABASE_BUCKET='media')
class PortfolioImageShrinkTest(TestCase):
    """Picha za portfolio (PNG 300-600KB) zinapunguzwa hadi ≤1200px — kadi ni ≤650px."""
    URL = 'https://proj.supabase.co/storage/v1/object/public/media/portfolio/2026/01/a.png'
    NEW = 'https://proj.supabase.co/storage/v1/object/public/media/optimized/portfolioitem/b.webp'

    def _get(self, *a, **k):
        return mock.Mock(content=_jpeg(), headers={'Content-Type': 'image/png'},
                         raise_for_status=lambda: None)

    def test_portfolio_images_are_capped_at_1200px(self):
        from apps.management.commands.optimize_images import shrink
        with mock.patch('requests.get', side_effect=self._get), \
             mock.patch.object(storage, 'upload_bytes', return_value={'success': True, 'url': self.NEW}) as up:
            status, old, new, url = shrink(self.URL.replace('.png', '.jpg'), 'apps.PortfolioItem', apply=True)
        self.assertEqual((status, url), ('ok', self.NEW))
        self.assertLess(new, old)
        self.assertEqual(max(Image.open(BytesIO(up.call_args[0][0])).size), 1200)

    def test_admin_action_replaces_url_and_clears_home_cache(self):
        from django.contrib.admin.sites import site
        from django.contrib.auth import get_user_model
        from django.test import RequestFactory
        from apps import public_cache
        from apps.site_content import PortfolioItem

        item = PortfolioItem.objects.create(title='Shop', image=self.URL.replace('.png', '.jpg'))
        static = PortfolioItem.objects.get(live_url__icontains='wemasatanzania.org')   # picha ya /static/
        request = RequestFactory().post('/')
        request.user = get_user_model().objects.create_superuser('a', 'a@x.tz', 'p')
        admin = site._registry[PortfolioItem]
        with mock.patch('requests.get', side_effect=self._get), \
             mock.patch.object(storage, 'is_configured', return_value=True), \
             mock.patch.object(storage, 'upload_bytes', return_value={'success': True, 'url': self.NEW}), \
             mock.patch.object(admin, 'message_user'):
            before = public_cache._version()
            admin.optimize_images(request, PortfolioItem.objects.filter(pk__in=[item.pk, static.pk]))
        item.refresh_from_db()
        static.refresh_from_db()
        self.assertEqual(item.image, self.NEW)
        self.assertIn('/static/', static.image)
        self.assertNotEqual(public_cache._version(), before)        # ukurasa wa mwanzo utajengwa upya


def BytesIO_text():
    from io import StringIO
    return StringIO()


class PublicCacheTest(TestCase):
    def setUp(self):
        caches['local'].clear()

    def test_home_served_from_cache_then_refreshed_on_admin_edit(self):
        svc = Service.objects.create(service_type='Websites', description='d', show_on_home=True,
                                     summary='Old card', order=-1)
        self.client.get('/')                                   # inajaza cache
        with CaptureQueriesContext(connection) as q:
            resp = self.client.get('/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(q), 0, [x['sql'] for x in q.captured_queries])

        svc.summary = 'Fresh card text'
        svc.save()                                             # admin anahariri
        self.assertContains(self.client.get('/'), 'Fresh card text')

    def test_about_and_services_also_cached(self):
        for url in ('/About/', '/service/'):
            self.client.get(url)
            with CaptureQueriesContext(connection) as q:
                self.assertEqual(self.client.get(url).status_code, 200)
            self.assertEqual(len(q), 0, url)


class CompressionTest(TestCase):
    def test_html_is_gzipped_for_browsers_that_accept_it(self):
        resp = self.client.get('/', HTTP_ACCEPT_ENCODING='gzip, br')
        self.assertEqual(resp.get('Content-Encoding'), 'gzip')
        plain = self.client.get('/')
        self.assertIsNone(plain.get('Content-Encoding'))


# ══════════════════════════════════════════════════════════════
#  Kasi ya chini ya sekunde 0.8: cache ya HTML, session/login RAM,
#  panel, hesabu za views kwa makundi (apps/page_cache.py, apps/speed.py,
#  apps/deferred_counts.py)
# ══════════════════════════════════════════════════════════════
import re as _re
import time as _time

from django.contrib.auth.models import User as _User
from django.test import Client as _Client

PAGE_ON = dict(PAGE_CACHE_ENABLED=True, PAGE_CACHE_HOSTS={'testserver'}, PAGE_CACHE_FRESH_SECONDS=120)
_TOKEN = _re.compile(r'name="csrfmiddlewaretoken" value="([^"]+)"')


def _ping_off(test):
    p = mock.patch('apps.indexnow.ping')
    p.start()
    test.addCleanup(p.stop)


@override_settings(**PAGE_ON)
class AnonPageCacheTest(TestCase):
    def setUp(self):
        _ping_off(self)
        caches['pages'].clear()
        caches['local'].clear()

    def test_second_visit_comes_from_ram_without_database(self):
        first = self.client.get('/About/')
        self.assertEqual(first['X-Page-Cache'], 'MISS')
        with CaptureQueriesContext(connection) as q:
            hit = _Client().get('/About/')
        self.assertEqual(hit.status_code, 200)
        self.assertEqual(hit['X-Page-Cache'], 'HIT')
        self.assertEqual(len(q), 0, [x['sql'] for x in q.captured_queries])
        self.assertEqual(hit.content, first.content.replace(
            _TOKEN.search(first.content.decode()).group(1).encode(),
            _TOKEN.search(hit.content.decode()).group(1).encode()))

    def test_each_visitor_gets_own_working_csrf_token(self):
        self.client.get('/contact/')                         # inajaza cache
        a, b = _Client(enforce_csrf_checks=True), _Client(enforce_csrf_checks=True)
        ra, rb = a.get('/contact/'), b.get('/contact/')
        ta = _TOKEN.search(ra.content.decode()).group(1)
        tb = _TOKEN.search(rb.content.decode()).group(1)
        self.assertNotEqual(ta, tb)
        self.assertNotIn(b'__JT_CSRF_TOKEN__', ra.content)
        self.assertIn('csrftoken', ra.cookies)
        ok = a.post('/newsletter/subscribe/', {'csrfmiddlewaretoken': ta, 'email': 'x@example.com'})
        self.assertNotEqual(ok.status_code, 403)             # token ya cache inakubaliwa
        bad = a.post('/newsletter/subscribe/', {'csrfmiddlewaretoken': tb, 'email': 'x@example.com'})
        self.assertEqual(bad.status_code, 403)               # token ya mgeni mwingine haikubaliwi
        stranger = _Client(enforce_csrf_checks=True)
        self.assertEqual(stranger.post('/newsletter/subscribe/', {'csrfmiddlewaretoken': ta}).status_code, 403)

    def test_logged_in_pages_are_never_stored(self):
        staff = _User.objects.create_user('boss', password='x', is_staff=True)
        c = _Client()
        c.force_login(staff)
        c.get('/About/')
        resp = _Client().get('/About/')
        self.assertEqual(resp['X-Page-Cache'], 'MISS')       # staff hakuhifadhi chochote

    def test_logged_in_user_is_served_public_page_but_not_blog_post(self):
        from apps.models import BlogPost
        from django.utils import timezone
        BlogPost.objects.create(title='Kasi', slug='kasi', excerpt='x', body='<p>x</p>',
                                status='published', published_at=timezone.now())
        self.client.get('/About/')
        self.client.get('/blog/kasi/')
        staff = _User.objects.create_user('boss', password='x', is_staff=True)
        c = _Client()
        c.force_login(staff)
        self.assertEqual(c.get('/About/')['X-Page-Cache'], 'HIT')
        self.assertFalse(c.get('/blog/kasi/').has_header('X-Page-Cache'))

    def test_admin_edit_shows_at_once(self):
        svc = Service.objects.create(service_type='Websites', description='d', summary='Old card',
                                     show_on_home=True, order=-1)
        self.client.get('/')
        svc.summary = 'Fresh card text'
        svc.save()
        resp = _Client().get('/')
        self.assertEqual(resp['X-Page-Cache'], 'MISS')
        self.assertContains(resp, 'Fresh card text')

    def test_private_pages_and_other_hosts_are_skipped(self):
        self.assertFalse(_Client().get('/manage/').has_header('X-Page-Cache'))
        self.assertFalse(_Client().get('/blog/feed/').has_header('X-Page-Cache'))
        with override_settings(PAGE_CACHE_HOSTS={'www.jamiitek.com'}):
            self.assertFalse(_Client().get('/About/').has_header('X-Page-Cache'))

    def test_tracking_params_share_one_entry(self):
        self.client.get('/About/?utm_source=facebook&fbclid=abc')
        self.assertEqual(_Client().get('/About/')['X-Page-Cache'], 'HIT')
        self.assertEqual(_Client().get('/About/?lang=sw')['X-Page-Cache'], 'MISS')

    @override_settings(PAGE_CACHE_FRESH_SECONDS=0, PAGE_CACHE_REFRESH_SYNC=True)
    def test_old_page_is_served_and_rebuilt_behind_the_scenes(self):
        from apps.models import WebsiteType
        kind = WebsiteType.objects.create(name='Duka la mtandaoni A')
        self.client.get('/proposals/')
        WebsiteType.objects.filter(pk=kind.pk).update(name='Duka la mtandaoni B')   # bila signal
        stale = _Client().get('/proposals/')
        self.assertContains(stale, 'Duka la mtandaoni A')     # mgeni hasubiri ujenzi
        fresh = _Client().get('/proposals/')
        self.assertContains(fresh, 'Duka la mtandaoni B')     # anayefuata anaona upya


@override_settings(**PAGE_ON)
class DeferredCountsTest(TestCase):
    def setUp(self):
        _ping_off(self)
        caches['pages'].clear()
        from apps.models import BlogPost
        from django.utils import timezone
        self.post = BlogPost.objects.create(title='Kasi', slug='kasi', excerpt='x', body='<p>x</p>',
                                            status='published', published_at=timezone.now())

    @override_settings(DEFERRED_COUNTS=True)
    def test_blog_views_counted_even_from_cache_and_written_in_one_go(self):
        from apps import deferred_counts
        with mock.patch.object(deferred_counts, '_ensure_flusher'):
            for _ in range(3):
                _Client().get('/blog/kasi/')
            self.post.refresh_from_db()
            self.assertEqual(self.post.views, 0)             # ukurasa haukungoja database
            deferred_counts.flush()
        self.post.refresh_from_db()
        self.assertEqual(self.post.views, 3)

    @override_settings(DEFERRED_COUNTS=True)
    def test_template_funnel_counts_people_not_bots(self):
        from apps import deferred_counts
        from apps.models import TemplateFunnel, WebsiteTemplate
        tpl = WebsiteTemplate.objects.create(name='Savanna Luxe', category='Tourism', description='x',
                                             preview_html='<p>x</p>')
        ua = 'Mozilla/5.0 (Linux; Android 14) Chrome/120 Mobile'
        with mock.patch.object(deferred_counts, '_ensure_flusher'):
            _Client(HTTP_USER_AGENT=ua).get(tpl.get_absolute_url())
            _Client(HTTP_USER_AGENT=ua).get(tpl.get_absolute_url())          # kutoka cache
            _Client(HTTP_USER_AGENT='Googlebot/2.1').get(tpl.get_absolute_url())
            deferred_counts.flush()
        self.assertEqual(TemplateFunnel.objects.get(template=tpl).views, 2)


@override_settings(AUTH_USER_CACHE=True, PANEL_CACHE_SECONDS=30)
class LoggedInSpeedTest(TestCase):
    def setUp(self):
        caches['fast'].clear()
        self.boss = _User.objects.create_user('boss', password='x', is_staff=True, is_superuser=True)
        self.client.force_login(self.boss)

    def test_session_and_user_come_from_ram(self):
        self.client.get('/manage/')
        with CaptureQueriesContext(connection) as q:
            self.client.get('/manage/')
        sql = ' '.join(x['sql'] for x in q.captured_queries)
        self.assertNotIn('django_session', sql)
        self.assertNotIn('auth_user', sql)
        self.assertEqual(len(q), 0, sql)                     # dashibodi nzima kutoka RAM

    def test_deactivated_user_is_logged_out_at_once(self):
        self.client.get('/manage/')
        self.boss.is_active = False
        self.boss.save()
        self.assertEqual(self.client.get('/manage/').status_code, 302)

    def test_panel_refreshes_after_save_or_any_button(self):
        from apps import speed
        from apps.models import Client as Mteja
        self.client.get('/manage/')
        v = speed._panel_version()
        Mteja.objects.create(name='Mama Ntilie', email='m@example.com')      # signal
        self.assertGreater(speed._panel_version(), v)
        v = speed._panel_version()
        self.client.post('/manage/hakuna-kitu/', {})                         # POST yoyote ya panel
        self.assertGreater(speed._panel_version(), v)

    def test_server_timing_for_staff_only(self):
        self.assertIn('db;dur=', self.client.get('/manage/')['Server-Timing'])
        self.assertFalse(_Client().get('/About/').has_header('Server-Timing'))


class HealthCheckSkipTest(TestCase):
    def test_recently_used_connection_skips_select_1(self):
        from django.db import connections
        from apps import speed
        conn = connections['default']
        conn.ensure_connection()
        conn.health_check_done = False
        conn._jt_finished_at = _time.monotonic()
        speed._skip_recent_health_check()
        self.assertTrue(conn.health_check_done)

        conn.health_check_done = False
        conn._jt_finished_at = _time.monotonic() - speed.HEALTH_SKIP_SECONDS - 1
        speed._skip_recent_health_check()
        self.assertFalse(conn.health_check_done)


# ══════════════════════════════════════════════════════════════
#  Miunganisho ya database (Des 22-23 2026: Supabase ilifika 15)
# ══════════════════════════════════════════════════════════════
@override_settings(**PAGE_ON)
class RefreshLimitTest(TestCase):
    """Crawler ikipita kurasa nyingi za zamani, ni chache tu zinajengwa nyuma kwa pamoja."""

    def setUp(self):
        _ping_off(self)
        caches['pages'].clear()
        caches['local'].clear()
        from apps import page_cache
        page_cache._refreshing.clear()
        self.addCleanup(page_cache._refreshing.clear)

    def test_many_stale_pages_start_at_most_two_background_rebuilds(self):
        pages = ['/About/', '/contact/', '/service/', '/get-started/', '/bot/']
        for p in pages:
            self.client.get(p)                                 # zote ziko cache
        with override_settings(PAGE_CACHE_FRESH_SECONDS=0), \
                mock.patch('apps.page_cache.threading.Thread') as thread:
            for p in pages:
                resp = _Client().get(p)
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(resp['X-Page-Cache'], 'HIT')  # mgeni anapewa wa zamani
        self.assertEqual(thread.call_count, 2)

    def test_slot_frees_after_rebuild_finishes(self):
        from apps import page_cache
        self.client.get('/About/')
        with override_settings(PAGE_CACHE_FRESH_SECONDS=0), \
                mock.patch('apps.page_cache.threading.Thread') as thread:
            page_cache._refreshing.update({'a', 'b'})          # mbili zinajengwa
            _Client().get('/About/')
            self.assertEqual(thread.call_count, 0)
            page_cache._refreshing.clear()                     # zimemaliza
            _Client().get('/About/')
            self.assertEqual(thread.call_count, 1)


class PoolModeTest(TestCase):
    PG = 'django.db.backends.postgresql'

    def test_port_6543_turns_off_server_side_cursors(self):
        from jamiitek.db_pool import apply_pool_mode
        db = apply_pool_mode({'ENGINE': self.PG, 'PORT': '6543'}, {})
        self.assertTrue(db['DISABLE_SERVER_SIDE_CURSORS'])
        db = apply_pool_mode({'ENGINE': self.PG, 'PORT': 6543}, {})     # dj_database_url: int
        self.assertTrue(db['DISABLE_SERVER_SIDE_CURSORS'])

    def test_session_mode_unchanged(self):
        from jamiitek.db_pool import apply_pool_mode
        db = apply_pool_mode({'ENGINE': self.PG, 'PORT': '5432'}, {})
        self.assertNotIn('DISABLE_SERVER_SIDE_CURSORS', db)

    def test_env_overrides_port(self):
        from jamiitek.db_pool import apply_pool_mode
        db = apply_pool_mode({'ENGINE': self.PG, 'PORT': '5432'}, {'DB_POOL_MODE': 'transaction'})
        self.assertTrue(db['DISABLE_SERVER_SIDE_CURSORS'])
        db = apply_pool_mode({'ENGINE': self.PG, 'PORT': '6543'}, {'DB_POOL_MODE': 'session'})
        self.assertNotIn('DISABLE_SERVER_SIDE_CURSORS', db)

    def test_sqlite_untouched(self):
        from jamiitek.db_pool import apply_pool_mode
        db = apply_pool_mode({'ENGINE': 'django.db.backends.sqlite3', 'PORT': '6543'}, {})
        self.assertNotIn('DISABLE_SERVER_SIDE_CURSORS', db)
