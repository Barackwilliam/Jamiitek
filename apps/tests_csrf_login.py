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
    def setUp(self):
        import secrets
        self.password = secrets.token_urlsafe(16)   # kila test inapata yake (si nenosiri lililoandikwa)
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


class PortalDashboardSpeedTest(TestCase):
    """Dashboard ya portal inahesabu "health" kutoka orodha zilizoletwa, si kwa COUNT tatu za ziada."""

    def setUp(self):
        import datetime
        import secrets
        from decimal import Decimal
        from django.core.cache import cache
        from .accounts_link import ensure_client_profile
        from .models import ManagedWebsite
        cache.clear()
        self.user = User.objects.create_user('mteja_kasi', 'mk@example.com', secrets.token_urlsafe(16))
        profile = ensure_client_profile(self.user)
        d = datetime.date.today()
        for name, status in (('Duka A', 'active'), ('Duka B', 'active'), ('Duka C', 'suspended')):
            ManagedWebsite.objects.create(client=profile, name=name, url=f'https://{name[-1].lower()}.co.tz',
                                          status=status, hosting_start_date=d - datetime.timedelta(days=30),
                                          hosting_end_date=d + datetime.timedelta(days=20),
                                          monthly_cost=Decimal('15000'))

    def test_health_counts_and_no_count_queries(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        self.client.force_login(self.user)
        self.client.get('/portal/')                       # joto la kwanza (cache za mipangilio)
        with CaptureQueriesContext(connection) as q:
            r = self.client.get('/portal/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context['health']['active'], 2)
        self.assertEqual(r.context['health']['suspended'], 1)
        self.assertEqual(r.context['health']['domains_ok'], 0)
        counts = [x['sql'] for x in q.captured_queries if 'COUNT(' in x['sql'].upper()]
        self.assertEqual(counts, [], counts)

    def _queries(self, path):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        self.client.get(path)
        with CaptureQueriesContext(connection) as q:
            self.assertEqual(self.client.get(path).status_code, 200)
        return len(q.captured_queries)

    def test_more_messages_do_not_add_queries(self):
        """Kila ujumbe ulikuwa unauliza database jina la tovuti yake (Des 16: /portal/notifications/ q=14)."""
        from .models import ClientNotification, ManagedWebsite
        self.client.force_login(self.user)
        sites = list(ManagedWebsite.objects.all())
        ClientNotification.objects.create(client=sites[0].client, website=sites[0], subject='s', message='m')
        before = {p: self._queries(p) for p in ('/portal/', '/portal/notifications/', '/portal/billing/')}
        for i in range(6):
            ClientNotification.objects.create(client=sites[0].client, website=sites[i % 3], subject=f's{i}', message='m')
        for p, n in before.items():
            self.assertEqual(self._queries(p), n, p)


class ActivityRuleCacheTest(TestCase):
    """Hali ya tukio inakaa kwenye cache, lakini mabadiliko ya Admin yanaonekana mara moja."""

    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def test_cached_and_cleared_on_save(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        from .activity import rule_mode
        from .models import ActivityRule
        rule = ActivityRule.objects.create(action='customer_login', mode='off')
        self.assertEqual(rule_mode('customer_login'), 'off')
        with CaptureQueriesContext(connection) as q:
            self.assertEqual(rule_mode('customer_login'), 'off')
        self.assertEqual(len(q.captured_queries), 0)
        rule.mode = 'instant'
        rule.save()
        self.assertEqual(rule_mode('customer_login'), 'instant')
