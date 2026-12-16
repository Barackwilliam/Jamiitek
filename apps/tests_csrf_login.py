"""
Login iliyotumwa mara mbili haionyeshi tena "Forbidden (403) CSRF verification failed".

Des 15 2026: mteja alibonyeza "Sign in" mara mbili kwenye simu. Ombi la kwanza
lilimwingiza (login inabadilisha CSRF token), la pili likarudisha 403 ya Django.
"""
import re

from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings


def _token(response):
    return re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', response.content.decode()).group(1)


@override_settings(TURNSTILE_ENABLED=False)
class LoginSentTwiceTest(TestCase):
    password = 'Siri-ya-test-123'

    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        User.objects.create_user('mteja1', password=self.password)
        User.objects.create_user('mkuu', password=self.password, is_staff=True)

    def _twice(self, url, username, **extra):
        page = self.client.get(url)
        data = {'csrfmiddlewaretoken': _token(page), 'username': username,
                'password': self.password, **extra}
        first = self.client.post(url, data)
        second = self.client.post(url, data)
        return first, second

    def test_portal_double_submit_goes_to_dashboard(self):
        first, second = self._twice('/portal/login/', 'mteja1')
        self.assertEqual(first.status_code, 302)
        self.assertEqual(second.status_code, 302)
        self.assertEqual(second['Location'], '/portal/login/')
        follow = self.client.get(second['Location'])
        self.assertRedirects(follow, '/portal/', fetch_redirect_response=False)

    def test_double_submit_keeps_safe_next(self):
        _, second = self._twice('/portal/login/', 'mteja1', next='/portal/websites/')
        self.assertEqual(second['Location'], '/portal/websites/')

    def test_double_submit_ignores_outside_next(self):
        _, second = self._twice('/portal/login/', 'mteja1', next='https://evil.example/')
        self.assertEqual(second['Location'], '/portal/login/')

    def test_builder_double_submit(self):
        first, second = self._twice('/builder/login/', 'mteja1')
        self.assertEqual(first.status_code, 302)
        self.assertEqual(second.status_code, 302)

    def test_manage_double_submit(self):
        first, second = self._twice('/manage/login/', 'mkuu')
        self.assertEqual(first.status_code, 302)
        self.assertEqual(second.status_code, 302)
        self.assertEqual(second['Location'], '/manage/login/')

    def test_stale_form_when_logged_out_shows_friendly_page(self):
        page = self.client.get('/portal/login/')
        self.client.cookies['csrftoken'] = 'x' * 32       # token ya fomu haiendani na cookie
        r = self.client.post('/portal/login/', {'csrfmiddlewaretoken': _token(page),
                                                'username': 'mteja1', 'password': self.password})
        self.assertEqual(r.status_code, 403)
        self.assertContains(r, 'Jaribu tena', status_code=403)
        self.assertContains(r, 'href="/portal/login/"', status_code=403)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_other_forms_still_protected(self):
        """Mtu aliyeshaingia hapati redirect kwenye fomu zisizo za login — 403 inabaki."""
        self.client.post('/portal/login/', {'csrfmiddlewaretoken': _token(self.client.get('/portal/login/')),
                                            'username': 'mteja1', 'password': self.password})
        r = self.client.post('/portal/logout/', {'csrfmiddlewaretoken': 'mbaya'})
        self.assertEqual(r.status_code, 403)
        self.assertIn('_auth_user_id', self.client.session)

    def test_retry_link_never_points_off_site(self):
        r = self.client.post('//evil.example/x', {})
        self.assertNotContains(r, 'href="//evil.example', status_code=r.status_code)

    def test_login_pages_not_cached_and_send_once(self):
        for url in ('/portal/login/', '/manage/login/', '/builder/login/', '/chatbot/login/'):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            self.assertIn('no-store', r.get('Cache-Control', ''), url)
        for url in ('/portal/login/', '/manage/login/', '/builder/login/'):
            page = self.client.get(url)
            self.assertContains(page, 'js/form-once', msg_prefix=url)
            self.assertContains(page, 'data-jt-wait="Signing in', msg_prefix=url)   # kitufe kinaonyesha kinafanya kazi
