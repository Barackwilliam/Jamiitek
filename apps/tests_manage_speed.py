"""
Panel ya staff (/manage/): kasi na muonekano (Des 22 2026).

William: "dashboard ya manage iwe faster ... kila kitu kijitegemee sio lazima kila
mtu akibonyeza page yote ifanye loading ... apply zile design 3 ... iliyopo sasa
usiondoe iwe default ... less than 0.4s".
"""
from django.contrib.auth import get_user_model
from django.core.cache import caches
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext

User = get_user_model()


class _Staff(TestCase):
    def setUp(self):
        caches['fast'].clear()
        self.boss = User.objects.create_user('boss', password='x', is_staff=True, is_superuser=True)
        self.client.force_login(self.boss)

    def queries(self, url):
        self.client.get(url)
        with CaptureQueriesContext(connection) as q:
            r = self.client.get(url)
        self.assertEqual(r.status_code, 200, url)
        return [x['sql'] for x in q.captured_queries
                if 'django_session' not in x['sql'] and 'auth_user' not in x['sql'].split('FROM')[1][:30]]


class ManageFastNavigationTest(_Staff):
    def test_panel_swaps_only_the_middle_of_the_page(self):
        html = self.client.get('/manage/websites/').content.decode()
        self.assertTrue('js/jt-fast' in html, 'js/jt-fast')
        self.assertTrue('data-jt-scope="^/manage/"' in html, 'data-jt-scope="^/manage/"')
        self.assertTrue('data-jt-instant' in html, 'data-jt-instant')
        for marker in ('id="jtCssA"', 'id="jtCssB"', 'id="jtJsA"', 'id="jtJsB"'):
            self.assertTrue(marker in html, marker)
        # jt-fast ipakiwe kabla ya skeleton_boot (inazuia skrini ya "loading")
        self.assertLess(html.index('js/jt-fast'), html.index('sk-media'))

    def test_editors_and_downloads_load_normally(self):
        import re
        html = self.client.get('/manage/websites/').content.decode()
        full = re.search(r'data-jt-full="([^"]+)"', html).group(1)
        for path in ('/manage/login/', '/manage/logout/', '/manage/profile/', '/manage/invoices/new/',
                     '/manage/proposals/3/edit/', '/manage/receipts/4/pdf/'):
            self.assertRegex(path, full)
        self.assertNotRegex('/manage/infra/audit/', full)
        self.assertNotRegex('/manage/websites/', full)


class ManageQueryBudgetTest(_Staff):
    @override_settings(PANEL_CACHE_SECONDS=120)
    def test_heavy_pages_come_from_ram(self):
        from apps.chatbot.models import ChatbotClient
        for i in range(3):
            u = User.objects.create_user(f'mteja{i}')
            ChatbotClient.objects.create(user=u, full_name=f'M {i}', business_name='Duka', email='a@b.tz', phone='1')
        self.assertEqual(len(self.queries('/manage/')), 0)
        self.assertLessEqual(len(self.queries('/manage/chatbot/')), 1)      # wanaosubiri binadamu tu
        self.assertLessEqual(len(self.queries('/manage/builder/')), 1)
        self.assertLessEqual(len(self.queries('/manage/chatbot/clients/')), 3)

    def test_add_website_does_not_ask_once_per_client(self):
        from apps.models import Client
        for i in range(2):
            Client.objects.create(name=f'A{i}', email=f'a{i}@x.tz', user=User.objects.create_user(f'u{i}'))
        few = len(self.queries('/manage/websites/add/'))
        for i in range(2, 8):
            Client.objects.create(name=f'A{i}', email=f'a{i}@x.tz', user=User.objects.create_user(f'u{i}'))
        self.assertEqual(len(self.queries('/manage/websites/add/')), few)

    def test_bot_clients_counts_are_right_in_one_query(self):
        from apps.chatbot.models import BotConfig, ChatbotClient
        a = ChatbotClient.objects.create(user=User.objects.create_user('a'), full_name='A', business_name='A',
                                         email='a@b.tz', phone='1')
        ChatbotClient.objects.create(user=User.objects.create_user('b'), full_name='B', business_name='B',
                                     email='b@b.tz', phone='2')
        BotConfig.objects.create(client=a, bot_name='Bot A', status='active')
        BotConfig.objects.create(client=a, bot_name='Bot A2', status='active')
        r = self.client.get('/manage/chatbot/clients/')
        self.assertEqual((r.context['total_clients'], r.context['active_bots'], r.context['no_bot']), (2, 1, 1))


