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


TEMPLATE = {'id': '9b1c2b9e-7a50-4a43-9d4b-1c0c6a3d9e22', 'name': 'Hoteli ya kisasa',
            'groups': 'hotels,food', 'active': True, 'uses': 3, 'files': 4, 'note': '',
            'sample_url': 'https://scan.example/kiolezo/9b1c2b9e-7a50-4a43-9d4b-1c0c6a3d9e22/',
            'created_at': '2026-12-27T01:00:00+00:00'}


@override_settings(LEADSCOUT_ADMIN_KEY='k-scan', PANEL_ASYNC=False)
class LeadTemplatesTest(TestCase):
    """William, Des 27 2026: "Iweke ndani ya Manage" (kupakia template)."""

    def setUp(self):
        caches['fast'].clear()
        caches['default'].clear()
        self.boss = User.objects.create_user('boss', password='x', is_staff=True, is_superuser=True)
        self.client.force_login(self.boss)

    def test_staff_only(self):
        self.client.logout()
        self.assertEqual(self.client.get('/manage/wateja/templates/').status_code, 302)

    @mock.patch('apps.leads_board.requests.get')
    def test_list(self, get):
        get.return_value = _resp(data={'templates': [TEMPLATE], 'groups': ['hotels']})
        r = self.client.get('/manage/wateja/templates/')
        self.assertContains(r, 'Hoteli ya kisasa')
        self.assertContains(r, 'Hoteli na malazi, Chakula na vinywaji')
        self.assertContains(r, TEMPLATE['sample_url'])
        self.assertContains(r, 'Pakia template mpya')
        self.assertTrue(get.call_args.args[0].endswith('/api/admin/templates/'))

    @mock.patch('apps.leads_board.requests.post')
    def test_upload(self, post):
        from django.core.files.uploadedfile import SimpleUploadedFile
        post.return_value = _resp(201, TEMPLATE)
        z = SimpleUploadedFile('t.zip', b'PK\x03\x04zip', content_type='application/zip')
        r = self.client.post('/manage/wateja/templates/mpya/',
                             {'name': 'Hoteli ya kisasa', 'groups': ['hotels', 'food'], 'zip': z})
        self.assertRedirects(r, '/manage/wateja/templates/', fetch_redirect_response=False)
        kw = post.call_args.kwargs
        self.assertEqual(kw['data'], {'name': 'Hoteli ya kisasa', 'groups': 'hotels,food'})
        self.assertEqual(kw['files']['zip'][1], b'PK\x03\x04zip')
        self.assertEqual(kw['headers']['X-Admin-Key'], 'k-scan')

    @mock.patch('apps.leads_board.requests.get')
    @mock.patch('apps.leads_board.requests.post')
    def test_upload_needs_zip_and_shows_scan_error(self, post, get):
        get.return_value = _resp(data={'templates': []})
        r = self.client.post('/manage/wateja/templates/mpya/', {'name': 'X'}, follow=True)
        self.assertContains(r, 'Chagua zip')
        post.assert_not_called()
        from django.core.files.uploadedfile import SimpleUploadedFile
        post.return_value = _resp(400, {'error': 'zip haina index.html'})
        z = SimpleUploadedFile('t.zip', b'x')
        r = self.client.post('/manage/wateja/templates/mpya/', {'name': 'X', 'zip': z}, follow=True)
        self.assertContains(r, 'zip haina index.html')

    @mock.patch('apps.leads_board.requests.get')
    @mock.patch('apps.leads_board.requests.post')
    def test_toggle_and_delete(self, post, get):
        get.return_value = _resp(data={'templates': []})
        post.return_value = _resp(200, dict(TEMPLATE, active=False))
        self.client.post(f"/manage/wateja/templates/{TEMPLATE['id']}/", {'active': '0'})
        self.assertEqual(post.call_args.kwargs['data'], {'active': '0'})
        self.assertTrue(post.call_args.args[0].endswith(f"/api/admin/templates/{TEMPLATE['id']}/"))
        post.return_value = _resp(200, {'deleted': True})
        r = self.client.post(f"/manage/wateja/templates/{TEMPLATE['id']}/futa/", follow=True)
        self.assertContains(r, 'Template imefutwa')
        self.assertTrue(post.call_args.args[0].endswith('/delete/'))


