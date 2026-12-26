"""Manage → kuingia admin ya scan/studio kwa akaunti ya Manage (Des 26 2026).

William: "Kwakua scan.jamiitek.co.tz na studio.jamiitek.co.tz account zao za admin
niweze kutumia credentials zile zile ninazotumia kuingia manage".
"""
import base64
import hashlib
import hmac
import json
import os
from unittest import mock
from urllib.parse import parse_qs, unquote, urlparse

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from apps import services_sso

User = get_user_model()
STATE = 'a' * 43


def _decode(token, secret):
    head, body, sig = token.split('.')
    want = hmac.new(secret.encode(), f'{head}.{body}'.encode(), hashlib.sha256).digest()
    got = base64.urlsafe_b64decode(sig + '=' * (-len(sig) % 4))
    assert hmac.compare_digest(want, got), 'sahihi si sahihi'
    return json.loads(base64.urlsafe_b64decode(body + '=' * (-len(body) % 4)))


@override_settings(LEADSCOUT_SSO_SECRET='s-scan', STUDIO_SSO_SECRET='s-studio',
                   LEADSCOUT_ADMIN_URL='https://scan.jamiitek.co.tz',
                   STUDIO_ADMIN_URL='https://studio.jamiitek.co.tz/')
class ServicesSsoTest(TestCase):
    def setUp(self):
        self.boss = User.objects.create_user('william', password='x', is_staff=True,
                                             is_superuser=True, first_name='William')

    def test_not_logged_in_goes_to_manage_login_keeping_state(self):
        r = self.client.get(f'/manage/sso/scan/?state={STATE}')
        self.assertEqual(r.status_code, 302)
        loc = r['Location']
        self.assertTrue(loc.startswith('/manage/login/?next='))
        self.assertEqual(unquote(loc.split('next=', 1)[1]), f'/manage/sso/scan/?state={STATE}')

    def test_superuser_gets_signed_token_for_scan(self):
        self.client.force_login(self.boss)
        r = self.client.get(f'/manage/sso/scan/?state={STATE}')
        self.assertEqual(r.status_code, 302)
        url = urlparse(r['Location'])
        self.assertEqual((url.scheme, url.netloc, url.path),
                         ('https', 'scan.jamiitek.co.tz', '/sso/manage/callback/'))
        payload = _decode(parse_qs(url.query)['token'][0], 's-scan')
        self.assertEqual(payload['aud'], 'scan')
        self.assertEqual(payload['iss'], 'jamiitek-manage')
        self.assertEqual(payload['sub'], 'william')
        self.assertEqual(payload['state'], STATE)
        self.assertTrue(payload['superuser'])
        self.assertLessEqual(payload['exp'] - payload['iat'], 120)
        self.assertNotIn('password', json.dumps(payload))

    def test_studio_uses_its_own_secret_and_url(self):
        self.client.force_login(self.boss)
        r = self.client.get(f'/manage/sso/studio/?state={STATE}')
        url = urlparse(r['Location'])
        self.assertEqual(url.netloc, 'studio.jamiitek.co.tz')
        self.assertEqual(url.path, '/sso/manage/callback/')
        token = parse_qs(url.query)['token'][0]
        self.assertEqual(_decode(token, 's-studio')['aud'], 'studio')
        with self.assertRaises(AssertionError):
            _decode(token, 's-scan')

    def test_staff_who_is_not_superuser_is_refused(self):
        staff = User.objects.create_user('mfanyakazi', password='x', is_staff=True)
        self.client.force_login(staff)
        r = self.client.get(f'/manage/sso/scan/?state={STATE}')
        self.assertEqual(r.status_code, 403)
        self.assertNotIn('token=', r.get('Location', ''))

    def test_bad_state_and_unknown_service(self):
        self.client.force_login(self.boss)
        self.assertEqual(self.client.get('/manage/sso/scan/?state=short').status_code, 400)
        self.assertEqual(self.client.get('/manage/sso/scan/?state=' + 'x' * 30 + '<>').status_code, 400)
        self.assertEqual(self.client.get(f'/manage/sso/wifi/?state={STATE}').status_code, 404)

    @override_settings(LEADSCOUT_SSO_SECRET='')
    def test_no_secret_is_404(self):
        self.client.force_login(self.boss)
        self.assertEqual(self.client.get(f'/manage/sso/scan/?state={STATE}').status_code, 404)

    @override_settings(LEADSCOUT_ADMIN_URL='http://scan.jamiitek.co.tz')
    def test_plain_http_target_is_refused(self):
        self.client.force_login(self.boss)
        self.assertEqual(self.client.get(f'/manage/sso/scan/?state={STATE}').status_code, 404)

    def test_post_not_allowed(self):
        self.client.force_login(self.boss)
        self.assertEqual(self.client.post(f'/manage/sso/scan/?state={STATE}').status_code, 405)

    @mock.patch.dict(os.environ, {'STAFF_2FA_REQUIRED': 'true'})
    def test_two_factor_still_comes_first(self):
        self.client.force_login(self.boss)
        r = self.client.get(f'/manage/sso/scan/?state={STATE}')
        self.assertEqual(r.status_code, 302)
        self.assertIn('/account/2fa/', r['Location'])
        self.assertNotIn('token=', r['Location'])
        self.assertEqual(self.client.session.get('staff_2fa_next'), f'/manage/sso/scan/?state={STATE}')

    def test_token_helper(self):
        tok = services_sso.make_token('k', 'scan', self.boss, STATE, now=1000)
        p = _decode(tok, 'k')
        self.assertEqual((p['iat'], p['exp']), (1000, 1120))
        self.assertEqual(p['name'], 'William')
