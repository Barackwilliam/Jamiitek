"""
Majaribio ya kasi ya dashibodi ya JamiiBot (/chatbot/).

- Kila ukurasa unauliza database mara chache, na idadi haiongezeki
  mazungumzo yakiongezeka.
- Menyu ya pembeni inasoma bot mara moja tu (context_processors.portal).
- Kurasa zina alama ambazo jt-fast.js inatumia kubadilisha sehemu ya
  ukurasa bila kupakia upya, na mazungumzo yanafunguka kwenye popup.
- Gunicorn inahudumia maombi kadhaa kwa wakati mmoja (gthread).
"""
from pathlib import Path

from django.conf import settings
from django.db import connection
from django.test import RequestFactory, TestCase
from django.test.utils import CaptureQueriesContext

from apps.tests_jamiibot_brain import _BotMixin

PAGES = ['/chatbot/dashboard/', '/chatbot/conversations/', '/chatbot/knowledge/', '/chatbot/shop/',
         '/chatbot/orders/', '/chatbot/config/', '/chatbot/website/', '/chatbot/billing/']
# Kabla ya mabadiliko haya kurasa hizi zilikuwa na maombi 12–19 kila moja
MAX_QUERIES = 12


class _Portal(_BotMixin):
    def login_with_data(self, conversations=5):
        from apps.chatbot.models import Conversation, Message
        self.make_bot()
        self.client.force_login(self.bot.client.user)
        self.client.post('/chatbot/seed-demo/')
        self.add_conversations(conversations)

    def add_conversations(self, n):
        from apps.chatbot.models import Conversation, Message
        start = getattr(self, '_n', 0)
        for i in range(start, start + n):
            c = Conversation.objects.create(bot=self.bot, customer_phone=f'2557120{i:05d}')
            Message.objects.bulk_create([Message(conversation=c, role='user', content='Bei gani?'),
                                         Message(conversation=c, role='assistant', content='Elfu tano.')])
        self._n = start + n
        self.last_conv = c

    def queries(self, url):
        self.client.get(url)  # cache za kwanza (mipangilio n.k.) zisihesabiwe
        with CaptureQueriesContext(connection) as q:
            r = self.client.get(url)
        self.assertEqual(r.status_code, 200, url)
        return len(q)


class PortalQueryTests(_Portal, TestCase):
    def test_every_page_asks_the_database_only_a_few_times(self):
        self.login_with_data()
        for url in PAGES + [f'/chatbot/conversations/{self.last_conv.id}/']:
            with self.subTest(url=url):
                self.assertLessEqual(self.queries(url), MAX_QUERIES)

    def test_more_conversations_do_not_mean_more_queries(self):
        self.login_with_data(conversations=3)
        before = {u: self.queries(u) for u in ('/chatbot/dashboard/', '/chatbot/conversations/')}
        self.add_conversations(30)
        for url, n in before.items():
            with self.subTest(url=url):
                self.assertEqual(self.queries(url), n)

    def test_order_tab_counts_in_one_query(self):
        from apps.chatbot.models import Order
        from apps.chatbot.shop_views import _order_counts
        self.make_bot()
        for i, st in enumerate(['new', 'paid', 'payment_sent', 'delivered', 'cancelled', 'cancelled']):
            Order.objects.create(bot=self.bot, code=f'A{i}', status=st, total=1000)
        with CaptureQueriesContext(connection) as q:
            counts = _order_counts(self.bot.orders.all())
        self.assertEqual(len(q), 1)
        self.assertEqual(counts, {'open': 3, 'done': 1, 'cancelled': 2})


class PortalContextTests(_Portal, TestCase):
    def test_sidebar_bot_is_read_once_per_request(self):
        from apps.chatbot.context_processors import portal
        self.make_bot()
        req = RequestFactory().get('/chatbot/dashboard/')
        req.user = self.bot.client.user
        ctx = portal(req)
        with CaptureQueriesContext(connection) as q:
            self.assertEqual(ctx['portal_bot'](), self.bot)
            self.assertEqual(ctx['portal_client'](), self.bot.client)
            ctx['portal_bot']()
        self.assertEqual(len(q), 1)

    def test_only_for_signed_in_portal_pages(self):
        from django.contrib.auth.models import AnonymousUser
        from apps.chatbot.context_processors import portal
        self.make_bot()
        req = RequestFactory().get('/blog/')
        req.user = self.bot.client.user
        self.assertEqual(portal(req), {})
        req = RequestFactory().get('/chatbot/dashboard/')
        req.user = AnonymousUser()
        self.assertEqual(portal(req), {})

    def test_sidebar_still_shows_the_bot(self):
        self.login_with_data()
        html = self.client.get('/chatbot/dashboard/').content.decode()
        self.assertIn('Bora', html)
        self.assertIn('/chatbot/knowledge/', html)


class FastNavigationTests(_Portal, TestCase):
    def test_pages_carry_the_marks_fast_navigation_needs(self):
        self.login_with_data()
        for url in PAGES:
            with self.subTest(url=url):
                html = self.client.get(url).content.decode()
                for mark in ('id="jtCssA"', 'id="jtCssB"', 'id="jtJsA"', 'id="jtJsB"',
                             'class="jt-main"', 'js/jt-fast', 'id="jtSb"', 'class="jt-topbar"'):
                    self.assertIn(mark, html)

    def test_conversations_open_in_a_popup(self):
        self.login_with_data()
        for url in ('/chatbot/conversations/', '/chatbot/dashboard/'):
            with self.subTest(url=url):
                html = self.client.get(url).content.decode()
                self.assertRegex(html, rf'/chatbot/conversations/{self.last_conv.id}/" class="conv-item[" ]')
                self.assertIn('data-jt-modal', html)

    def test_script_keeps_special_pages_as_full_loads(self):
        js = (Path(settings.BASE_DIR) / 'apps' / 'static' / 'js' / 'jt-fast.js').read_text()
        for word in ('logout', 'setup', 'connect', 'export'):
            self.assertIn(word, js)
        # Script za ukurasa zinaendeshwa ndani ya { } ili const isirudiwe
        self.assertIn("'{\\n' + code + '\\n}'", js)