@override_settings(LEADSCOUT_ADMIN_KEY='k-scan', PANEL_ASYNC=False)
class LeadOwnSiteTest(TestCase):
    """Mmiliki, Des 27 2026: code ya biashara moja kwenye tovuti yake ya mfano."""

    def setUp(self):
        caches['fast'].clear()
        caches['default'].clear()
        self.boss = User.objects.create_user('boss', password='x', is_staff=True, is_superuser=True)
        self.client.force_login(self.boss)

    @mock.patch('apps.leads_board.requests.get')
    def test_button_on_lead_page(self, get):
        get.return_value = _resp(data=dict(REPORT, site_url='https://scan.example/mfano/1/', site_own=False))
        r = self.client.get(f'/manage/wateja/{LEAD_ID}/')
        self.assertContains(r, 'Pakia code ya biashara hii')
        self.assertContains(r, f'/manage/wateja/{LEAD_ID}/tovuti/')

    @mock.patch('apps.leads_board.requests.get')
    @mock.patch('apps.leads_board.requests.post')
    def test_upload_goes_to_scan(self, post, get):
        from django.core.files.uploadedfile import SimpleUploadedFile
        post.return_value = _resp(200, dict(REPORT, site_own=True))
        get.return_value = _resp(data=dict(REPORT, site_own=True, site_url='https://scan.example/mfano/1/'))
        z = SimpleUploadedFile('liarys.zip', b'PK\x03\x04', content_type='application/zip')
        r = self.client.post(f'/manage/wateja/{LEAD_ID}/tovuti/', {'zip': z}, follow=True)
        self.assertTrue(post.call_args.args[0].endswith(f'/api/admin/leads/{LEAD_ID}/site/'))
        self.assertEqual(post.call_args.kwargs['files']['zip'][1], b'PK\x03\x04')
        self.assertContains(r, 'tovuti yako imewekwa')
        self.assertContains(r, 'Badilisha code yako')


