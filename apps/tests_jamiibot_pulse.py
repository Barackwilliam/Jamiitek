"""
Dashibodi ya JamiiBot: watu walio online SASA na taarifa za papo hapo (pulse.py).

William (Des 21 2026): idadi ya walio online ionekane ndani ya sekunde moja
mtu akifungua ukurasa, na ujumbe ukiingia mmiliki apate taarifa papo hapo.
Dashibodi inauliza /chatbot/live/ kila sekunde, kwa hiyo jibu lake halipaswi
kugusa database hata kidogo.
"""
import json
from unittest import mock

from django.db import connection
from django.test import SimpleTestCase, TestCase
from django.test.utils import CaptureQueriesContext

from apps.chatbot import pulse
from apps.tests_jamiibot_widget import _WidgetMixin, RAW, KEY


class PulseStoreTests(SimpleTestCase):
    def setUp(self):
        pulse.reset()

    def test_seen_gone_and_expiry(self):
        pulse.seen('b1', 'wA', 'https://duka.co.tz/')
        pulse.seen('b1', 'wB')
        pulse.seen('b1', 'wA')          # yule yule: bado ni 2
        pulse.seen('b2', 'wC')
        self.assertEqual((pulse.online('b1'), pulse.online('b2')), (2, 1))
        pulse.gone('b1', 'wB')
        self.assertEqual(pulse.online('b1'), 1)
        later = pulse._now() + pulse.ONLINE_SECONDS + 1
        with mock.patch.object(pulse, '_now', return_value=later):
            self.assertEqual(pulse.online('b1'), 0)

    def test_snapshot_shows_only_new_loud_events(self):
        pulse.seen('b1', 'wA')                       # kimya: hesabu tu
        first = pulse.snapshot('b1')['seq']
        pulse.event('b1', 'msg', {'text': 'Bei gani?'})
        pulse.event('b1', 'order', {'code': 'A1'})
        snap = pulse.snapshot('b1', first)
        self.assertEqual(snap['online'], 1)
        self.assertEqual([e['kind'] for e in snap['events']], ['msg', 'order'])
        self.assertEqual(pulse.snapshot('b1', snap['seq'])['events'], [])
        self.assertEqual(pulse.snapshot('b2', first)['events'], [])   # bot nyingine haioni

    def test_token_is_signed_and_expires(self):
        tok = pulse.token('b1')
        self.assertEqual(pulse.check(tok), ['b1'])
        self.assertEqual(pulse.check(pulse.token(['b1', 'b2'])), ['b1', 'b2'])
        bid, exp, sig = tok.split('.')
        self.assertIsNone(pulse.check(f'b2.{exp}.{sig}'))
        self.assertIsNone(pulse.check('takataka'))
        with mock.patch.object(pulse, '_now', return_value=int(exp) + 1):
            self.assertIsNone(pulse.check(tok))


class LiveEndpointTests(_WidgetMixin, TestCase):
    def setUp(self):
        super().setUp()
        pulse.reset()

    def live(self, since=0, tok=None):
        return self.client.get('/chatbot/live/', {'k': tok or pulse.token(self.bot.id), 'since': since})

    def test_bad_ticket_is_refused(self):
        self.assertEqual(self.live(tok='x.1.y').status_code, 403)

    def test_visitor_counts_at_once_and_reply_uses_no_database(self):
        self.live()   # tiketi inaifanya bot ijulikane
        r = self.client.post(f'/chatbot/web/{self.bot.id}/seen/',
                             json.dumps({'visitor': RAW, 'url': 'https://duka.co.tz/'}),
                             content_type='application/json')
        self.assertEqual(r.status_code, 200)
        with CaptureQueriesContext(connection) as q:
            r = self.live()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['online'], 1)
        self.assertEqual(r['Cache-Control'], 'no-store')
        self.assertEqual(len(q), 0)
        self.client.post(f'/chatbot/web/{self.bot.id}/gone/', json.dumps({'visitor': RAW}),
                         content_type='application/json')
        self.assertEqual(self.live().json()['online'], 0)

    def test_counted_even_when_database_writes_are_rate_limited(self):
        self.live()
        with mock.patch('apps.chatbot.ratelimit._hit', return_value=(False, 0)):
            r = self.client.post(f'/chatbot/web/{self.bot.id}/seen/', json.dumps({'visitor': RAW}),
                                 content_type='application/json')
        self.assertEqual(r.status_code, 429)
        self.assertEqual(self.live().json()['online'], 1)

    def test_handoff_and_order_reach_the_dashboard(self):
        start = self.live().json()['seq']
        self.web.start_handoff(by='customer')
        pulse.event(self.bot.id, 'order', {'code': 'A7', 'total': 5000, 'name': 'Asha'})
        kinds = [e['kind'] for e in self.live(start).json()['events']]
        self.assertEqual(kinds, ['handoff', 'order'])

    def test_owner_taking_over_is_not_announced(self):
        start = self.live().json()['seq']
        self.web.start_handoff(by='owner')
        self.assertEqual(self.live(start).json()['events'], [])


