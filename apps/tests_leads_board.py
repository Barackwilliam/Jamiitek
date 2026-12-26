"""
Manage → Wateja: ubao wa leads wa LeadScout (Des 26 2026).

William: "Project zile 2 zitafanya kazi kama team in background na report kamili
itaonesha kwenye website ya JamiiTek ndani ya manage".
Ukurasa hausubiri scan (nakala ya RAM); hakuna ujumbe unaotumwa kutoka seva yetu.
"""
from unittest import mock

import requests
from django.contrib.auth import get_user_model
from django.core.cache import caches
from django.test import TestCase, override_settings

from apps import leads_board as lb

User = get_user_model()
LEAD_ID = '3f1c2b9e-7a50-4a43-9d4b-1c0c6a3d9e21'

CARD = {
    'id': LEAD_ID, 'business_name': 'Mama Asha Restaurant', 'website': '', 'has_website': False,
    'city': 'Dar es Salaam', 'category': 'restaurant', 'phone': '0754 123 456',
    'whatsapp': '255754123456', 'email': '', 'score': None, 'opportunity': 80,
    'status': 'drafted', 'status_sw': 'Rasimu ya ujumbe tayari', 'stage': 'drafted',
    'source': 'osm', 'note': 'Haina tovuti', 'opted_out': False, 'poster_url': '',
    'updated_at': '2026-12-26T01:00:00+00:00',
    'messages': [{'id': 7, 'channel': 'whatsapp', 'status': 'draft', 'to': '255754123456',
                  'subject': '', 'body': 'Habari za kazi.', 'sent_at': None,
                  'send_link': 'https://wa.me/255754123456?text=Habari%20za%20kazi.',
                  'created_at': '2026-12-26T01:00:00+00:00'}],
}
BOARD = {
    'stages': [
        {'key': 'new', 'label': 'Mpya', 'count': 0, 'leads': []},
        {'key': 'drafted', 'label': 'Rasimu tayari', 'count': 1, 'leads': [CARD]},
        {'key': 'closed', 'label': 'Imefungwa', 'count': 0, 'leads': []},
    ],
    'pipeline': {'enabled': True, 'cities': ['Dar es Salaam'], 'groups': ['food'],
                 'discover_per_day': 40, 'discovered_today': 12,
                 'last_step_at': '2026-12-26T01:00:00+00:00',
                 'last_step_summary': 'found 3, checked 2, drafts 2, posters 0',
                 'last_error': '', 'running': False},
    'attribution': 'Business listings (c) OpenStreetMap contributors, ODbL.',
}
REPORT = dict(CARD, address='Uhuru Street', latitude=-6.8, longitude=39.2,
              map_link='https://www.openstreetmap.org/node/1', contacts=[], audit=None,
              actions={'sent': 'Nimetuma', 'replied': 'Amejibu', 'won': 'Tumepata kazi'})


def _resp(status=200, data=None):
    r = mock.Mock(status_code=status)
    r.json.return_value = data
    return r


@override_settings(LEADSCOUT_ADMIN_KEY='k-scan', PANEL_ASYNC=False)
class LeadsBoardTest(TestCase):
    def setUp(self):
        caches['fast'].clear()
        caches['default'].clear()
        self.boss = User.objects.create_user('boss', password='x', is_staff=True, is_superuser=True)
        self.client.force_login(self.boss)

    def test_staff_only(self):
        self.client.logout()
        self.assertEqual(self.client.get('/manage/wateja/').status_code, 302)

    @override_settings(LEADSCOUT_ADMIN_KEY='')
    def test_not_configured(self):
        r = self.client.get('/manage/wateja/')
        self.assertContains(r, 'LEADSCOUT_ADMIN_KEY')

    @mock.patch('apps.leads_board.requests.get')
    def test_board_shows_leads_and_send_buttons(self, get):
        get.return_value = _resp(200, BOARD)
        r = self.client.get('/manage/wateja/')
        self.assertContains(r, 'Mama Asha Restaurant')
        self.assertContains(r, 'https://wa.me/255754123456')
        self.assertContains(r, 'Nimetuma')
        self.assertContains(r, '12/40')
        args, kwargs = get.call_args
        self.assertTrue(args[0].endswith('/api/admin/pipeline/'))
        self.assertEqual(kwargs['headers']['X-Admin-Key'], 'k-scan')

    @mock.patch('apps.leads_board.requests.get')
    def test_board_keeps_last_copy_when_scan_fails(self, get):
        get.return_value = _resp(200, BOARD)
        self.client.get('/manage/wateja/')
        get.side_effect = requests.Timeout()
        r = self.client.get('/manage/wateja/?upya=1')
        self.assertContains(r, 'Mama Asha Restaurant')
        self.assertContains(r, 'haikujibu kwa wakati')

    @mock.patch('apps.leads_board.requests.get')
    def test_lead_report(self, get):
        get.return_value = _resp(200, REPORT)
        r = self.client.get(f'/manage/wateja/{LEAD_ID}/')
        self.assertContains(r, 'Mama Asha Restaurant')
        self.assertContains(r, 'Habari za kazi.')
        self.assertContains(r, 'openstreetmap.org/node/1')
        self.assertTrue(get.call_args[0][0].endswith(f'/api/admin/leads/{LEAD_ID}/'))

    @mock.patch('apps.leads_board.requests.get')
    @mock.patch('apps.leads_board.requests.post')
    def test_action_is_passed_to_scan(self, post, get):
        post.return_value = _resp(200, dict(REPORT, status='contacted', status_sw='Ujumbe umetumwa'))
        get.return_value = _resp(200, BOARD)
        r = self.client.post(f'/manage/wateja/{LEAD_ID}/hatua/',
                             {'action': 'sent', 'outreach_id': '7', 'next': 'board'})
        self.assertEqual(r.status_code, 302)
        self.assertIn('/manage/wateja/', r['Location'])
        args, kwargs = post.call_args
        self.assertTrue(args[0].endswith(f'/api/admin/leads/{LEAD_ID}/action/'))
        self.assertEqual(kwargs['json'], {'action': 'sent', 'outreach_id': '7'})

    @mock.patch('apps.leads_board.requests.get')
    @mock.patch('apps.leads_board.requests.post')
    def test_sample_site_actions_pass_through(self, post, get):
        # Des 26 2026: "Tovuti ya mfano: AI" ilileta 404 kwa sababu haikuwa kwenye orodha.
        post.return_value = _resp(200, REPORT)
        get.return_value = _resp(200, BOARD)
        for action in ('site_template', 'site_ai'):
            r = self.client.post(f'/manage/wateja/{LEAD_ID}/hatua/', {'action': action})
            self.assertEqual(r.status_code, 302)
            self.assertEqual(post.call_args[1]['json'], {'action': action, 'outreach_id': None})

    def test_unknown_action_refused(self):
        r = self.client.post(f'/manage/wateja/{LEAD_ID}/hatua/', {'action': 'send_everyone'})
        self.assertEqual(r.status_code, 404)

    @mock.patch('apps.leads_board.requests.post')
    def test_run_now(self, post):
        post.return_value = _resp(202, {'started': True})
        r = self.client.post('/manage/wateja/endesha/')
        self.assertEqual(r.status_code, 302)
        self.assertTrue(post.call_args[0][0].endswith('/api/admin/pipeline/run/'))

    def test_get_on_action_not_allowed(self):
        self.assertEqual(self.client.get(f'/manage/wateja/{LEAD_ID}/hatua/').status_code, 405)