class PanelCacheTest(TestCase):
    """Timu ya AI ikihifadhi kitu: nakala iliyopo inaonyeshwa, mpya inajengwa nyuma."""

    def setUp(self):
        caches['fast'].clear()
        self.calls = 0

    def build(self):
        self.calls += 1
        return {'n': self.calls}

    @override_settings(PANEL_CACHE_SECONDS=120, PANEL_ASYNC=False)
    def test_background_change_shows_last_copy_then_the_new_one(self):
        from apps import speed
        self.assertEqual(speed.panel_cache('t', self.build), {'n': 1})
        self.assertEqual(speed.panel_cache('t', self.build), {'n': 1})
        speed.soften_panel()
        self.assertEqual(speed.panel_cache('t', self.build), {'n': 1})   # haikusubiri
        self.assertEqual(speed.panel_cache('t', self.build), {'n': 2})   # mpya imefika

    @override_settings(PANEL_CACHE_SECONDS=120, PANEL_ASYNC=False)
    def test_staff_change_is_seen_at_once(self):
        from apps import speed
        speed.panel_cache('t', self.build)
        speed.bump_panel()
        self.assertEqual(speed.panel_cache('t', self.build), {'n': 2})

    @override_settings(PANEL_CACHE_SECONDS=120, PANEL_ASYNC=False)
    def test_very_old_copy_is_not_shown(self):
        from unittest import mock
        from apps import speed
        speed.panel_cache('t', self.build)
        with mock.patch.object(speed.time, 'monotonic', return_value=speed.time.monotonic() + speed.STALE_MAX + 5):
            self.assertEqual(speed.panel_cache('t', self.build), {'n': 2})

    def test_ai_team_saves_are_soft(self):
        from django.db.models.signals import post_save
        from apps import speed
        from apps.wafanyakazi.models import Kazi
        hard = speed._panel_version()
        soft = speed._counter(speed._PANEL_SOFT)
        speed.soften_panel()
        self.assertEqual(speed._panel_version(), hard)
        self.assertGreater(speed._counter(speed._PANEL_SOFT), soft)


class ManageLookTest(_Staff):
    def test_current_design_is_the_default(self):
        html = self.client.get('/manage/websites/').content.decode()
        self.assertTrue('data-design="asili"' in html, 'data-design="asili"')
        self.assertTrue('css/manage.' in html, 'manage.css')
        self.assertTrue('css/manage-look.' in html, 'manage-look.css')
        self.assertTrue('id="jbLook"' in html, 'id="jbLook"')                     # dirisha la kuchagua
        self.assertTrue('data-design="studio"' in html, 'data-design="studio"')
        self.assertTrue('data-design="pro"' in html, 'data-design="pro"')
        self.assertTrue('data-design="bold"' in html, 'data-design="bold"')

    def test_cookie_picks_design_and_theme(self):
        self.client.cookies['jt_mg_look'] = 'pro.ivory'
        html = self.client.get('/manage/websites/').content.decode()
        self.assertTrue('data-design="pro" data-skin="ivory"' in html, 'data-design="pro" data-skin="ivory"')
        self.assertTrue('content="#FAF8F3"' in html, 'content="#FAF8F3"')

    def test_unknown_cookie_falls_back_to_the_current_design(self):
        self.client.cookies['jt_mg_look'] = '<x>.y'
        html = self.client.get('/manage/websites/').content.decode()
        self.assertTrue('data-design="asili" data-skin="royal"' in html, 'data-design="asili" data-skin="royal"')

    def test_jamiibot_colours_never_touch_the_current_design(self):
        import re
        html = self.client.get('/manage/websites/').content.decode()
        style = html[html.index('<style>'):html.index('</style>')]
        for sel in re.findall(r'(html[^{]*)\{', style):
            if 'data-skin' in sel or sel.strip() == 'html' or '--' in sel:
                self.assertIn(':not([data-design=asili])', sel, sel)

    def test_scope_filter(self):
        from apps.templatetags.mg_look import mg_scope
        self.assertEqual(mg_scope('html{a:1} html[data-skin=x]{b:2}'),
                         'html:not([data-design=asili]){a:1} html:not([data-design=asili])[data-skin=x]{b:2}')