class LookCookieTests(_WidgetMixin, TestCase):
    def login(self):
        self.client.force_login(self.bot.client.user)

    def test_default_is_studio_royal(self):
        self.login()
        html = self.client.get('/chatbot/dashboard/').content.decode()
        self.assertIn('data-skin="royal" data-design="studio"', html)
        self.assertIn('data-online', html)
        self.assertIn('/chatbot/live/', html)

    def test_choice_is_kept_and_bad_values_fall_back(self):
        self.login()
        self.client.cookies['jb_look'] = 'pro.ivory'
        self.assertIn('data-skin="ivory" data-design="pro"',
                      self.client.get('/chatbot/dashboard/').content.decode())
        self.client.cookies['jb_look'] = '"><script>.x'
        self.assertIn('data-skin="royal" data-design="studio"',
                      self.client.get('/chatbot/dashboard/').content.decode())


class DeliveredSoundTests(_WidgetMixin, TestCase):
    """William (Des 21 2026): aliyetuma anasikia mlio ujumbe ukishamfikia mwenzake."""
    def setUp(self):
        super().setUp()
        pulse.reset()

    def events(self, start):
        return [e for e in pulse.snapshot(self.bot.id, start)['events']]

    def test_dashboard_hears_when_the_visitor_got_the_reply(self):
        from apps.chatbot import livechat
        livechat.human_reply(self.web, 'Nipo hapa')
        start = pulse.snapshot(self.bot.id)['seq']
        self.assertEqual(self.events(start), [])          # bado haijamfikia mgeni
        r = self.client.get(f'/chatbot/web/{self.bot.id}/poll/', {'visitor': RAW})
        self.assertEqual([m['text'] for m in r.json()['messages']], ['Nipo hapa'])
        self.assertEqual([(e['kind'], e['ch']) for e in self.events(start)], [('delivered', 'web')])
        start = pulse.snapshot(self.bot.id)['seq']
        self.client.get(f'/chatbot/web/{self.bot.id}/poll/', {'visitor': RAW, 'after': r.json()['cursor']})
        self.assertEqual(self.events(start), [])          # mara moja tu

    def test_dashboard_hears_when_whatsapp_took_the_reply(self):
        from apps.chatbot import livechat
        from apps.chatbot.models import Conversation
        from apps.tests_jamiibot_live import _wa
        conv = Conversation.objects.create(bot=self.bot, customer_phone='255711999888')
        start = pulse.snapshot(self.bot.id)['seq']
        with mock.patch('apps.chatbot.bridge.BaileysHandler', return_value=_wa(ok=False)):
            livechat.human_reply(conv, 'Mzigo utafika kesho')
        self.assertEqual(self.events(start), [])          # haikufika: hakuna mlio
        with mock.patch('apps.chatbot.bridge.BaileysHandler', return_value=_wa()):
            livechat.human_reply(conv, 'Mzigo utafika kesho')
        self.assertEqual([(e['kind'], e['ch']) for e in self.events(start)], [('delivered', 'whatsapp')])

    def test_widget_and_dashboard_carry_both_sounds(self):
        js = self.widget_js()
        self.assertIn("ding('out')", js)
        self.assertIn("ding('in')", js)
        self.client.force_login(self.bot.client.user)
        html = self.client.get('/chatbot/dashboard/').content.decode()
        self.assertIn("ev.kind==='delivered'", html)


