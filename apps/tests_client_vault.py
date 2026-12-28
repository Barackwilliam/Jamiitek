"""
Manage → Picha & Faili → sehemu ya siri (/manage/files/siri/).

William (Des 28 2026): "weka sehemu ya Siri Ambayo itafunguka kwa namba maalumu ambazo
nitazijua Mimi tu na hiyo sehemu iwe ya maficho isijulikane kama kimehufadhiwa kitu".
"""
import time
from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps import client_vault_views, storage
from apps.client_files_models import ClientAlbum, ClientFile, FileVaultPin
from apps.tests_client_files import _FilesBase, _jpeg

User = get_user_model()
PIN = '582913'
MP4 = b'\x00\x00\x00\x18ftypmp42' + b'\x00' * 2000


class ClientVaultTest(_FilesBase):
    def setUp(self):
        super().setUp()
        cache.clear()
        p = mock.patch.object(storage, 'signed_private_url',
                              side_effect=lambda path, seconds=None: f'https://s3.test/{path}?t={seconds}')
        p.start()
        self.addCleanup(p.stop)

    # ── Msaada ──
    def set_pin(self, pin=PIN, secret='x'):
        return self.client.post('/manage/files/siri/namba/', {'pin': pin, 'pin2': pin, 'secret': secret})

    def find(self, q):
        return self.client.post('/manage/files/tafuta/', {'q': q}).json()['go']

    def unlock(self):
        self.set_pin()
        self.assertEqual(self.find(PIN), '/manage/files/siri/')

    def vault_upload(self, data, name, **extra):
        post = {'file': SimpleUploadedFile(name, data)}
        post.update(extra)
        return self.client.post('/manage/files/siri/', post, HTTP_X_REQUESTED_WITH='XMLHttpRequest')

    # ── Namba ──
    def test_pin_is_stored_only_as_a_hash(self):
        r = self.set_pin()
        self.assertEqual(r.status_code, 302)
        rec = FileVaultPin.objects.get(user=self.staff)
        self.assertNotIn(PIN, rec.pin_hash)
        self.assertTrue(rec.pin_hash.startswith('argon2') or '$' in rec.pin_hash)

    def test_setting_pin_needs_manage_password(self):
        r = self.set_pin(secret='wrong')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'si sahihi')
        self.assertFalse(FileVaultPin.objects.exists())

    def test_weak_or_bad_pins_are_refused(self):
        for pin in ('12345', '111111', '123456', '12ab56', '1234567890123'):
            r = self.set_pin(pin)
            self.assertEqual(r.status_code, 200, pin)
        self.assertFalse(FileVaultPin.objects.exists())
        r = self.client.post('/manage/files/siri/namba/', {'pin': PIN, 'pin2': '582914', 'secret': 'x'})
        self.assertContains(r, 'hazifanani')

    def test_pin_page_is_404_for_non_superuser(self):
        staff = User.objects.create_user('mfanyakazi', password='x', is_staff=True)
        self.client.force_login(staff)
        self.assertEqual(self.client.get('/manage/files/siri/namba/').status_code, 404)

    # ── Kufungua kimya ──
    def test_vault_is_404_until_unlocked(self):
        self.set_pin()
        self.assertEqual(self.client.get('/manage/files/siri/').status_code, 404)
        self.assertEqual(self.find('999999'), '')
        self.assertEqual(self.client.get('/manage/files/siri/').status_code, 404)
        self.assertEqual(self.find(PIN), '/manage/files/siri/')
        self.assertEqual(self.client.get('/manage/files/siri/').status_code, 200)

    def test_find_answers_the_same_for_everyone_else(self):
        self.set_pin()
        self.assertEqual(self.find('Serengeti'), '')     # si namba: hakuna kinachoangaliwa
        staff = User.objects.create_user('mfanyakazi', password='x', is_staff=True)
        self.client.force_login(staff)
        self.assertEqual(self.find(PIN), '')
        self.assertEqual(self.client.get('/manage/files/siri/').status_code, 404)

    def test_superuser_without_pin_gets_nothing(self):
        self.assertEqual(self.find(PIN), '')

    def test_wrong_tries_lock_quietly_even_for_the_right_pin(self):
        self.set_pin()
        for _ in range(5):
            self.assertEqual(self.find('000001'), '')
        rec = FileVaultPin.objects.get()
        self.assertIsNotNone(rec.locked_until)
        self.assertEqual(self.find(PIN), '')            # imefungiwa: hata sahihi haifungui
        rec.locked_until = timezone.now() - timedelta(seconds=1)
        rec.save()
        self.assertEqual(self.find(PIN), '/manage/files/siri/')
        rec.refresh_from_db()
        self.assertEqual((rec.failed, rec.lockouts, rec.locked_until), (0, 0, None))

    def test_lock_grows_longer_each_time(self):
        self.set_pin()
        for _ in range(5):
            self.find('000001')
        first = FileVaultPin.objects.get().locked_until
        FileVaultPin.objects.update(locked_until=timezone.now() - timedelta(seconds=1))
        for _ in range(5):
            self.find('000001')
        second = FileVaultPin.objects.get().locked_until
        self.assertGreater(second - timezone.now(), first - timezone.now() + timedelta(minutes=10))

    def test_vault_locks_itself_after_idle_time(self):
        self.unlock()
        s = self.client.session
        s[client_vault_views.SESSION_KEY]['until'] = time.time() - 1
        s.save()
        self.assertEqual(self.client.get('/manage/files/siri/').status_code, 404)

    def test_lock_button_closes_it(self):
        self.unlock()
        self.client.post('/manage/files/siri/funga/')
        self.assertEqual(self.client.get('/manage/files/siri/').status_code, 404)

    def test_changing_pin_closes_vault_and_old_pin_stops_working(self):
        self.unlock()
        self.set_pin('739104')
        self.assertEqual(self.client.get('/manage/files/siri/').status_code, 404)
        self.assertEqual(self.find(PIN), '')
        self.assertEqual(self.find('739104'), '/manage/files/siri/')

    # ── Haionekani popote ──
    def test_hidden_files_never_show_or_count_in_normal_pages(self):
        self.upload(_jpeg(800, 600), 'kawaida.jpg')
        self.unlock()
        r = self.vault_upload(_jpeg(900, 700), 'siri_yangu.jpg', album='new', album_name='Albamu')
        self.assertEqual(r.status_code, 200, r.content)
        secret = ClientFile.vault.get()
        self.assertTrue(secret.hidden)
        self.assertIsNone(secret.album)
        self.assertFalse(ClientAlbum.objects.exists())
        self.client.post('/manage/files/siri/funga/')

        page = self.client.get('/manage/files/')
        body = page.content.decode()
        self.assertNotIn('siri yangu', body)
        self.assertNotIn(secret.path, body)
        self.assertEqual(page.context['summary']['total'], 1)
        self.assertEqual(page.context['summary']['size'], ClientFile.objects.get().size)
        self.assertEqual([f.pk for f in page.context['files']], [ClientFile.objects.get().pk])
        r = self.client.get('/manage/files/?q=siri')
        self.assertEqual(list(r.context['files']), [])
        self.assertEqual(ClientFile.objects.count(), 1)

    def test_hidden_file_cannot_be_reached_by_normal_urls(self):
        self.unlock()
        self.vault_upload(_jpeg(900, 700), 'siri.jpg')
        f = ClientFile.vault.get()
        for url in (f'/manage/files/{f.pk}/raw/', f'/manage/files/{f.pk}/raw/?thumb=1'):
            self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(f'/manage/files/{f.pk}/edit/', {'title': 'x'}).status_code, 404)
        self.assertEqual(self.client.post(f'/manage/files/{f.pk}/delete/').status_code, 404)
        self.client.post('/manage/files/bulk/', {'ids': [f.pk], 'action': 'delete'})
        self.assertTrue(ClientFile.vault.filter(pk=f.pk).exists())
        self.assertIn(f.path, self.bucket.objects)

    def test_hidden_file_path_looks_like_any_other(self):
        self.unlock()
        self.vault_upload(_jpeg(900, 700), 'siri.jpg')
        f = ClientFile.vault.get()
        self.assertTrue(f.path.startswith('files/picha/'))

    # ── Ndani ya sehemu ya siri ──
    def test_video_upload_up_to_50mb_and_plays_from_short_link(self):
        self.unlock()
        r = self.vault_upload(MP4, 'kazi_yangu.mp4')
        self.assertEqual(r.status_code, 200, r.content)
        f = ClientFile.vault.get()
        self.assertEqual(f.content_type, 'video/mp4')
        self.assertTrue(f.is_video)
        r = self.client.get('/manage/files/siri/')
        self.assertContains(r, 'kazi yangu')
        self.assertContains(r, f'https://s3.test/{f.path}?t={client_vault_views.LINK_SECONDS}')

    def test_fake_video_and_other_types_are_refused(self):
        self.unlock()
        self.assertEqual(self.vault_upload(b'not a video at all', 'a.mp4').status_code, 400)
        self.assertEqual(self.vault_upload(b'%PDF-1.4', 'a.pdf').status_code, 400)
        self.assertFalse(ClientFile.vault.exists())

    def test_big_video_is_refused(self):
        self.unlock()
        with mock.patch('apps.client_files_views.VAULT_VIDEO_BYTES', 1000):
            r = self.vault_upload(MP4, 'kubwa.mp4')
        self.assertEqual(r.status_code, 400)

    def test_each_superuser_sees_only_their_own(self):
        self.unlock()
        self.vault_upload(_jpeg(900, 700), 'yangu.jpg')
        other = User.objects.create_user('mwingine', password='y', is_staff=True, is_superuser=True)
        self.client.force_login(other)
        self.client.post('/manage/files/siri/namba/', {'pin': '640271', 'pin2': '640271', 'secret': 'y'})
        self.assertEqual(self.client.post('/manage/files/tafuta/', {'q': '640271'}).json()['go'], '/manage/files/siri/')
        self.assertEqual(self.client.post('/manage/files/tafuta/', {'q': PIN}).json()['go'], '')
        r = self.client.get('/manage/files/siri/')
        self.assertEqual(list(r.context['files']), [])
        f = ClientFile.vault.get()
        self.assertEqual(self.client.get(f'/manage/files/siri/{f.pk}/pakua/').status_code, 404)

    def test_download_rename_and_delete_inside_vault(self):
        self.unlock()
        self.vault_upload(_jpeg(900, 700), 'siri.jpg')
        f = ClientFile.vault.get()
        r = self.client.get(f'/manage/files/siri/{f.pk}/pakua/')
        self.assertEqual(r.status_code, 200)
        self.assertIn('attachment', r['Content-Disposition'])
        self.client.post(f'/manage/files/siri/{f.pk}/hariri/', {'title': 'Kazi ya Desemba'})
        f.refresh_from_db()
        self.assertEqual(f.title, 'Kazi ya Desemba')
        self.client.post(f'/manage/files/siri/{f.pk}/futa/')
        self.assertFalse(ClientFile.vault.exists())
        self.assertNotIn(f.path, self.bucket.objects)

    def test_vault_actions_are_404_when_locked(self):
        self.unlock()
        self.vault_upload(_jpeg(900, 700), 'siri.jpg')
        f = ClientFile.vault.get()
        self.client.post('/manage/files/siri/funga/')
        self.assertEqual(self.client.get(f'/manage/files/siri/{f.pk}/pakua/').status_code, 404)
        self.assertEqual(self.client.post(f'/manage/files/siri/{f.pk}/futa/').status_code, 404)
        self.assertEqual(self.vault_upload(_jpeg(500, 400), 'b.jpg').status_code, 404)
        self.assertTrue(ClientFile.vault.filter(pk=f.pk).exists())

    def test_files_page_has_no_sign_of_the_vault(self):
        self.unlock()
        self.vault_upload(_jpeg(900, 700), 'siri.jpg')
        body = self.client.get('/manage/files/').content.decode()
        self.assertNotIn('/manage/files/siri/', body)
        self.assertNotIn('Sehemu yako ya siri', body)


