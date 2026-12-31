"""
Manage → Picha na faili za wateja (/manage/files/).

William (Des 22 2026): "ndani ya manage ya jamiitek weka sehemu nataka nitunzie picha za
utalii na za kazi zangu wanazonitumia wateja ikiwemo logo nk".
"""
import io
import zipfile
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import caches
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext

from apps import storage
from apps.client_files_models import ClientAlbum, ClientFile

User = get_user_model()


def _jpeg(w=3200, h=2000):
    from PIL import Image
    out = io.BytesIO()
    Image.new('RGB', (w, h), (30, 120, 200)).save(out, format='JPEG', quality=95)
    return out.getvalue()


def _png_logo():
    from PIL import Image
    out = io.BytesIO()
    Image.new('RGBA', (900, 300), (255, 0, 0, 0)).save(out, format='PNG')
    return out.getvalue()


class _Body:
    """Inaiga StreamingBody ya boto3."""
    def __init__(self, data):
        self.data, self.closed = data, False

    def iter_chunks(self, size):
        for i in range(0, len(self.data), size):
            yield self.data[i:i + size]

    def close(self):
        self.closed = True


class _FakeBucket:
    def __init__(self):
        self.objects = {}

    def put(self, path, data, ctype):
        if hasattr(data, 'read'):            # video/APK zinatumwa kama file, si bytes
            data = data.read()
        self.objects[path] = (data, ctype)
        return {'success': True, 'path': path, 'error': ''}

    def open(self, path):
        if path not in self.objects:
            return None, 0
        data = self.objects[path][0]
        return _Body(data), len(data)

    def delete(self, path):
        return self.objects.pop(path, None) is not None


@override_settings(PANEL_CACHE_SECONDS=120, PANEL_ASYNC=False)
class _FilesBase(TestCase):
    def setUp(self):
        caches['fast'].clear()
        self.bucket = _FakeBucket()
        for name, fn in (('put_private', self.bucket.put), ('open_private', self.bucket.open),
                         ('delete_private', self.bucket.delete)):
            p = mock.patch.object(storage, name, side_effect=fn)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(storage, 'is_configured', return_value=True)
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch('apps.storage_usage.measure_soon')
        p.start()
        self.addCleanup(p.stop)
        self.staff = User.objects.create_user('boss', password='x', is_staff=True, is_superuser=True)
        self.client.force_login(self.staff)

    def upload(self, data, name, **extra):
        post = {'kind': 'utalii', 'client_name': 'Rina Tours', 'tags': 'Serengeti, safari'}
        post.update(extra)
        post['file'] = SimpleUploadedFile(name, data)
        return self.client.post('/manage/files/', post, HTTP_X_REQUESTED_WITH='XMLHttpRequest')


