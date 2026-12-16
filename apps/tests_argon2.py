"""Nenosiri: Argon2id ya OWASP kwanza, PBKDF2 za zamani bado zinaingia na kusasishwa."""
import secrets

from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import User
from django.test import TestCase, override_settings

from jamiitek import settings as prod


@override_settings(PASSWORD_HASHERS=prod.PASSWORD_HASHERS, TURNSTILE_ENABLED=False)
class Argon2PasswordTest(TestCase):

    def setUp(self):
        self.password = secrets.token_urlsafe(16)   # kila test inapata yake

    @staticmethod
    def _form(username, pw):
        return dict(username=username, password=pw)

    def test_new_password_is_owasp_argon2id(self):
        u = User.objects.create_user('mpya', password=self.password)
        self.assertTrue(u.password.startswith('argon2$argon2id$v=19$m=19456,t=2,p=1$'), u.password[:40])
        self.assertTrue(u.check_password(self.password))

    def test_old_pbkdf2_password_logs_in_and_upgrades(self):
        u = User.objects.create(username='wazamani')
        u.password = make_password(self.password, hasher='pbkdf2_sha256')
        u.save()
        r = self.client.post('/portal/login/', self._form('wazamani', self.password))
        self.assertEqual(r.status_code, 302)
        u.refresh_from_db()
        self.assertTrue(u.password.startswith('argon2$argon2id$v=19$m=19456,t=2,p=1$'), u.password[:40])

    def test_wrong_password_still_rejected(self):
        User.objects.create_user('mteja', password=self.password)
        r = self.client.post('/portal/login/', self._form('mteja', secrets.token_urlsafe(16)))
        self.assertNotEqual(r.status_code, 302)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_django_default_argon2_hash_is_upgraded(self):
        u = User.objects.create(username='argonkubwa')
        u.password = make_password(self.password, hasher='argon2')   # 100 MiB, p=8
        u.save()
        self.assertTrue(u.check_password(self.password))
        u.refresh_from_db()
        self.assertIn('m=19456,t=2,p=1', u.password)
