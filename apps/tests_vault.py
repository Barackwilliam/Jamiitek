"""Majaribio ya Manage → Credentials (vault)."""
import time
from unittest import mock

from django.contrib.auth.models import User
from django.core.cache import cache
from django.db import connection
from django.test import TestCase

from apps import crypto, two_factor
from apps.models import VaultEntry, VaultLog, VaultProject


class VaultTest(TestCase):
    def setUp(self):
        from cryptography.fernet import Fernet
        patcher = mock.patch.dict('os.environ', {'FERNET_KEY': Fernet.generate_key().decode(),
                                                 'STAFF_2FA_REQUIRED': 'false'})
        patcher.start()
        self.addCleanup(patcher.stop)
        crypto._CHECKED, crypto._FERNET = False, None
        self.addCleanup(lambda: setattr(crypto, '_CHECKED', False))
        cache.clear()

        self.boss = User.objects.create_superuser('boss', 'b@x.tz', 'Siri-Kuu-123')
        self.staff = User.objects.create_user('staff', 's@x.tz', 'pw-staff-123', is_staff=True)
        self.p = VaultProject.objects.create(name='Kili Wild', url='kiliwild.co.tz')
        self.e = VaultEntry.objects.create(project=self.p, category='hosting', platform='Render',
                                           username='kili@gmail.com',
                                           secret={'password': 'Kw!ld-2026', 'extra': 'API: abc'})
        self.client.force_login(self.boss)

    def unlock(self, code='Siri-Kuu-123'):
        return self.client.post('/manage/credentials/unlock/', {'code': code},
                                HTTP_X_REQUESTED_WITH='XMLHttpRequest')

    def test_password_imesimbwa_kwenye_db(self):
        with connection.cursor() as c:
            c.execute('SELECT secret FROM apps_vaultentry WHERE id=%s', [self.e.pk])
            raw = c.fetchone()[0]
        self.assertNotIn('Kw!ld', raw)
        self.assertEqual(VaultEntry.objects.get(pk=self.e.pk).secret['password'], 'Kw!ld-2026')

    def test_staff_wa_kawaida_hawaingii(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get('/manage/credentials/').status_code, 302)
        r = self.client.post(f'/manage/credentials/entry/{self.e.pk}/reveal/')
        self.assertEqual(r.status_code, 302)

    def test_list_na_detail_hazionyeshi_password(self):
        r = self.client.get('/manage/credentials/')
        self.assertContains(r, 'Kili Wild')
        r = self.client.get(f'/manage/credentials/{self.p.pk}/')
        self.assertContains(r, 'kili@gmail.com')
        self.assertNotContains(r, 'Kw!ld')
        self.assertNotContains(r, 'API: abc')

    def test_reveal_inahitaji_kufungua(self):
        r = self.client.post(f'/manage/credentials/entry/{self.e.pk}/reveal/')
        self.assertEqual(r.status_code, 403)
        self.assertTrue(r.json()['locked'])

    def test_kufungua_kwa_password_na_kuandika_log(self):
        self.assertTrue(self.unlock().json()['ok'])
        r = self.client.post(f'/manage/credentials/entry/{self.e.pk}/reveal/', {'action': 'copy'})
        self.assertEqual(r.json()['password'], 'Kw!ld-2026')
        self.assertEqual(r.json()['extra'], 'API: abc')
        actions = list(VaultLog.objects.values_list('action', flat=True))
        self.assertIn('unlock', actions)
        self.assertIn('copy', actions)

    def test_kufungua_kwa_code_ya_2fa(self):
        from apps.security_models import StaffTwoFactor
        secret = two_factor.new_secret()
        StaffTwoFactor.objects.create(user=self.boss, secret_encrypted=two_factor.encrypt(secret), confirmed=True)
        code = two_factor.totp_at(secret, int(time.time() // two_factor.STEP))
        self.assertTrue(self.unlock(code).json()['ok'])
        # Code ile ile haitumiki mara ya pili (replay)
        self.client.post('/manage/credentials/lock/')
        self.assertEqual(self.unlock(code).status_code, 403)

    def test_makosa_mengi_yanafunga(self):
        for _ in range(5):
            self.assertEqual(self.unlock('mbaya').status_code, 403)
        self.assertEqual(self.unlock().status_code, 429)

    def test_muda_ukiisha_inajifunga(self):
        self.unlock()
        s = self.client.session
        s['vault_unlocked']['until'] = time.time() - 1
        s.save()
        r = self.client.post(f'/manage/credentials/entry/{self.e.pk}/reveal/')
        self.assertEqual(r.status_code, 403)

    def test_fomu_inahitaji_kufungua(self):
        r = self.client.get('/manage/credentials/new/')
        self.assertContains(r, 'Thibitisha ni wewe')

    def test_kuunda_na_kubadilisha(self):
        self.unlock()
        r = self.client.post('/manage/credentials/new/', {
            'name': 'AMISH', 'kind': 'website', 'url': 'amish.co.tz', 'e-count': '2',
            'e-0-category': 'hosting', 'e-0-platform': 'cPanel', 'e-0-username': 'amish',
            'e-0-password': 'pw1', 'e-0-extra': '',
            'e-1-category': 'database', 'e-1-platform': '', 'e-1-username': '', 'e-1-password': '',
        })
        p = VaultProject.objects.get(name='AMISH')
        self.assertRedirects(r, f'/manage/credentials/{p.pk}/')
        self.assertEqual(p.entries.count(), 1)  # sehemu tupu inarukwa
        e = p.entries.get()
        # Password tupu kwenye edit = ile ya zamani inabaki; sehemu ya pili inaondolewa
        self.client.post(f'/manage/credentials/{p.pk}/edit/', {
            'name': 'AMISH Co', 'kind': 'website', 'e-count': '1',
            'e-0-id': str(e.pk), 'e-0-category': 'hosting', 'e-0-platform': 'cPanel',
            'e-0-username': 'amish2', 'e-0-password': '', 'e-0-extra': 'note',
        })
        e.refresh_from_db()
        self.assertEqual((e.username, e.secret['password'], e.secret['extra']), ('amish2', 'pw1', 'note'))
        self.client.post(f'/manage/credentials/{p.pk}/edit/', {
            'name': 'AMISH Co', 'kind': 'website', 'e-count': '1',
            'e-0-id': str(e.pk), 'e-0-remove': '1'})
        self.assertFalse(p.entries.exists())

    def test_kufuta_mradi(self):
        self.client.post(f'/manage/credentials/{self.p.pk}/delete/')
        self.assertTrue(VaultProject.objects.filter(pk=self.p.pk).exists())  # imefungwa
        self.unlock()
        self.client.post(f'/manage/credentials/{self.p.pk}/delete/')
        self.assertFalse(VaultProject.objects.filter(pk=self.p.pk).exists())