class ClientFilesTest(_FilesBase):

    # ── Kupakia ──
    def test_tourism_photo_is_shrunk_and_gets_a_thumbnail(self):
        raw = _jpeg()
        r = self.upload(raw, 'serengeti_lions.JPG')
        self.assertEqual(r.status_code, 200, r.content)
        self.assertTrue(r.json()['ok'])
        f = ClientFile.objects.get()
        self.assertEqual(f.kind, 'utalii')
        self.assertEqual(f.client_name, 'Rina Tours')
        self.assertEqual(f.tags, 'serengeti, safari')
        self.assertEqual(f.title, 'serengeti lions')
        self.assertTrue(f.path.startswith('files/utalii/'))
        self.assertTrue(f.path.endswith('.webp'))
        self.assertEqual(max(f.width, f.height), 2560)
        self.assertLess(f.size, f.original_size)
        self.assertTrue(f.thumb_path.startswith('thumbs/'))
        self.assertIn(f.thumb_path, self.bucket.objects)
        self.assertEqual(f.download_name, 'serengeti_lions.webp')

    def test_keep_original_leaves_photo_untouched(self):
        raw = _jpeg(1200, 800)
        self.upload(raw, 'a.jpg', keep_original='1')
        f = ClientFile.objects.get()
        self.assertEqual(self.bucket.objects[f.path][0], raw)
        self.assertTrue(f.path.endswith('.jpg'))

    def test_logo_is_never_changed(self):
        raw = _png_logo()
        self.upload(raw, 'logo.png', kind='logo')
        f = ClientFile.objects.get()
        self.assertEqual(self.bucket.objects[f.path], (raw, 'image/png'))
        self.assertTrue(f.thumb_path)

    def test_design_files_are_kept_without_thumbnail(self):
        self.upload(b'%!PS-Adobe-3.0 EPSF', 'logo.ai', kind='logo')
        f = ClientFile.objects.get()
        self.assertEqual(f.thumb_path, '')
        self.assertTrue(f.path.endswith('.ai'))

    def test_fake_image_and_bad_types_are_refused(self):
        r = self.upload(b'<html><script>alert(1)</script>', 'picha.jpg')
        self.assertEqual(r.status_code, 400)
        r = self.upload(b'MZ\x90\x00', 'virus.exe')
        self.assertEqual(r.status_code, 400)
        self.assertFalse(ClientFile.objects.exists())

    def test_too_big_is_refused(self):
        with mock.patch('apps.client_files_views.MAX_BYTES', 10):
            r = self.upload(_png_logo(), 'logo.png')
        self.assertEqual(r.status_code, 400)
        self.assertIn('25MB', r.json()['error'])

    def test_apk_is_kept_for_download_only(self):
        # Mmiliki, Des 28 2026: "ongeza na .apk ... kwasababu kwasasa .apk zinagoma"
        raw = b'PK\x03\x04' + b'\x00' * 500
        r = self.upload(raw, 'JamiiLite-1.5.0.apk', kind='kazi')
        self.assertEqual(r.status_code, 200, r.content)
        f = ClientFile.objects.get()
        self.assertEqual(f.content_type, 'application/vnd.android.package-archive')
        self.assertEqual(self.bucket.objects[f.path][0], raw)
        r = self.client.get(f'/manage/files/{f.pk}/raw/')
        self.assertIn('attachment', r['Content-Disposition'])
        self.assertEqual(r['Content-Type'], 'application/octet-stream')

    def test_fake_or_too_big_apk_is_refused(self):
        self.assertEqual(self.upload(b'not an apk', 'app.apk').status_code, 400)
        with mock.patch('apps.client_files_views.MAX_BYTES', 10):
            r = self.upload(b'PK\x03\x04' + b'\x00' * 500, 'app.apk')
        self.assertEqual(r.status_code, 200)          # APK ina kikomo chake cha 50MB
        with mock.patch('apps.client_files_views.APK_BYTES', 10):
            r = self.upload(b'PK\x03\x04' + b'\x00' * 500, 'app2.apk')
        self.assertEqual(r.status_code, 400)
        self.assertIn('50MB', r.json()['error'])

    def test_storage_failure_is_reported(self):
        with mock.patch.object(storage, 'put_private', return_value={'success': False, 'error': 'Bucket haipo'}):
            r = self.upload(_png_logo(), 'logo.png')
        self.assertEqual(r.status_code, 502)
        self.assertIn('Bucket haipo', r.json()['error'])
        self.assertFalse(ClientFile.objects.exists())

    # ── Siri ──
    def test_only_staff_can_see_or_open(self):
        self.upload(_png_logo(), 'logo.png', kind='logo')
        f = ClientFile.objects.get()
        self.client.logout()
        for url in ('/manage/files/', f'/manage/files/{f.pk}/raw/'):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 302)
            self.assertIn('/manage/login/', r['Location'])
        User.objects.create_user('mteja', password='x')
        self.client.login(username='mteja', password='x')
        self.assertEqual(self.client.get(f'/manage/files/{f.pk}/raw/').status_code, 302)

    def test_raw_redirects_to_signed_link_so_render_sends_nothing(self):
        # Des 31 2026: kuangalia picha kulikuwa kunapitisha faili zima Render
        # (bandwidth ya bure ya 5GB). Sasa browser inaenda Supabase moja kwa moja.
        self.upload(_png_logo(), 'logo.png', kind='logo')
        f = ClientFile.objects.get()
        signed = 'https://x.supabase.co/storage/v1/s3/files/a.png?X-Amz-Signature=abc'
        with mock.patch.object(storage, 'signed_private_url', return_value=signed) as sig:
            r = self.client.get(f'/manage/files/{f.pk}/raw/')
            self.assertEqual(r.status_code, 302)
            self.assertEqual(r['Location'], signed)
            self.assertIn('private', r['Cache-Control'])
            sig.assert_called_with(f.path)
            r = self.client.get(f'/manage/files/{f.pk}/raw/?thumb=1')
            self.assertEqual(r.status_code, 302)
            sig.assert_called_with(f.thumb_path)
            # Kupakua bado kunapita Django (jina la faili + attachment)
            r = self.client.get(f'/manage/files/{f.pk}/raw/?download=1')
            self.assertEqual(r.status_code, 200)
            self.assertTrue(r['Content-Disposition'].startswith('attachment'))

    def test_raw_streams_from_private_bucket(self):
        raw = _png_logo()
        self.upload(raw, 'logo.png', kind='logo')
        f = ClientFile.objects.get()
        p = mock.patch.object(storage, 'signed_private_url', return_value='')   # link ikishindwa
        p.start()
        self.addCleanup(p.stop)
        r = self.client.get(f'/manage/files/{f.pk}/raw/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(b''.join(r.streaming_content), raw)
        self.assertEqual(r['Content-Type'], 'image/png')
        self.assertTrue(r['Content-Disposition'].startswith('inline'))
        self.assertIn('private', r['Cache-Control'])
        self.assertEqual(r['X-Content-Type-Options'], 'nosniff')
        r = self.client.get(f'/manage/files/{f.pk}/raw/?download=1')
        self.assertTrue(r['Content-Disposition'].startswith('attachment'))
        self.assertIn('logo.png', r['Content-Disposition'])
        r = self.client.get(f'/manage/files/{f.pk}/raw/?thumb=1')
        self.assertEqual(r['Content-Type'], 'image/webp')

    def test_svg_and_other_files_always_download(self):
        self.upload(b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>', 'logo.svg', kind='logo')
        f = ClientFile.objects.get()
        r = self.client.get(f'/manage/files/{f.pk}/raw/')
        self.assertTrue(r['Content-Disposition'].startswith('attachment'))
        self.assertEqual(r['Content-Type'], 'application/octet-stream')

    # ── Orodha ──
    def test_list_filters_and_searches(self):
        self.upload(_jpeg(800, 600), 'kilimanjaro.jpg', client_name='Rina Tours')
        self.upload(_png_logo(), 'logo.png', kind='logo', client_name='Mbossai Milk', tags='')
        html = self.client.get('/manage/files/').content.decode()
        self.assertIn('kilimanjaro', html)
        self.assertIn('Mbossai Milk (1)', html)
        self.assertIn('Picha &amp; Faili', html)
        html = self.client.get('/manage/files/?aina=logo').content.decode()
        self.assertIn('data-title="logo"', html)
        self.assertNotIn('data-title="kilimanjaro"', html)
        html = self.client.get('/manage/files/?mteja=rina+tours').content.decode()
        self.assertIn('data-title="kilimanjaro"', html)
        self.assertNotIn('data-title="logo"', html)
        html = self.client.get('/manage/files/?q=serengeti').content.decode()
        self.assertIn('data-title="kilimanjaro"', html)
        self.assertNotIn('data-title="logo"', html)

    def test_list_uses_two_queries_at_most(self):
        for i in range(5):
            self.upload(_png_logo(), f'logo{i}.png', kind='logo', client_name=f'Mteja {i}')
        self.client.get('/manage/files/')
        with CaptureQueriesContext(connection) as q:
            r = self.client.get('/manage/files/')
        self.assertEqual(r.status_code, 200)
        sql = [x['sql'] for x in q.captured_queries
               if 'django_session' not in x['sql'] and 'auth_user' not in x['sql'].split('FROM')[1][:30]]
        self.assertLessEqual(len(sql), 1, sql)

    def test_sidebar_has_the_section(self):
        html = self.client.get('/manage/websites/').content.decode()
        self.assertIn('href="/manage/files/"', html)

    # ── Kuhariri, kufuta, ZIP ──
    def test_edit_and_delete(self):
        self.upload(_png_logo(), 'logo.png', kind='logo')
        f = ClientFile.objects.get()
        self.client.post(f'/manage/files/{f.pk}/edit/', {
            'title': 'Logo ya Mbossai', 'kind': 'logo', 'client_name': 'Mbossai Milk', 'tags': 'Maziwa', 'notes': 'rangi 2'})
        f.refresh_from_db()
        self.assertEqual((f.title, f.client_name, f.tags), ('Logo ya Mbossai', 'Mbossai Milk', 'maziwa'))
        paths = [f.path, f.thumb_path]
        r = self.client.post(f'/manage/files/{f.pk}/delete/', {'next': 'https://evil.example/'})
        self.assertEqual(r['Location'], '/manage/files/')
        self.assertFalse(ClientFile.objects.exists())
        for p in paths:
            self.assertNotIn(p, self.bucket.objects)

    def test_zip_download_groups_by_client(self):
        self.upload(_png_logo(), 'logo.png', kind='logo', client_name='Rina Tours')
        self.upload(_png_logo(), 'logo.png', kind='logo', client_name='Rina Tours')
        ids = list(ClientFile.objects.values_list('pk', flat=True))
        r = self.client.post('/manage/files/bulk/', {'ids': ids, 'action': 'zip'})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r['Content-Type'], 'application/zip')
        z = zipfile.ZipFile(io.BytesIO(b''.join(r.streaming_content)))
        self.assertEqual(sorted(z.namelist()), ['Rina Tours/logo (2).png', 'Rina Tours/logo.png'])

    def test_bulk_delete(self):
        self.upload(_png_logo(), 'a.png', kind='logo')
        self.upload(_png_logo(), 'b.png', kind='logo')
        ids = list(ClientFile.objects.values_list('pk', flat=True))
        self.client.post('/manage/files/bulk/', {'ids': ids, 'action': 'delete'})
        self.assertFalse(ClientFile.objects.exists())
        self.assertEqual(self.bucket.objects, {})


class AlbumTest(_FilesBase):
    """William: "sehemu nitakayoweka picha za group hasa kwa website zinazotoka kwa mtu mmoja"."""

    def test_upload_into_new_album_reuses_it_for_the_next_files(self):
        r1 = self.upload(_png_logo(), 'home.png', kind='kazi', client_name='Asha', album='new',
                         album_name='Websites za Asha')
        r2 = self.upload(_png_logo(), 'about.png', kind='kazi', client_name='Asha', album='new',
                         album_name='websites za asha')
        self.assertEqual(ClientAlbum.objects.count(), 1)
        a = ClientAlbum.objects.get()
        self.assertEqual((a.name, a.client_name), ('Websites za Asha', 'Asha'))
        self.assertEqual(r1.json()['album'], a.pk)
        self.assertEqual(r2.json()['album'], a.pk)
        self.assertEqual(a.files.count(), 2)

    def test_album_page_shows_only_its_files_and_albums_list(self):
        a = ClientAlbum.objects.create(name='Duka la Juma', client_name='Juma')
        self.upload(_png_logo(), 'ndani.png', kind='kazi', album=str(a.pk))
        self.upload(_png_logo(), 'nje.png', kind='kazi')
        html = self.client.get(f'/manage/files/?albamu={a.pk}').content.decode()
        self.assertIn('Duka la Juma', html)
        self.assertIn('data-title="ndani"', html)
        self.assertNotIn('data-title="nje"', html)
        html = self.client.get('/manage/files/?ona=albamu').content.decode()
        self.assertIn('Duka la Juma', html)
        self.assertIn(f'/manage/files/{a.files.get().pk}/raw/?thumb=1', html)   # jalada
        self.assertEqual(self.client.get('/manage/files/?albamu=999').status_code, 404)

    def test_album_pages_stay_fast(self):
        a = ClientAlbum.objects.create(name='A')
        for i in range(4):
            self.upload(_png_logo(), f'x{i}.png', kind='logo', album=str(a.pk))
        for url in ('/manage/files/?ona=albamu', f'/manage/files/?albamu={a.pk}'):
            self.client.get(url)
            with CaptureQueriesContext(connection) as q:
                self.assertEqual(self.client.get(url).status_code, 200)
            sql = [x['sql'] for x in q.captured_queries
                   if 'django_session' not in x['sql'] and 'auth_user' not in x['sql'].split('FROM')[1][:30]]
            self.assertLessEqual(len(sql), 1, (url, sql))

    def test_move_selected_files_into_album_and_out(self):
        self.upload(_png_logo(), 'a.png', kind='logo')
        self.upload(_png_logo(), 'b.png', kind='logo')
        ids = list(ClientFile.objects.values_list('pk', flat=True))
        self.client.post('/manage/files/bulk/', {'ids': ids, 'action': 'album', 'album': 'new',
                                                 'album_name': 'Logo za Rina', 'client_name': 'Rina Tours'})
        a = ClientAlbum.objects.get()
        self.assertEqual(a.files.count(), 2)
        self.client.post('/manage/files/bulk/', {'ids': ids[:1], 'action': 'album', 'album': ''})
        self.assertEqual(a.files.count(), 1)

    def test_edit_rename_and_delete_album_keeps_files(self):
        a = ClientAlbum.objects.create(name='Zamani')
        self.upload(_png_logo(), 'a.png', kind='logo', album=str(a.pk))
        r = self.client.post(f'/manage/files/albamu/{a.pk}/edit/', {'name': 'Mpya', 'client_name': 'Mbossai Milk'})
        self.assertEqual(r['Location'], f'/manage/files/?albamu={a.pk}')
        a.refresh_from_db()
        self.assertEqual((a.name, a.client_name), ('Mpya', 'Mbossai Milk'))
        self.client.post(f'/manage/files/albamu/{a.pk}/delete/')
        self.assertFalse(ClientAlbum.objects.exists())
        f = ClientFile.objects.get()
        self.assertIsNone(f.album_id)
        self.assertIn(f.path, self.bucket.objects)

    def test_create_album_and_download_it_as_zip(self):
        r = self.client.post('/manage/files/albamu/new/', {'name': 'Safari ya Moshi', 'client_name': 'ESCF'})
        a = ClientAlbum.objects.get()
        self.assertEqual(r['Location'], f'/manage/files/?albamu={a.pk}')
        self.upload(_png_logo(), 'tembo.png', kind='utalii', client_name='ESCF', album=str(a.pk))
        r = self.client.post(f'/manage/files/albamu/{a.pk}/zip/')
        self.assertEqual(r['Content-Type'], 'application/zip')
        self.assertIn('Safari-ya-Moshi', r['Content-Disposition'])
        z = zipfile.ZipFile(io.BytesIO(b''.join(r.streaming_content)))
        self.assertEqual(len(z.namelist()), 1)

    def test_edit_file_moves_it_to_album(self):
        a = ClientAlbum.objects.create(name='A')
        self.upload(_png_logo(), 'a.png', kind='logo')
        f = ClientFile.objects.get()
        self.client.post(f'/manage/files/{f.pk}/edit/', {'title': 'a', 'kind': 'logo', 'album': str(a.pk)})
        f.refresh_from_db()
        self.assertEqual(f.album_id, a.pk)


class PrivateBucketTest(TestCase):
    @override_settings(SUPABASE_URL='https://proj.supabase.co', SUPABASE_S3_ACCESS_KEY='a',
                       SUPABASE_S3_SECRET_KEY='b', SUPABASE_PRIVATE_BUCKET='siri')
    def test_bucket_is_created_when_missing_and_files_are_private(self):
        from botocore.exceptions import ClientError
        s3 = mock.Mock()
        s3.head_bucket.side_effect = ClientError({'Error': {'Code': '404'}}, 'HeadBucket')
        storage._private_ready = False
        with mock.patch.object(storage, '_s3', return_value=s3):
            res = storage.put_private('files/logo/x.png', b'123', 'image/png')
        self.assertTrue(res['success'])
        s3.create_bucket.assert_called_once_with(Bucket='siri')
        kw = s3.put_object.call_args.kwargs
        self.assertEqual(kw['Bucket'], 'siri')
        self.assertTrue(kw['CacheControl'].startswith('private'))
        storage._private_ready = False


class _S3Pages:
    """S3 bandia: bucket mbili, ya kwanza ina kurasa mbili."""
    def __init__(self, sizes):
        self.sizes = sizes            # bucket -> [ukubwa wa kila file]

    def list_buckets(self):
        return {'Buckets': [{'Name': n} for n in self.sizes]}

    def list_objects_v2(self, Bucket, MaxKeys=1000, ContinuationToken=None):
        if Bucket not in self.sizes:
            from botocore.exceptions import ClientError
            raise ClientError({'Error': {'Code': 'NoSuchBucket'}}, 'ListObjectsV2')
        objs = self.sizes[Bucket]
        start = int(ContinuationToken or 0)
        chunk = objs[start:start + 2]
        more = start + 2 < len(objs)
        return {'Contents': [{'Size': x} for x in chunk], 'IsTruncated': more,
                'NextContinuationToken': str(start + 2) if more else None}


MB = 1024 * 1024


@override_settings(SUPABASE_STORAGE_LIMIT_MB=100, STORAGE_ALERT_PERCENT=80,
                   SUPABASE_BUCKET='media', SUPABASE_PRIVATE_BUCKET='jamiitek-private')
class StorageAlertTest(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        caches['fast'].clear()
        for name, val in (('is_configured', True),):
            p = mock.patch.object(storage, name, return_value=val)
            p.start()
            self.addCleanup(p.stop)
        self.notify = mock.patch('apps.notify.notify', return_value=1).start()
        self.addCleanup(mock.patch.stopall)

    def measure(self, sizes):
        from apps import storage_usage
        with mock.patch.object(storage, '_s3', return_value=_S3Pages(sizes)):
            return storage_usage.measure()

    def test_measures_every_bucket_and_page(self):
        data = self.measure({'media': [10 * MB, 20 * MB, 5 * MB], 'jamiitek-private': [15 * MB]})
        self.assertEqual(data['bytes'], 50 * MB)
        self.assertEqual(data['files'], 4)
        from apps import storage_usage
        self.assertEqual(storage_usage.percent(), 50.0)

    def test_alerts_at_80_once_then_at_90_and_resets_below(self):
        from apps import storage_usage
        data = self.measure({'media': [79 * MB]})
        self.assertIsNone(storage_usage.check_and_alert(data))
        data = self.measure({'media': [81 * MB]})
        self.assertEqual(storage_usage.check_and_alert(data), 80)
        self.assertIn('81%', self.notify.call_args.args[0])
        self.assertIsNone(storage_usage.check_and_alert(data))       # haijirudii
        data = self.measure({'media': [91 * MB]})
        self.assertEqual(storage_usage.check_and_alert(data), 90)
        self.assertEqual(self.notify.call_count, 2)
        data = self.measure({'media': [40 * MB]})
        self.assertIsNone(storage_usage.check_and_alert(data))
        data = self.measure({'media': [85 * MB]})
        self.assertEqual(storage_usage.check_and_alert(data), 80)    # imeanza upya
        self.assertEqual(self.notify.call_count, 3)

    def test_reminds_after_a_week(self):
        from apps import storage_usage
        data = self.measure({'media': [85 * MB]})
        storage_usage.check_and_alert(data)
        with mock.patch('apps.storage_usage.time.time', return_value=data['at'] + 8 * 24 * 3600):
            self.assertEqual(storage_usage.check_and_alert(data), 80)
        self.assertEqual(self.notify.call_count, 2)

    def test_banner_on_every_manage_page(self):
        staff = User.objects.create_user('boss', password='x', is_staff=True, is_superuser=True)
        self.client.force_login(staff)
        self.measure({'media': [50 * MB]})
        self.assertNotIn('Hifadhi ya Supabase imefika', self.client.get('/manage/websites/').content.decode())
        self.measure({'media': [83 * MB]})
        html = self.client.get('/manage/websites/').content.decode()
        self.assertIn('Hifadhi ya Supabase imefika 83.0%', html)
        self.assertIn('83 MB kati ya 100 MB', html)

    def test_upload_that_crosses_the_line_triggers_a_check(self):
        from apps import storage_usage
        self.measure({'media': [79 * MB]})
        with mock.patch('apps.storage_usage.threading.Thread') as t:
            storage_usage.add(2 * MB)
        t.assert_called_once()
        self.assertEqual(storage_usage.usage()['bytes'], 81 * MB)

    def test_command_is_scheduled_and_runs_quietly(self):
        from django.core.management import call_command
        from apps import daily_tasks
        self.assertIn('storage_usage', daily_tasks.PERIODIC)
        with mock.patch.object(storage, '_s3', return_value=_S3Pages({'media': [90 * MB]})):
            call_command('storage_usage', quiet=True)
        self.notify.assert_called_once()


class FilesPageQueryTest(_FilesBase):
    """Des 22 2026: /manage/files/ ilikuwa maswali 49, ~8s (kila kadi ilimuuliza aliyepakia)."""

    def test_list_does_not_ask_once_per_file(self):
        def make(n):
            for i in range(n):
                u = User.objects.create_user(f'staff{ClientFile.objects.count()}', is_staff=True)
                ClientFile.objects.create(title=f'f{i}', path=f'files/x{i}.pdf', original_name='x.pdf',
                                          content_type='application/pdf', uploaded_by=u)

        def count():
            self.client.get('/manage/files/')            # cache ya vichujio ijae
            with CaptureQueriesContext(connection) as q:
                r = self.client.get('/manage/files/')
            self.assertEqual(r.status_code, 200)
            return len(q.captured_queries)

        make(2)
        few = count()
        make(10)
        self.assertEqual(count(), few)
        self.assertContains(self.client.get('/manage/files/'), 'data-by="staff5"')


class SignedThumbTest(_FilesBase):
    """Des 22 2026: vipicha vinatoka Supabase kwa link ya muda, si kupitia Django (~1s kila kimoja)."""

    def make(self, thumb='thumbs/a.webp'):
        return ClientFile.objects.create(title='simba', path='files/a.webp', thumb_path=thumb,
                                         original_name='a.jpg', content_type='image/webp', width=10, height=10)

    def test_grid_uses_signed_link_and_falls_back(self):
        with_thumb = self.make()
        signed = 'https://abc.supabase.co/storage/v1/s3/jamiitek-private/thumbs/a.webp?X-Amz-Signature=x'
        with mock.patch.object(storage, 'signed_private_url', return_value=signed):
            html = self.client.get('/manage/files/').content.decode()
        self.assertIn(signed.replace('&', '&amp;'), html)
        self.assertNotIn(f'/manage/files/{with_thumb.pk}/raw/?thumb=1', html)
        with mock.patch.object(storage, 'signed_private_url', return_value=''):
            html = self.client.get('/manage/files/').content.decode()
        self.assertIn(f'/manage/files/{with_thumb.pk}/raw/?thumb=1', html)

    def test_signed_link_is_reused_so_the_browser_can_cache_it(self):
        client = mock.Mock()
        client.generate_presigned_url.side_effect = ['https://s/1', 'https://s/2']
        with mock.patch.object(storage, '_s3', return_value=client):
            first = storage.signed_private_url('thumbs/b.webp')
            again = storage.signed_private_url('thumbs/b.webp')
        self.assertEqual(first, 'https://s/1')
        self.assertEqual(again, first)
        self.assertEqual(client.generate_presigned_url.call_count, 1)
        kwargs = client.generate_presigned_url.call_args.kwargs
        self.assertEqual(kwargs['Params']['Bucket'], storage.private_bucket())
        self.assertLessEqual(kwargs['ExpiresIn'], 24 * 3600)