class AuditLogPageTest(_Staff):
    def setUp(self):
        super().setUp()
        from apps.integration_models import IntegrationAuditLog
        IntegrationAuditLog.record('alert', detail={'title': 'SSL ya site inaisha', 'level': 'warn'})
        IntegrationAuditLog.record('sync_manual', user=self.boss)
        IntegrationAuditLog.record('restart_failed', user=self.boss, detail={'error': 'Timeout'})

    def test_page_shows_what_happened_grouped_by_day(self):
        html = self.client.get('/manage/infra/audit/').content.decode()
        self.assertTrue('Leo' in html, 'Leo')
        self.assertTrue('SSL ya site inaisha' in html, 'SSL ya site inaisha')
        self.assertTrue('Timeout' in html, 'Timeout')
        self.assertTrue('Tahadhari' in html, 'Tahadhari')
        self.assertTrue('Imeshindwa' in html, 'Imeshindwa')
        self.assertTrue('class="au-row t-bad"' in html, 'class="au-row t-bad"')

    def test_filters(self):
        html = self.client.get('/manage/infra/audit/?aina=failed').content.decode()
        self.assertTrue('Timeout' in html, 'Timeout')
        self.assertFalse('SSL ya site inaisha' in html, 'SSL ya site inaisha')
        html = self.client.get('/manage/infra/audit/?q=ssl').content.decode()
        self.assertFalse('restart_failed' in html, 'restart_failed')

    def test_query_moja_kwa_kila_chanzo(self):
        # Vyanzo 4 (Infrastructure, matukio, barua, Credentials): swali moja kila kimoja
        self.assertLessEqual(len(self.queries('/manage/infra/audit/')), 4)

    def test_kila_kinachofanyika_kinaonekana(self):
        from apps.activity import record
        from apps.models import EmailLog, VaultLog
        record('payment_completed', 'Asha Mussa paid TZS 25,000', actor='system')
        EmailLog.objects.create(to_email='fedrick@example.com', subject='Invoice INV-9', status='blocked')
        VaultLog.objects.create(user=self.boss, action='view', label='Render (Backend hosting)')
        html = self.client.get('/manage/infra/audit/').content.decode()
        for text in ('Asha Mussa paid TZS 25,000', 'Invoice INV-9', 'fedrick@example.com',
                     'Render (Backend hosting)', 'SSL ya site inaisha'):
            self.assertIn(text, html)
        html = self.client.get('/manage/infra/audit/?aina=money').content.decode()
        self.assertIn('Asha Mussa', html)
        self.assertNotIn('Invoice INV-9', html)
        html = self.client.get('/manage/infra/audit/?q=fedrick').content.decode()
        self.assertIn('Invoice INV-9', html)
        self.assertNotIn('Asha Mussa', html)

    def test_kitendo_cha_staff_ndani_ya_manage_kinarekodiwa(self):
        from apps.models import ActivityEvent
        r = self.client.post('/manage/company-documents/', {'title': ''})   # fomu tupu -> redirect
        self.assertLess(r.status_code, 400)
        e = ActivityEvent.objects.get(action='manage_action')
        self.assertEqual(e.mode, 'off')                    # haitumi email kwa mmiliki
        self.assertEqual(e.actor_kind, 'staff')
        self.assertIn('Company docs', self.client.get('/manage/infra/audit/?aina=staff').content.decode())

    def test_zamani_zaidi_cursor(self):
        from apps import audit_feed
        rows, more = audit_feed.feed(size=2)
        self.assertTrue(more)
        older, _ = audit_feed.feed(before=rows[-1]['at'], size=10)
        self.assertTrue(all(r['at'] < rows[-1]['at'] for r in older))


