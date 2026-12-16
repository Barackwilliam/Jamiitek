"""
Hatua 4 ya JamiiBot kama tawk.to: ticket za wateja walioacha namba/email
baada ya kukosa muhudumu, na za WhatsApp nje ya saa za kazi.
"""
import json
from datetime import timedelta
from unittest import mock

from django.test import TestCase, SimpleTestCase
from django.utils import timezone

from apps.tests_jamiibot_widget import _WidgetMixin, RAW, KEY


class FakeWA:
    def __init__(self):
        self.sent = []
        self.jid = None

    def send_text(self, to, text, jid=None):
        self.sent.append((str(to), text))
        return {'success': True, 'message_id': 'x'}


class ExtractContactTests(SimpleTestCase):
    def test_phone_and_email(self):
        from apps.chatbot.tickets import extract_contact
        self.assertEqual(extract_contact('Namba yangu ni 0712 345 678'), ('0712345678', ''))
        self.assertEqual(extract_contact('+255 712-345-678 tafadhali'), ('+255712345678', ''))
        self.assertEqual(extract_contact('asha.m@gmail.com'), ('', 'asha.m@gmail.com'))
        self.assertEqual(extract_contact('0754111222 au Asha@Mail.co.tz'), ('0754111222', 'asha@mail.co.tz'))

    def test_prices_and_short_numbers_are_not_phones(self):
        from apps.chatbot.tickets import extract_contact
        self.assertEqual(extract_contact('Bei ni 150000 au 50,000?'), ('', ''))
        self.assertEqual(extract_contact('Nataka viatu 2 size 42'), ('', ''))


class _TicketMixin(_WidgetMixin):
    def post(self, message):
        return self.client.post(f'/chatbot/web/{self.bot.id}/', json.dumps(
            {'visitor': RAW, 'message': message}), content_type='application/json').json()

    def rescue(self, offline=False):
        from apps.chatbot import livechat
        from apps.chatbot.models import Message
        Message.objects.create(conversation=self.web, role='user', content='Nataka viatu vya harusi size 40')
        Message.objects.create(conversation=self.web, role='user', content='Nataka kuongea na mtu')
        self.web.start_handoff(by='customer', reason='Ameomba')
        self.web.handoff_at = timezone.now() - timedelta(minutes=10)
        self.web.save(update_fields=['handoff_at'])
        with mock.patch('apps.chatbot.widget_settings.is_open', return_value=not offline), \
                mock.patch('apps.chatbot.bridge.is_configured', return_value=False):
            self.assertIsNotNone(livechat.maybe_rescue(self.web))
        self.web.refresh_from_db()


class WebTicketTests(_TicketMixin, TestCase):
    def test_contact_after_rescue_becomes_ticket(self):
        from apps.chatbot.models import Ticket
        self.rescue()
        with mock.patch('apps.chatbot.tickets._tell_owner') as tell:
            d = self.post('0712 345 678')
        t = Ticket.objects.get(bot=self.bot)
        self.assertEqual((t.number, t.phone, t.status, t.source), (1, '0712345678', 'open', 'rescue'))
        self.assertIn('viatu vya harusi', t.request)
        self.assertNotIn('0712', t.request)
        self.assertEqual(t.conversation, self.web)
        self.assertTrue(any('#1' in r and 'namba 0712345678' in r for r in d['replies']), d['replies'])
        tell.assert_called_once()

    def test_offline_confirmation_names_office_hours(self):
        from apps.chatbot.models import Ticket
        self.set_hours()
        self.rescue(offline=True)
        with mock.patch('apps.chatbot.widget_settings.is_open', return_value=False), \
                mock.patch('apps.chatbot.tickets._tell_owner'):
            d = self.post('asha@gmail.com')
        t = Ticket.objects.get(bot=self.bot)
        self.assertEqual((t.email, t.source), ('asha@gmail.com', 'offline'))
        self.assertTrue(any('tukirudi kazini' in r and 'Jumatatu–Ijumaa' in r for r in d['replies']), d['replies'])

    def test_second_contact_fills_same_ticket(self):
        from apps.chatbot.models import Ticket
        self.rescue()
        with mock.patch('apps.chatbot.tickets._tell_owner') as tell:
            self.post('0712345678')
            d = self.post('na email yangu ni asha@gmail.com')
        t = Ticket.objects.get(bot=self.bot)
        self.assertEqual((t.phone, t.email), ('0712345678', 'asha@gmail.com'))
        self.assertEqual(tell.call_count, 1)   # mmiliki anaarifiwa mara moja tu
        self.assertTrue(any('#1' in r for r in d['replies']))

    def test_no_ticket_without_rescue(self):
        from apps.chatbot import tickets
        from apps.chatbot.models import Ticket
        self.assertEqual(tickets.capture_from_web(self.web, 'Namba yangu 0712345678'), '')
        self.assertFalse(Ticket.objects.exists())

    def test_no_ticket_a_day_after_rescue(self):
        from apps.chatbot import tickets
        from apps.chatbot.models import Ticket
        self.rescue()
        meta = self.web.metadata
        meta['rescued_at'] = (timezone.now() - timedelta(hours=30)).isoformat()
        self.web.metadata = meta
        self.web.save()
        self.assertEqual(tickets.capture_from_web(self.web, '0712345678'), '')
        self.assertFalse(Ticket.objects.exists())

    def test_numbers_count_up_per_bot(self):
        from apps.chatbot import tickets
        from apps.chatbot.models import Conversation
        self.rescue()
        with mock.patch('apps.chatbot.tickets._tell_owner'):
            tickets.capture_from_web(self.web, '0712345678')
            other = Conversation.objects.create(bot=self.bot, customer_phone='wzzz999',
                                                metadata={'rescued_for': timezone.now().isoformat()})
            tickets.capture_from_web(other, '0754000111')
        self.assertEqual(sorted(self.bot.tickets.values_list('number', flat=True)), [1, 2])