class AccountWideOnlineTests(_WidgetMixin, TestCase):
    """
    William (Des 21 2026): simu 2 zilifungua tovuti yake, dashibodi ikaonyesha 0.
    Tovuti ilitumia bot moja; dashibodi ilikuwa kwenye bot mpya zaidi ya akaunti.
    """
    def setUp(self):
        super().setUp()
        from django.core.cache import caches
        caches['fast'].clear()
        pulse.reset()

    def test_visitor_on_another_bot_of_the_account_is_counted(self):
        import re
        from apps.chatbot.models import BotConfig
        newer = BotConfig.objects.create(client=self.bot.client, bot_name='Mpya', business_name='Duka Bora',
                                         status='active', is_active=True)
        self.client.force_login(self.bot.client.user)
        html = self.client.get('/chatbot/dashboard/').content.decode()
        self.assertIn(newer.bot_name, html)                       # dashibodi iko kwenye bot mpya
        tok = re.search(r'data-pulse="([^"]+)"', html).group(1)
        self.assertEqual(sorted(pulse.check(tok)), sorted([str(self.bot.id), str(newer.id)]))
        # Simu mbili zinafungua tovuti inayotumia bot ya zamani, bila kitambulisho cha awali
        for raw in ('aaaaaa111111', 'bbbbbb222222'):
            self.client.post(f'/chatbot/web/{self.bot.id}/seen/', json.dumps({'visitor': raw}),
                             content_type='application/json')
        r = self.client.get('/chatbot/live/', {'k': tok})
        self.assertEqual(r.json()['online'], 2)

    def test_widget_gives_a_new_visitor_an_id_before_the_first_ping(self):
        js = self.widget_js()
        self.assertIn('if (!getVisitor()) setVisitor(newVisitor());', js)


class SitePingTests(TestCase):
    def test_jamiitek_pages_ping_at_once_with_the_widget_id(self):
        html = self.client.get('/').content.decode()
        self.assertIn("k='jt_wc_'+b", html)
        self.assertIn("sendBeacon('/chatbot/web/'+b+'/seen/'", html)

    def test_the_note_about_the_ping_is_not_shown_on_the_page(self):
        html = self.client.get('/').content.decode()
        self.assertNotIn('Wageni walio online', html)
        self.assertNotIn('{#', html)


class OtherBotOfTheAccountTests(_WidgetMixin, TestCase):
    """William (Des 21 2026): hesabu ilisema 1 online lakini orodha ya Visitors
    ilisema hakuna mtu, na tangazo la ujumbe lilifungua mazungumzo yasiyoonekana."""
    def setUp(self):
        super().setUp()
        from django.core.cache import caches
        from apps.chatbot.models import BotConfig
        caches['fast'].clear()
        pulse.reset()
        self.newer = BotConfig.objects.create(client=self.bot.client, bot_name='Mpya', business_name='Duka Bora',
                                              status='active', is_active=True)
        self.client.force_login(self.bot.client.user)

    def test_visitors_page_lists_visitors_of_every_bot(self):
        self.client.post(f'/chatbot/web/{self.bot.id}/seen/',
                         json.dumps({'visitor': RAW, 'url': 'https://duka.co.tz/bei', 'title': 'Bei'}),
                         content_type='application/json')
        html = self.client.get('/chatbot/visitors/?partial=1').content.decode()
        self.assertNotIn('Nobody is on your website', html)
        self.assertIn('Bei', html)
        self.assertIn(f'?bot={self.bot.id}', html)
        self.assertIn('data-count-online="1"', html)
        self.assertNotIn(' data-online=', html)     # hesabu ya juu isiifute orodha
        r = self.client.post(f'/chatbot/visitors/{KEY}/invite/?bot={self.bot.id}', {'text': 'Karibu!'})
        self.assertTrue(r.json()['ok'])

    def test_message_on_the_other_bot_opens_and_switches_bot(self):
        from apps.chatbot.models import Message
        Message.objects.create(conversation=self.web, role='user', content='Habari, bei ya viatu?')
        r = self.client.get(f'/chatbot/conversations/{self.web.id}/')
        self.assertEqual(r.status_code, 200)
        self.assertIn('Habari, bei ya viatu?', r.content.decode())
        self.assertEqual(self.client.session['jb_bot'], str(self.bot.id))
        # Jibu na jumbe mpya zinafanya kazi kwa bot hiyo
        r = self.client.get(f'/chatbot/conversations/{self.web.id}/messages/')
        self.assertEqual(r.status_code, 200)

    def test_conversation_of_another_account_is_still_hidden(self):
        from django.contrib.auth.models import User
        from apps.chatbot.models import BotConfig, ChatbotClient, Conversation
        u = User.objects.create_user('mwingine', 'm@x.com', 'x')
        other = BotConfig.objects.create(client=ChatbotClient.objects.create(user=u, full_name='M', business_name='M',
                                                                            email='m@x.com'),
                                         bot_name='M', business_name='M', status='active', is_active=True)
        c = Conversation.objects.create(bot=other, customer_phone='255700000999')
        self.assertEqual(self.client.get(f'/chatbot/conversations/{c.id}/').status_code, 404)