@override_settings(LEADSCOUT_ADMIN_KEY='k-scan', PANEL_ASYNC=False)
class LeadPromptTest(TestCase):
    """Mmiliki, Des 27 2026: prompt ya kuandaa tovuti, inanakiliwa na taarifa za lead."""

    def setUp(self):
        caches['fast'].clear()
        caches['default'].clear()
        self.boss = User.objects.create_user('boss', password='x', is_staff=True, is_superuser=True)
        self.client.force_login(self.boss)

    def test_prompt_filled_with_lead_facts_only(self):
        from apps import lead_prompt
        text = lead_prompt.for_lead(dict(REPORT, latitude=-6.8, longitude=39.2, map_link=''))
        self.assertIn('ELITE BUSINESS WEBSITE BRIEF', text)
        self.assertIn('- Business name: Mama Asha Restaurant', text)
        self.assertIn('255754123456', text)
        self.assertIn('google.com/maps/search/?api=1&query=-6.8,39.2', text)
        self.assertNotIn('- Email:', text)          # unknown -> not written

    @mock.patch('apps.leads_board.requests.get')
    def test_copy_button_on_lead_page(self, get):
        get.return_value = _resp(data=REPORT)
        r = self.client.get(f'/manage/wateja/{LEAD_ID}/')
        self.assertContains(r, 'Nakili prompt ya biashara hii')
        self.assertContains(r, 'Business name: Mama Asha Restaurant')

    @mock.patch('apps.leads_board.requests.get')
    def test_owner_edits_and_resets_prompt(self, get):
        from apps.models import LeadPrompt
        from apps import lead_prompt
        get.return_value = _resp(data={'templates': []})
        r = self.client.get('/manage/wateja/templates/')
        self.assertContains(r, 'Prompt ya kuandaa tovuti za wateja')
        self.client.post('/manage/wateja/templates/prompt/', {'text': 'Prompt yangu mpya'})
        self.assertEqual(lead_prompt.current_text(), 'Prompt yangu mpya')
        self.assertTrue(lead_prompt.for_lead(REPORT).startswith('Prompt yangu mpya'))
        self.client.post('/manage/wateja/templates/prompt/', {'rudisha': '1'})
        self.assertEqual(LeadPrompt.objects.get().text, '')
        self.assertIn('ELITE BUSINESS WEBSITE BRIEF', lead_prompt.current_text())


    def test_each_lead_gets_its_own_design_direction(self):
        """Mmiliki, Des 29 2026: tovuti zote zilifanana; sasa kila lead ina mtindo wake."""
        from apps import lead_prompt, lead_site_styles as st
        car = dict(REPORT, id='autoclass-1', business_name='Autoclass Limited', category='auto_dealer')
        hotel = dict(REPORT, id='kili-1', business_name='Kili Cottages', category='hotel')
        t_car, t_hotel = lead_prompt.for_lead(car), lead_prompt.for_lead(hotel)
        for t in (t_car, t_hotel):
            self.assertIn('## DESIGN DIRECTION FOR THIS BUSINESS', t)
            # mpangilio: brief -> mtindo -> data
            self.assertLess(t.index('ELITE BUSINESS WEBSITE BRIEF'), t.index('DESIGN DIRECTION FOR'))
            self.assertLess(t.index('DESIGN DIRECTION FOR'), t.index('## BUSINESS DATA'))
        self.assertIn('**Car dealer**', t_car)
        self.assertIn('Vehicles (by type)', t_car)
        self.assertIn('**Hotel or lodge**', t_hotel)
        _, s_car, _ = st.choose(car)
        _, s_hotel, _ = st.choose(hotel)
        self.assertIn(s_car.key, st.INDUSTRIES[[i.key for i in st.INDUSTRIES].index('car_dealer')].styles)
        self.assertIn(f'**{s_car.name}**', t_car)
        self.assertEqual(lead_prompt.for_lead(car), t_car)          # lead ileile -> mtindo uleule
        self.assertIn('**Bento Modern**', lead_prompt.for_lead(car, 'bento'))   # mmiliki anabadilisha
        self.assertEqual(lead_prompt.for_lead(car, 'hapana'), t_car)            # key mbaya -> chaguo la kawaida

    def test_industries_from_category_or_name(self):
        from apps.lead_site_styles import industry_for
        cases = {'auto_dealer': 'car_dealer', 'car': 'car_dealer', 'car_repair': 'garage',
                 'car_rental': 'car_rental', 'carpenter': 'construction', 'hardware_store': 'hardware',
                 'beauty_salon': 'salon', 'barber': 'salon', 'bar': 'nightlife', 'restaurant': 'restaurant',
                 'pharmacy': 'pharmacy', 'driving_school': 'college', 'school': 'school',
                 'church': 'faith', 'agricultural_service': 'agro', 'lawyer': 'office',
                 'marketing': 'creative', 'travel_agent': 'tour', 'supermarket': 'grocery', '': 'general'}
        for cat, key in cases.items():
            self.assertEqual(industry_for({'category': cat}).key, key, cat)
        self.assertEqual(industry_for({'category': '', 'business_name': 'Mbezi Motors'}).key, 'car_dealer')

    def test_styles_are_really_different(self):
        from apps import lead_site_styles as st
        self.assertEqual(len(st.STYLES), 8)
        for field in ('hero', 'menu', 'fonts', 'rhythm'):
            self.assertEqual(len({getattr(s, field) for s in st.STYLES}), 8, field)
        for ind in st.INDUSTRIES + (st.DEFAULT_INDUSTRY,):
            self.assertTrue(set(ind.styles) <= set(st.STYLE_BY_KEY), ind.key)
        # leads nyingi za aina moja hazipati mtindo mmoja wote
        picks = {st.choose({'id': f'lead-{n}', 'category': 'hotel'})[1].key for n in range(30)}
        self.assertGreater(len(picks), 1)

    def test_owner_prompt_kept_and_style_added(self):
        from apps.models import LeadPrompt
        from apps import lead_prompt
        LeadPrompt.objects.create(text='Prompt yangu ya zamani: hero ya picha pembeni kila mara.')
        text = lead_prompt.for_lead(REPORT)
        self.assertTrue(text.startswith('Prompt yangu ya zamani: hero ya picha pembeni kila mara.'))
        self.assertIn('this direction replaces it', text)
        self.assertIn('## BUSINESS DATA', text)

    @mock.patch('apps.leads_board.requests.get')
    def test_lead_page_shows_style_picker(self, get):
        get.return_value = _resp(data=REPORT)
        r = self.client.get(f'/manage/wateja/{LEAD_ID}/')
        self.assertContains(r, 'Mtindo wa tovuti:')
        self.assertContains(r, '?mtindo=industrial#mtindo')
        r = self.client.get(f'/manage/wateja/{LEAD_ID}/?mtindo=industrial')
        self.assertContains(r, '<b>Industrial Bold</b>')
        self.assertContains(r, 'uses the **Industrial Bold** direction')

    @mock.patch('apps.leads_board.requests.get')
    def test_business_photos_in_prompt_and_page(self, get):
        from apps import lead_prompt
        pics = ['https://kili.co.tz/img/pool.jpg', 'javascript:alert(1)', 'https://kili.co.tz/a b.jpg']
        text = lead_prompt.for_lead(dict(REPORT, photos=pics))
        self.assertIn("Photos from the business's own website", text)
        self.assertIn('- https://kili.co.tz/img/pool.jpg', text)
        self.assertNotIn('javascript:', text)
        self.assertNotIn('a b.jpg', text)
        self.assertNotIn("own website (real", lead_prompt.for_lead(REPORT))
        get.return_value = _resp(data=dict(REPORT, photos=pics[:1]))
        r = self.client.get(f'/manage/wateja/{LEAD_ID}/')
        self.assertContains(r, 'Picha za biashara (1)')
        self.assertContains(r, 'src="https://kili.co.tz/img/pool.jpg"')