class WhatsAppTicketTests(_TicketMixin, TestCase):
    def test_outside_hours_customer_gets_honest_reply_and_ticket(self):
        from apps.chatbot import handoff
        from apps.chatbot.models import Message, Ticket
        self.set_hours()
        Message.objects.create(conversation=self.conv, role='user', content='Nataka kuongea na mtu kuhusu oda')
        wa = FakeWA()
        with mock.patch('apps.chatbot.widget_settings.is_open', return_value=False):
            handoff.trigger(self.bot, wa, self.conv, self.conv.customer_phone, reason='Ameomba')
        t = Ticket.objects.get(bot=self.bot)
        self.assertEqual((t.source, t.phone), ('whatsapp', '255711000111'))
        to_customer = [m for to, m in wa.sent if to == '255711000111']
        self.assertTrue(any('#1' in m and 'nje ya saa za kazi' in m for m in to_customer), to_customer)
        self.assertFalse(any('hivi punde' in m for m in to_customer))
        to_owner = [m for to, m in wa.sent if to == '+255750000001']
        self.assertTrue(any('Ticket #1' in m and 'funga 1' in m for m in to_owner), to_owner)

    def test_inside_hours_no_ticket(self):
        from apps.chatbot import handoff
        from apps.chatbot.models import Ticket
        self.set_hours()
        wa = FakeWA()
        with mock.patch('apps.chatbot.widget_settings.is_open', return_value=True):
            handoff.trigger(self.bot, wa, self.conv, self.conv.customer_phone, reason='Ameomba')
        self.assertFalse(Ticket.objects.exists())

    def test_owner_commands(self):
        from apps.chatbot import handoff, tickets
        from apps.chatbot.models import Ticket
        with mock.patch('apps.chatbot.widget_settings.is_open', return_value=False):
            tickets.create(self.conv, 'whatsapp', phone='255711000111')
        wa = FakeWA()
        self.assertTrue(handoff.handle_owner_command(self.bot, wa, '255750000001', 'tiketi'))
        self.assertIn('#1', wa.sent[-1][1])
        self.assertTrue(handoff.handle_owner_command(self.bot, wa, '255750000001', 'funga 1'))
        self.assertEqual(Ticket.objects.get().status, 'closed')
        self.assertIn('imefungwa', wa.sent[-1][1])
        # "funga duka" si amri ya ticket
        self.assertFalse(tickets.handle_owner_command(self.bot, wa, '255750000001', 'funga duka'))


class DashboardTicketTests(_TicketMixin, TestCase):
    def setUp(self):
        super().setUp()
        from django.contrib.auth.models import User
        self.client.force_login(User.objects.get(username='duka'))

    def test_list_and_close(self):
        from apps.chatbot import tickets
        from apps.chatbot.models import Ticket
        t, _ = tickets.create(self.conv, 'whatsapp', phone='255711000111')
        r = self.client.get('/chatbot/tickets/')
        self.assertContains(r, '#1')
        self.assertContains(r, 'https://wa.me/255711000111')
        r = self.client.post('/chatbot/tickets/1/', {'action': 'close'})
        self.assertEqual(r.json(), {'ok': True, 'status': 'closed'})
        self.assertNotContains(self.client.get('/chatbot/tickets/'), 'wa.me/255711000111')
        self.assertContains(self.client.get('/chatbot/tickets/?show=closed'), 'wa.me/255711000111')
        r = self.client.post('/chatbot/tickets/1/', {'action': 'reopen'})
        self.assertEqual(Ticket.objects.get().status, 'open')

    def test_other_owners_cannot_touch_tickets(self):
        from django.contrib.auth.models import User
        from apps.chatbot import tickets
        tickets.create(self.conv, 'whatsapp', phone='255711000111')
        User.objects.create_user('mwingine', 'm@x.com', 'x')
        self.client.force_login(User.objects.get(username='mwingine'))
        r = self.client.post('/chatbot/tickets/1/', {'action': 'close'})
        self.assertIn(r.status_code, (302, 404))

    def test_conversation_shows_open_ticket(self):
        from apps.chatbot import tickets
        tickets.create(self.conv, 'whatsapp', phone='255711000111')
        r = self.client.get(f'/chatbot/conversations/{self.conv.id}/')
        self.assertContains(r, 'TICKET #1')