class VaultDuplicatesTest(ClientVaultTest):
    """Mmiliki, Des 28 2026: "Pale kwenye Siri weka mfumo wa kufuta duplicate file au image automatic"."""

    def setUp(self):
        super().setUp()
        sync = mock.patch.object(client_vault_views.threading, 'Thread',
                                 side_effect=lambda target, args=(), **kw: mock.Mock(start=lambda: target(*args)))
        sync.start()
        self.addCleanup(sync.stop)
        p = mock.patch('django.db.connections.close_all')
        p.start()
        self.addCleanup(p.stop)

    def old_copy(self, data, title, minutes_ago):
        """File la siri la kabla ya kipengele hiki (bila hash)."""
        path = f'files/picha/2026/12/{title}.jpg'
        self.bucket.objects[path] = (data, 'image/jpeg')
        f = ClientFile.vault.create(title=title, kind='picha', path=path, original_name=f'{title}.jpg',
                                    content_type='image/jpeg', size=len(data), hidden=True,
                                    uploaded_by=self.staff)
        ClientFile.vault.filter(pk=f.pk).update(created_at=timezone.now() - timedelta(minutes=minutes_ago))
        return f

    def test_same_file_twice_is_stored_once(self):
        self.unlock()
        raw = _jpeg(900, 700)
        self.assertEqual(self.vault_upload(raw, 'kazi.jpg').json()['ok'], True)
        r = self.vault_upload(raw, 'kazi_tena.jpg').json()
        self.assertTrue(r['ok'])
        self.assertTrue(r['duplicate'])
        self.assertEqual(ClientFile.vault.count(), 1)
        self.assertEqual(len([k for k in self.bucket.objects if k.startswith('files/')]), 1)

    def test_different_files_are_all_kept(self):
        self.unlock()
        self.vault_upload(_jpeg(900, 700), 'a.jpg')
        self.vault_upload(_jpeg(901, 700), 'b.jpg')
        self.vault_upload(MP4, 'c.mp4')
        self.assertEqual(ClientFile.vault.count(), 3)

    def test_old_duplicates_are_removed_keeping_the_oldest(self):
        data = b'\xff\xd8\xff' + b'1' * 500
        keep = self.old_copy(data, 'ya-kwanza', 30)
        extra1 = self.old_copy(data, 'nakala-1', 20)
        extra2 = self.old_copy(data, 'nakala-2', 10)
        other = self.old_copy(b'\xff\xd8\xff' + b'2' * 500, 'tofauti', 5)   # ukubwa sawa, bytes tofauti
        self.unlock()
        r = self.client.get('/manage/files/siri/')
        self.assertEqual(r.status_code, 200)
        left = set(ClientFile.vault.values_list('pk', flat=True))
        self.assertEqual(left, {keep.pk, other.pk})
        self.assertNotIn(extra1.path, self.bucket.objects)
        self.assertNotIn(extra2.path, self.bucket.objects)
        self.assertIn(keep.path, self.bucket.objects)

    def test_new_upload_matching_an_old_unhashed_file_is_skipped(self):
        raw = _jpeg(900, 700)
        self.unlock()
        self.vault_upload(raw, 'kwanza.jpg')
        ClientFile.vault.update(sha256='')          # kama faili zilizopakiwa kabla ya kipengele hiki
        r = self.vault_upload(raw, 'tena.jpg').json()
        self.assertTrue(r['duplicate'])
        self.assertEqual(ClientFile.vault.count(), 1)
        self.assertTrue(ClientFile.vault.get().sha256)

    def test_other_users_and_normal_files_are_never_touched(self):
        raw = _jpeg(900, 700)
        self.upload(raw, 'kawaida.jpg', kind='picha')
        self.upload(raw, 'kawaida2.jpg', kind='picha')
        self.unlock()
        self.vault_upload(raw, 'siri.jpg')
        self.assertEqual(ClientFile.objects.count(), 2)          # Picha & Faili ya kawaida haiguswi
        self.assertEqual(ClientFile.vault.count(), 1)
        other = User.objects.create_user('mwingine', password='y', is_staff=True, is_superuser=True)
        data = b'\xff\xd8\xff' + b'9' * 300
        for i in range(2):
            path = f'files/picha/x{i}.jpg'
            self.bucket.objects[path] = (data, 'image/jpeg')
            ClientFile.vault.create(title=f'x{i}', path=path, original_name='x.jpg', content_type='image/jpeg',
                                    size=len(data), hidden=True, uploaded_by=other)
        self.client.get('/manage/files/siri/')
        self.assertEqual(ClientFile.vault.filter(uploaded_by=other).count(), 2)


