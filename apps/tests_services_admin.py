"""
Manage → Huduma: admin ya scan.jamiitek.co.tz na studio.jamiitek.co.tz (Des 24 2026).

William: "zote 2 admin yake nilitaka iwe ndani ya manage ya JamiiTek".
Ukurasa usisubiri huduma (Render ya bure inalala): data inatoka RAM, mpya inaletwa nyuma.
"""
from unittest import mock

import requests
from django.contrib.auth import get_user_model
from django.core.cache import caches
from django.test import TestCase, override_settings

from apps import services_admin as sa

User = get_user_model()

SCAN = {
    'service': 'leadscout', 'generated_at': '2026-12-24T07:00:00+00:00',
    'stats': {'leads': 3, 'leads_7d': 2, 'hot_leads': 1, 'contacts': 1, 'contacts_7d': 1,
              'audits': 5, 'audits_24h': 1, 'audits_7d': 4, 'audits_failed_7d': 0,
              'avg_score': 61.5, 'by_status': {'audited': 3}, 'by_source': {'self_scan': 3}},
    'leads_with_contact': [{'id': 'a', 'business_name': 'Duka la Asha', 'website': 'https://duka.example',
                            'status': 'audited', 'source': 'self_scan', 'score': 40, 'opportunity': 80,
                            'city': 'Dar', 'contacts': [{'name': 'Asha', 'email': 'asha@example.com',
                                                         'whatsapp': '255700000000', 'phone': ''}],
                            'updated_at': '2026-12-24T06:00:00+00:00'}],
    'top_leads': [], 'recent_audits': [],
}
STUDIO = {
    'service': 'studio', 'generated_at': '2026-12-24T07:00:00+00:00', 'worker': 'ok',
    'stats': {'users': 2, 'users_7d': 1, 'active_users_7d': 1, 'projects': 1, 'projects_7d': 1,
              'analyses': 1, 'analyses_7d': 1, 'reports': 1, 'ai_jobs_7d': 0, 'ai_jobs_failed_7d': 0,
              'drafts': 0, 'assets': 0, 'posters': 0, 'videos': 0},
    'recent_users': [{'username': 'neema', 'email': 'neema@example.com', 'is_staff': False, 'projects': 1,
                      'date_joined': '2026-12-23T10:00:00+00:00', 'last_login': None}],
    'recent_analyses': [{'project': 'Duka', 'business_name': '', 'owner': 'neema', 'url': 'https://x.example',
                         'status': 'completed', 'pages': 6, 'score': 82,
                         'created_at': '2026-12-23T11:00:00+00:00'},
                        {'guest': True, 'project': '', 'business_name': '', 'owner': '',
                         'url': 'https://mgeni.example', 'status': 'completed', 'pages': 3, 'score': None,
                         'created_at': '2026-12-26T02:00:00+00:00'}],
}


def _resp(status=200, data=None):
    r = mock.Mock(status_code=status)
    r.json.return_value = data
    return r