class TogetherTest(TestCase):
    """apps/speed.together: maswali yasiyotegemeana yanaenda kwa pamoja (Des 22 2026)."""

    def test_results_keep_their_order(self):
        from apps.speed import together
        self.assertEqual(together(lambda: 1, lambda: 2, lambda: 3), [1, 2, 3])

    def test_sqlite_tests_run_one_by_one(self):
        import threading
        from apps.speed import together
        names = together(lambda: threading.current_thread().name, lambda: threading.current_thread().name)
        self.assertEqual(names[0], names[1])

    def test_threads_used_when_allowed_and_failure_falls_back(self):
        import threading
        from unittest import mock
        from apps import speed
        with mock.patch.object(speed, '_parallel_ok', return_value=True), \
                mock.patch.object(speed, '_job', side_effect=lambda fn: fn()):
            names = speed.together(lambda: threading.current_thread().name,
                                   lambda: threading.current_thread().name)
        self.assertNotEqual(names[0], names[1])
        calls = []

        def flaky():
            calls.append(threading.current_thread().name)
            if len(calls) == 1:
                raise RuntimeError('muunganisho umekatika')
            return 'sawa'

        with mock.patch.object(speed, '_parallel_ok', return_value=True), \
                mock.patch.object(speed, '_job', side_effect=lambda fn: fn()):
            self.assertEqual(speed.together(lambda: 'kwanza', flaky), ['kwanza', 'sawa'])
        self.assertEqual(len(calls), 2)

    def test_nested_call_does_not_wait_on_its_own_pool(self):
        from apps import speed
        speed._local.in_pool = True
        try:
            self.assertFalse(speed._parallel_ok())
        finally:
            speed._local.in_pool = False


class ManageClickFeedbackTest(_Staff):
    """William, Des 22 2026: "nalazimika kubonyeza zaidi ya mara 3 ... haijulikani kama nimebonyeza"."""

    def test_press_feedback_styles_are_loaded(self):
        html = self.client.get('/manage/websites/').content.decode()
        self.assertIn('css/interaction.', html)       # mstari wa juu + kitufe kinachozunguka
        self.assertIn('js/interaction.', html)
        self.assertNotIn('Dalili za kubonyeza', html)      # maoni ya template hayaonekani

    def test_jt_fast_keeps_one_request_per_link_and_never_swaps_under_a_finger(self):
        from pathlib import Path
        js = (Path(__file__).parent / 'static' / 'js' / 'jt-fast.js').read_text()
        self.assertIn("cache: 'no-store'", js)            # hakuna foleni ya cache ya Chrome
        self.assertIn('going.url === bare', js)            # mbofyo wa pili hauanzishi upya
        self.assertIn('jt-going', js)                      # dalili papo hapo
        self.assertIn('if (!how.quiet)', js)               # nakala ya kimya haigusi menyu/kichwa
        css = (Path(__file__).parent / 'static' / 'css' / 'manage.css').read_text()
        self.assertIn('.jt-going', css)
        self.assertIn('html.jt-wait .jt-main', css)

    def test_dashboards_render_with_parallel_builders(self):
        for url in ('/manage/', '/manage/wafanyakazi/'):
            self.assertEqual(self.client.get(url).status_code, 200, url)


class HandoffWaitLabelTest(TestCase):
    def test_hours_not_true(self):
        """'mrefu zaidi: saa True' (divisibleby inarudisha True/False) -> idadi ya saa."""
        from pathlib import Path
        from django.template import Context, Template
        html = (Path(__file__).parent / 'templates' / 'management' / 'chatbot_overview.html').read_text()
        self.assertNotIn('waiting_worst|divisibleby', html)
        self.assertIn('{% widthratio waiting_worst 60 1 %}', html)
        self.assertEqual(Template('{% widthratio w 60 1 %}').render(Context({'w': 150})), '2')