class VaultUploadMemoryTest(ClientVaultTest):
    """Des 28 2026: seva (RAM 512MB) ilianza upya wakati picha nyingi za simu zilipakiwa."""

    def test_video_is_sent_from_the_file_not_loaded_into_memory(self):
        seen = []
        real = self.bucket.put

        def spy(path, data, ctype):
            seen.append(type(data))
            return real(path, data, ctype)
        self.unlock()
        with mock.patch.object(storage, 'put_private', side_effect=spy):
            r = self.vault_upload(MP4, 'video.mp4')
        self.assertEqual(r.status_code, 200, r.content)
        self.assertNotIn(bytes, seen)
        f = ClientFile.vault.get()
        self.assertEqual(self.bucket.objects[f.path][0], MP4)
        self.assertEqual(f.size, len(MP4))
        import hashlib
        self.assertEqual(f.sha256, hashlib.sha256(MP4).hexdigest())

    def test_big_phone_photo_is_shrunk_with_right_size(self):
        self.unlock()
        r = self.vault_upload(_jpeg(6000, 4000), 'simu.jpg')
        self.assertEqual(r.status_code, 200, r.content)
        f = ClientFile.vault.get()
        self.assertEqual(max(f.width, f.height), 2560)
        self.assertTrue(f.thumb_path)