@override_settings(LEADSCOUT_ADMIN_KEY='k-scan', STUDIO_ADMIN_KEY='k-studio', PANEL_ASYNC=False)
class ServicesAdminTest(TestCase):
    def setUp(self):
        caches['fast'].clear()
        caches['default'].clear()
        self.boss = User.objects.create_user('boss', password='x', is_staff=True, is_superuser=True)
        self.client.force_login(self.boss)

    def test_staff_only(self):
        self.client.logout()
        r = self.client.get('/manage/huduma/scan/')
        self.assertEqual(r.status_code, 302)
        self.assertIn('/manage/login/', r['Location'])
        r = self.client.get('/manage/huduma/scan/hali/')
        self.assertEqual(r.status_code, 302)

    def test_unknown_service_is_404(self):
        self.assertEqual(self.client.get('/manage/huduma/wifi/').status_code, 404)

    @mock.patch('apps.services_admin.requests.get')
    def test_scan_page_shows_leads_and_sends_key_server_side(self, get):
        get.return_value = _resp(200, SCAN)
        r = self.client.get('/manage/huduma/scan/')
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        self.assertIn('Duka la Asha', html)
        self.assertIn('asha@example.com', html)
        self.assertIn('Alijiscan mwenyewe', html)
        self.assertNotIn('k-scan', html)          # key haifiki browser
        url, = get.call_args.args
        self.assertEqual(url, 'https://scan.jamiitek.co.tz/api/admin/summary/')
        self.assertEqual(get.call_args.kwargs['headers']['X-Admin-Key'], 'k-scan')

    @mock.patch('apps.services_admin.requests.get')
    def test_studio_page_shows_users_and_analyses(self, get):
        get.return_value = _resp(200, STUDIO)
        html = self.client.get('/manage/huduma/studio/').content.decode()
        self.assertIn('neema', html)
        self.assertIn('https://x.example', html)
        self.assertIn('Worker anafanya kazi', html)
        self.assertIn('https://mgeni.example', html)
        self.assertIn('Mgeni', html)
        self.assertEqual(get.call_args.kwargs['headers']['X-Admin-Key'], 'k-studio')

    @mock.patch('apps.services_admin.requests.get')
    def test_fresh_copy_is_not_fetched_again(self, get):
        get.return_value = _resp(200, SCAN)
        self.client.get('/manage/huduma/scan/')
        self.client.get('/manage/huduma/scan/')
        self.client.get('/manage/huduma/scan/hali/')
        self.assertEqual(get.call_count, 1)
        self.client.get('/manage/huduma/scan/?upya=1')
        self.assertEqual(get.call_count, 2)

    @mock.patch('apps.services_admin.requests.get')
    def test_failure_keeps_last_good_copy(self, get):
        get.return_value = _resp(200, SCAN)
        self.client.get('/manage/huduma/scan/')
        get.side_effect = requests.Timeout()
        html = self.client.get('/manage/huduma/scan/?upya=1').content.decode()
        self.assertIn('Duka la Asha', html)
        self.assertIn('haikujibu kwa wakati', html)

    @mock.patch('apps.services_admin.requests.get')
    def test_wrong_key_message(self, get):
        get.return_value = _resp(403, {'error': 'forbidden'})
        html = self.client.get('/manage/huduma/studio/').content.decode()
        self.assertIn('imekataa ufunguo', html)

    @mock.patch('apps.services_admin.requests.get')
    def test_answer_from_another_service_is_ignored(self, get):
        get.return_value = _resp(200, STUDIO)
        html = self.client.get('/manage/huduma/scan/').content.decode()
        self.assertIn('Jibu si la huduma hii', html)
        self.assertNotIn('neema', html)

    @override_settings(LEADSCOUT_ADMIN_KEY='')
    @mock.patch('apps.services_admin.requests.get')
    def test_not_configured_makes_no_request(self, get):
        html = self.client.get('/manage/huduma/scan/').content.decode()
        self.assertIn('LEADSCOUT_ADMIN_KEY', html)
        get.assert_not_called()

    @mock.patch('apps.services_admin.requests.get')
    def test_state_endpoint_returns_fragment(self, get):
        get.return_value = _resp(200, SCAN)
        r = self.client.get('/manage/huduma/scan/hali/')
        self.assertEqual(r.status_code, 200)
        j = r.json()
        self.assertFalse(j['refreshing'])
        self.assertIn('Duka la Asha', j['html'])

    def test_sidebar_links(self):
        with mock.patch('apps.services_admin.requests.get', return_value=_resp(200, SCAN)):
            html = self.client.get('/manage/huduma/scan/').content.decode()
        self.assertIn('/manage/huduma/scan/', html)
        self.assertIn('/manage/huduma/studio/', html)

    def test_page_does_not_wait_for_a_sleeping_service(self):
        """PANEL_ASYNC=True: ombi la mtandao linaenda kwenye thread, ukurasa unarudi mara moja."""
        import threading
        gate = threading.Event()

        def slow(*a, **k):
            gate.wait(5)
            return _resp(200, SCAN)

        with override_settings(PANEL_ASYNC=True), mock.patch('apps.services_admin.requests.get', side_effect=slow):
            r = self.client.get('/manage/huduma/scan/')
            self.assertEqual(r.status_code, 200)
            self.assertIn('Inaleta data mpya', r.content.decode())
            gate.set()


class PublicSidebarLinksTest(TestCase):
    """William (Des 24 2026): "Kwenye sidebar ya jamiitek ongeza kitufe cha scan website na studio"."""

    def test_sidebar_links_to_scan_and_studio(self):
        for path in ('/', '/blog/'):
            html = self.client.get(path).content.decode()
            self.assertIn('href="https://scan.jamiitek.co.tz/"', html, path)
            self.assertIn('href="https://studio.jamiitek.co.tz/"', html, path)
            self.assertIn('Scan Website', html)
            self.assertIn('AI Studio', html)

    def test_desktop_header_links_to_scan_and_studio(self):
        """William (Des 26 2026): header ya kompyuta haikuwa na Scan wala Studio, simu tu."""
        for path in ('/', '/blog/'):
            html = self.client.get(path).content.decode()
            start = html.index('<nav class="nav"')
            nav = html[start:html.index('</nav>', start)]
            self.assertIn('href="https://scan.jamiitek.co.tz/"', nav, path)
            self.assertIn('href="https://studio.jamiitek.co.tz/"', nav, path)