@override_settings(LEADSCOUT_ADMIN_KEY='k-scan', PANEL_ASYNC=False)
class NotWhatsappTest(TestCase):
    """Mmiliki, Des 28 2026: "namba nyingi sio za WhatsApp"."""

    def setUp(self):
        caches['fast'].clear()
        caches['default'].clear()
        self.boss = User.objects.create_user('boss', password='x', is_staff=True, is_superuser=True)
        self.client.force_login(self.boss)

    @mock.patch('apps.leads_board.requests.get')
    @mock.patch('apps.leads_board.requests.post')
    def test_action_reaches_scan_and_sms_shows(self, post, get):
        sms = {'id': 9, 'channel': 'sms', 'status': 'draft', 'to': '255754123456', 'subject': '',
               'body': 'Habari Mama Asha', 'sent_at': None, 'created_at': '2026-12-28T00:00:00+00:00',
               'send_link': 'sms:+255754123456?body=Habari'}
        after = dict(REPORT, messages=[sms], no_whatsapp=True, call_script='1. Habari, naongea na Mama Asha?',
                     actions=dict(REPORT['actions'], not_whatsapp='Si WhatsApp (tuma SMS)'))
        post.return_value = _resp(200, after)
        get.return_value = _resp(data=after)
        r = self.client.post(f'/manage/wateja/{LEAD_ID}/hatua/', {'action': 'not_whatsapp'}, follow=True)
        self.assertEqual(post.call_args.kwargs['json']['action'], 'not_whatsapp')
        self.assertContains(r, 'Fungua SMS na utume')
        self.assertContains(r, 'sms:+255754123456')
        self.assertContains(r, 'Ukipiga simu')
        self.assertContains(r, 'si ya WhatsApp')


@override_settings(LEADSCOUT_ADMIN_KEY='k-scan', PANEL_ASYNC=False)
class EmailOffTest(TestCase):
    """Mmiliki, Des 28 2026: "nikitaka kutuma kwa email inagoma na kuandika email protected".
    Cloudflare Email Obfuscation ilikuwa inabadilisha mailto: za rasimu."""

    def setUp(self):
        caches['fast'].clear()
        caches['default'].clear()
        self.boss = User.objects.create_user('boss', password='x', is_staff=True, is_superuser=True)
        self.client.force_login(self.boss)

    @mock.patch('apps.leads_board.requests.get')
    def test_pages_ask_cloudflare_not_to_hide_emails(self, get):
        get.return_value = _resp(data=REPORT)
        r = self.client.get(f'/manage/wateja/{LEAD_ID}/')
        html = r.content.decode()
        self.assertLess(html.index('<!--email_off-->'), html.index('Ujumbe'))
        self.assertIn('<!--/email_off-->', html)
        get.return_value = _resp(data=BOARD)
        self.assertContains(self.client.get('/manage/wateja/'), '<!--email_off-->')