class GunicornTests(TestCase):
    def test_serves_several_requests_at_once(self):
        cfg = {}
        src = (Path(settings.BASE_DIR) / 'gunicorn.conf.py').read_text()
        exec(compile(src, 'gunicorn.conf.py', 'exec'), cfg)
        self.assertEqual(cfg['worker_class'], 'gthread')
        self.assertGreaterEqual(cfg['threads'], 2)


# Dec 17: Render ilionyesha dashboard 1.4–1.7s (maswali 9–10) na ripoti 2.2–2.4s
# (maswali 14–15). Kila swali ni ~0.15s kwenda Supabase, kwa hiyo kila ukurasa
# una kikomo chake hapa.
BUDGET = {'/chatbot/dashboard/': 3, '/chatbot/reports/': 5, '/chatbot/conversations/': 3,
          '/chatbot/visitors/': 3, '/chatbot/billing/': 3, 'CONV': 3, 'MSGS': 3,
          # Des 21 2026: kila swali ~0.2s hewani, kwa hiyo 3 ndio kikomo cha < 0.8s
          '/chatbot/contacts/': 2, '/chatbot/bots/': 2, '/chatbot/knowledge/': 3,
          '/chatbot/tickets/': 3}


class UnderPointEightTests(_Portal, TestCase):
    def test_each_page_stays_within_its_query_budget(self):
        self.login_with_data()
        conv = f'/chatbot/conversations/{self.last_conv.id}/'
        for key, most in BUDGET.items():
            url = {'CONV': conv, 'MSGS': conv + 'messages/'}.get(key, key)
            with self.subTest(url=url):
                self.assertLessEqual(self.queries(url), most)

    def _busy_bot(self):
        from datetime import timedelta
        from decimal import Decimal
        from django.utils import timezone
        from apps.chatbot.models import Conversation, Deal, Message, Order, Ticket, WebVisitor
        self.login_with_data(conversations=1)
        Conversation.objects.filter(bot=self.bot).delete()
        now = timezone.now()
        self.add_conversations(4)
        convs = list(Conversation.objects.filter(bot=self.bot).order_by('customer_phone'))
        Conversation.objects.filter(pk=convs[0].pk).update(
            rating='up', rated_at=now, customer_phone='w-1')
        Conversation.objects.filter(pk=convs[1].pk).update(
            rating='down', rated_at=now, handoff_at=now - timedelta(minutes=9))
        Message.objects.create(conversation=convs[1], role='assistant', content='Nipo', ai_model='mtu')
        for i, st in enumerate(('new', 'payment_sent', 'paid', 'cancelled')):
            Order.objects.create(bot=self.bot, code=f'K{i}', status=st, total=Decimal(1000 * (i + 1)),
                                 paid_at=now if st == 'paid' else None)
        Deal.objects.create(bot=self.bot, title='a', stage='won', amount=5000, closed_at=now)
        Deal.objects.create(bot=self.bot, title='b', stage='new', amount=1200)
        Ticket.objects.create(bot=self.bot, number=1, status='open')
        WebVisitor.objects.create(bot=self.bot, key='w-1', session_start=now, last_seen=now)

    def test_report_numbers_are_unchanged(self):
        from apps.chatbot import crm
        self._busy_bot()
        r = crm.report(self.bot, 7)
        self.assertEqual(r['convs'], {'total': 4, 'web': 1, 'wa': 3})
        self.assertEqual(r['ratings'], {'up': 1, 'down': 1})
        self.assertEqual(r['msgs'], {'inbound': 4, 'bot': 4, 'team': 1, 'rescues': 0})
        self.assertEqual((r['handoffs'], r['answered'], r['missed']), (1, 1, 0))
        self.assertEqual(r['orders'], {'placed': 3, 'paid': 1, 'revenue': 3000})
        self.assertEqual(r['deals'], {'won': 1, 'won_value': 5000, 'lost': 0, 'open': 1, 'open_value': 1200})
        self.assertEqual(r['tickets'], {'opened': 1, 'closed': 0, 'open_now': 1})
        self.assertEqual(r['visitors'], {'seen': 1, 'new': 1})
        self.assertEqual(sum(d['web'] + d['wa'] for d in r['daily']), 4)
        self.assertEqual(sum(r['hours']), 4)

    def test_dashboard_numbers_and_order_badge(self):
        import json
        self._busy_bot()
        ctx = self.client.get('/chatbot/dashboard/').context
        self.assertEqual((ctx['total_convs'], ctx['unique_users'], ctx['total_msgs']), (4, 4, 9))
        self.assertEqual(sum(d['count'] for d in json.loads(ctx['analytics_7d'])), 4)
        self.assertEqual(len(json.loads(ctx['analytics_7d'])), 7)
        self.assertEqual(ctx['portal_bot']().open_orders_count, 2)

    def test_second_bot_uses_the_first_bots_plan(self):
        from apps.chatbot import plans
        from apps.chatbot.account import bots_with_extras
        from apps.chatbot.models import BotConfig
        self.make_bot()
        second = BotConfig.objects.create(client=self.bot.client, bot_name='Pili', business_name='Pili')
        got = bots_with_extras(pk=second.pk).get()
        self.assertEqual(got._jb_primary, self.bot.pk)
        self.assertEqual(plans.account_sub(got), self.bot.subscription)
