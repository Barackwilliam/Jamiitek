"""
Chat ya moja kwa moja: mmiliki anamjibu mgeni wa tovuti (dashboard au WhatsApp),
kidirisha kinachukua jibu kwa `web_poll`, na uokoaji wa chat timu ikichelewa.
"""
import json
from datetime import timedelta
from unittest import mock

from django.test import TestCase, SimpleTestCase
from django.utils import timezone

from apps.tests_jamiibot_brain import _BotMixin

RAW = 'abc123def456'          # kitambulisho ghafi cha browser
KEY = 'w' + RAW               # funguo ya database (`webchat._customer_key`)
REF = 'def456'                # kumbukumbu fupi kwa mmiliki


def _wa(ok=True):
    wa = mock.Mock()
    wa.send_text.return_value = {'success': ok, 'message_id': 'x', 'error': '' if ok else 'down'}
    return wa


class _LiveMixin(_BotMixin):
    def setUp(self):
        from apps.chatbot.models import Conversation
        self.make_bot(owner_whatsapp='+255750000001', notify_handoff=True)
        self.web = Conversation.objects.create(bot=self.bot, customer_phone=KEY,
                                               metadata={'state': 'chat'})

    def visitor_says(self, text):
        from apps.chatbot.models import Message
        Message.objects.create(conversation=self.web, role='user', content=text)

    def poll(self, after=''):
        url = f'/chatbot/web/{self.bot.id}/poll/?visitor={RAW}'
        if after:
            url += '&after=' + after.replace('+', '%2B')
        return self.client.get(url, HTTP_ORIGIN='https://duka.co.tz')


class DashboardReplyTests(_LiveMixin, TestCase):
    def setUp(self):
        super().setUp()
        from django.contrib.auth.models import User
        self.client.force_login(User.objects.get(username='duka'))

    def reply(self, conv, text):
        return self.client.post(f'/chatbot/conversations/{conv.id}/reply/', {'text': text})

    def test_reply_reaches_the_website_visitor_through_poll(self):
        self.visitor_says('Nataka kuongea na mtu')
        self.web.start_handoff(by='customer', reason='Ameomba')
        r = self.reply(self.web, 'Habari, mimi ni Asha. Nikusaidie nini?')
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()['ok'])

        msg = self.web.messages.get(role='assistant')
        self.assertEqual(msg.ai_model, 'mtu')

        d = self.poll().json()
        self.assertEqual([m['text'] for m in d['messages']], ['Habari, mimi ni Asha. Nikusaidie nini?'])
        self.assertTrue(d['messages'][0]['human'])
        self.assertTrue(d['handoff'])
        self.assertTrue(d['live'])

        # Kuuliza tena kwa cursor mpya: hakuna kinachorudiwa
        again = self.poll(d['cursor']).json()
        self.assertEqual(again['messages'], [])

    def test_replying_pauses_the_bot_for_that_visitor(self):
        self.assertFalse(self.web.is_human_handoff)
        self.reply(self.web, 'Karibu, nipo hapa.')
        self.web.refresh_from_db()
        self.assertTrue(self.web.is_human_handoff)
        self.assertEqual(self.web.handoff_by, 'owner')

    def test_empty_reply_is_refused(self):
        r = self.reply(self.web, '   ')
        self.assertEqual(r.status_code, 400)
        self.assertFalse(self.web.messages.exists())

    def test_whatsapp_reply_is_sent_then_saved(self):
        wa = _wa()
        with mock.patch('apps.chatbot.bridge.BaileysHandler', return_value=wa):
            r = self.reply(self.conv, 'Mzigo utafika kesho')
        self.assertTrue(r.json()['ok'])
        wa.send_text.assert_called_once()
        self.assertEqual(wa.send_text.call_args[0][:2], ('255711000111', 'Mzigo utafika kesho'))
        self.assertTrue(self.conv.messages.filter(ai_model='mtu').exists())

    def test_failed_whatsapp_reply_is_not_saved(self):
        with mock.patch('apps.chatbot.bridge.BaileysHandler', return_value=_wa(ok=False)):
            r = self.reply(self.conv, 'Mzigo utafika kesho')
        self.assertEqual(r.status_code, 400)
        self.assertIn('WhatsApp', r.json()['error'])
        self.assertFalse(self.conv.messages.exists())

    def test_cannot_reply_to_another_owners_conversation(self):
        from django.contrib.auth.models import User
        from apps.chatbot.models import BotConfig, ChatbotClient, Conversation
        other = User.objects.create_user('mwingine', 'm@x.com', 'x')
        cl = ChatbotClient.objects.create(user=other, full_name='M', business_name='M', email='m@x.com')
        bot2 = BotConfig.objects.create(client=cl, bot_name='B2', business_name='M',
                                        status='active', is_active=True)
        conv2 = Conversation.objects.create(bot=bot2, customer_phone='wzzzzzz999999')
        r = self.reply(conv2, 'Habari')
        self.assertEqual(r.status_code, 404)
        self.assertFalse(conv2.messages.exists())

    def test_messages_feed_returns_new_messages_only(self):
        self.visitor_says('Swali la kwanza')
        url = f'/chatbot/conversations/{self.web.id}/messages/'
        first = self.client.get(url).json()
        self.assertEqual([m['text'] for m in first['messages']], ['Swali la kwanza'])
        self.visitor_says('Swali la pili')
        after = first['cursor'].replace('+', '%2B')
        nxt = self.client.get(url + '?after=' + after).json()
        self.assertEqual([m['text'] for m in nxt['messages']], ['Swali la pili'])

    def test_detail_page_has_reply_box_and_web_ref(self):
        r = self.client.get(f'/chatbot/conversations/{self.web.id}/')
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        self.assertIn('id="replyForm"', html)
        self.assertIn(f'jibu {REF}', html)
        self.assertNotIn('Read-only view', html)


class WebChatLiveTests(_LiveMixin, TestCase):
    def test_poll_allows_cross_site_get(self):
        r = self.poll()
        self.assertEqual(r.status_code, 200)
        self.assertIn('GET', r['Access-Control-Allow-Methods'])
        self.assertEqual(r['Cache-Control'], 'no-store')

    def test_poll_for_unknown_visitor_is_empty(self):
        r = self.client.get(f'/chatbot/web/{self.bot.id}/poll/?visitor=hakunamtu99')
        self.assertEqual(r.json()['messages'], [])

    def test_poll_never_returns_normal_bot_replies(self):
        from apps.chatbot.models import Message
        self.visitor_says('Bei?')
        Message.objects.create(conversation=self.web, role='assistant', content='Bei ni 10,000',
                               ai_model='gemini')
        self.assertEqual(self.poll().json()['messages'], [])

    def test_visitor_chatting_with_a_person_is_not_told_to_queue_or_call(self):
        from apps.chatbot import livechat
        self.web.start_handoff(by='customer', reason='Ameomba')
        livechat.human_reply(self.web, 'Nipo hapa')
        r = self.client.post(f'/chatbot/web/{self.bot.id}/', json.dumps(
            {'visitor': RAW, 'message': 'Asante, bei ni ngapi?'}), content_type='application/json')
        d = r.json()
        self.assertTrue(d['handoff'])
        self.assertTrue(d['live'])
        self.assertEqual(d['call_number'], '')
        self.assertFalse(any('foleni' in x for x in d['replies']))

    def test_waiting_visitor_still_gets_queue_message(self):
        self.web.start_handoff(by='customer', reason='Ameomba')
        r = self.client.post(f'/chatbot/web/{self.bot.id}/', json.dumps(
            {'visitor': RAW, 'message': 'Bado nasubiri'}), content_type='application/json')
        d = r.json()
        self.assertFalse(d['live'])
        self.assertTrue(any('foleni' in x for x in d['replies']))

    def test_opening_the_window_returns_a_cursor(self):
        r = self.client.post(f'/chatbot/web/{self.bot.id}/', json.dumps({'visitor': RAW}),
                             content_type='application/json')
        d = r.json()
        self.assertIn('cursor', d)
        self.assertFalse(d['handoff'])

    def test_reply_left_while_visitor_was_away_arrives_when_they_return(self):
        from apps.chatbot import livechat
        self.visitor_says('Nataka mtu')
        self.web.start_handoff(by='customer', reason='Ameomba')
        livechat.human_reply(self.web, 'Samahani kwa kuchelewa, nipo sasa')
        # Mgeni anarudi bila cursor (ukurasa mpya)
        d = self.poll().json()
        self.assertEqual([m['text'] for m in d['messages']], ['Samahani kwa kuchelewa, nipo sasa'])

    def test_widget_script_knows_where_to_poll(self):
        r = self.client.get(f'/chatbot/widget/{self.bot.id}.js')
        js = r.content.decode()
        self.assertIn(f'/chatbot/web/{self.bot.id}/poll/', js)
        self.assertIn('function poll()', js)


class RescueTests(_LiveMixin, TestCase):
    def start_waiting(self, minutes_ago, by='customer'):
        self.web.start_handoff(by=by, reason='Ameomba')
        self.web.handoff_at = timezone.now() - timedelta(minutes=minutes_ago)
        self.web.save(update_fields=['handoff_at'])

    def test_no_rescue_before_time(self):
        from apps.chatbot import livechat
        self.start_waiting(1)
        self.assertIsNone(livechat.maybe_rescue(self.web))
        self.assertTrue(self.web.is_human_handoff)

    def test_rescue_once_then_bot_takes_over(self):
        from apps.chatbot import livechat
        self.start_waiting(livechat.RESCUE_AFTER_MINUTES + 1)
        wa = _wa()
        with mock.patch('apps.chatbot.bridge.BaileysHandler', return_value=wa), \
                mock.patch('apps.chatbot.bridge.is_configured', return_value=True):
            msg = livechat.maybe_rescue(self.web)
        self.assertIsNotNone(msg)
        self.assertEqual(msg.ai_model, 'rescue')
        self.web.refresh_from_db()
        self.assertFalse(self.web.is_human_handoff)
        # Mmiliki anaambiwa, pamoja na namna ya kujibu bado
        to, text = wa.send_text.call_args[0]
        self.assertEqual(to, '+255750000001')
        self.assertIn(f'jibu {REF}', text)
        # Mara moja tu kwa handoff hiyo hiyo
        self.web.is_human_handoff = True
        self.web.save(update_fields=['is_human_handoff'])
        self.assertIsNone(livechat.maybe_rescue(self.web))
        self.assertEqual(self.web.messages.filter(ai_model='rescue').count(), 1)

    def test_no_rescue_when_owner_already_replied(self):
        from apps.chatbot import livechat
        self.start_waiting(10)
        livechat.human_reply(self.web, 'Nipo')
        self.assertIsNone(livechat.maybe_rescue(self.web))

    def test_no_rescue_when_owner_paused_the_bot_himself(self):
        from apps.chatbot import livechat
        self.start_waiting(10, by='owner')
        self.assertIsNone(livechat.maybe_rescue(self.web))

    def test_no_rescue_for_whatsapp_customers(self):
        from apps.chatbot import livechat
        self.conv.start_handoff(by='customer', reason='x')
        self.conv.handoff_at = timezone.now() - timedelta(minutes=30)
        self.conv.save(update_fields=['handoff_at'])
        self.assertIsNone(livechat.maybe_rescue(self.conv))

    def test_poll_delivers_the_rescue_message(self):
        from apps.chatbot import livechat
        self.visitor_says('Nataka mtu')
        self.start_waiting(livechat.RESCUE_AFTER_MINUTES + 1)
        with mock.patch('apps.chatbot.bridge.is_configured', return_value=False):
            d = self.poll().json()
        self.assertEqual([m['text'] for m in d['messages']], [livechat.RESCUE_TEXT])
        self.assertFalse(d['handoff'])

    def test_hourly_reminder_for_web_visitor_is_saved_not_sent_to_whatsapp(self):
        from django.core.management import call_command
        self.start_waiting(70, by='owner')
        with mock.patch('apps.chatbot.bridge.BaileysHandler', return_value=_wa()) as bh:
            call_command('check_handoffs', quiet=True)
        for c in bh.call_args_list:
            self.assertNotEqual(c.kwargs.get('jid'), KEY)
        sent_to_visitor = [c for c in bh.return_value.send_text.call_args_list if c[0][0] == KEY]
        self.assertEqual(sent_to_visitor, [])
        self.assertTrue(self.web.messages.filter(ai_model='rescue').exists())


class OwnerWhatsAppReplyTests(_LiveMixin, TestCase):
    def test_jibu_command_replies_to_website_visitor(self):
        from apps.chatbot import handoff
        self.web.start_handoff(by='customer', reason='Ameomba')
        wa = _wa()
        self.assertTrue(handoff.handle_owner_command(self.bot, wa, '255750000001',
                                                     f'jibu {REF} Ndiyo tunayo, karibu dukani'))
        msg = self.web.messages.get(ai_model='mtu')
        self.assertEqual(msg.content, 'Ndiyo tunayo, karibu dukani')
        self.assertIn('Imefika', wa.send_text.call_args[0][1])

    def test_jibu_keeps_case_of_the_message(self):
        from apps.chatbot import handoff
        handoff.handle_owner_command(self.bot, _wa(), '255750000001', f'JIBU {REF} Bei ni TSh 10,000')
        self.assertEqual(self.web.messages.get(ai_model='mtu').content, 'Bei ni TSh 10,000')

    def test_jibu_unknown_ref(self):
        from apps.chatbot import handoff
        wa = _wa()
        handoff.handle_owner_command(self.bot, wa, '255750000001', 'jibu zzzzzz habari')
        self.assertIn('Sijampata', wa.send_text.call_args[0][1])
        self.assertFalse(self.web.messages.exists())

    def test_jibu_without_text_explains_usage(self):
        from apps.chatbot import handoff
        wa = _wa()
        handoff.handle_owner_command(self.bot, wa, '255750000001', f'jibu {REF}')
        self.assertIn('jibu a1b2c3', wa.send_text.call_args[0][1])

    def test_endelea_with_web_ref_resumes_that_visitor(self):
        from apps.chatbot import handoff
        from apps.chatbot.models import Conversation
        self.conv.start_handoff(by='customer', reason='x')
        self.web.start_handoff(by='customer', reason='x')
        handoff.handle_owner_command(self.bot, _wa(), '255750000001', f'endelea {REF}')
        self.web.refresh_from_db()
        self.assertFalse(self.web.is_human_handoff)
        self.assertTrue(Conversation.objects.get(pk=self.conv.pk).is_human_handoff)

    def test_handoff_notice_for_web_visitor_explains_jibu(self):
        from apps.chatbot import handoff
        self.web.start_handoff(by='customer', reason='Ameomba')
        wa = _wa()
        handoff.notify_owner(self.bot, wa, self.web, 'Ameomba')
        text = wa.send_text.call_args[0][1]
        self.assertIn(f'jibu {REF}', text)
        self.assertIn('mgeni wa tovuti', text)
        self.assertNotIn('WhatsApp ya biashara', text)


class ParseCommandTests(SimpleTestCase):
    def test_phone_numbers_still_work(self):
        from apps.chatbot.handoff import parse_command
        self.assertEqual(parse_command('endelea 255712345678'), ('resume', '255712345678'))
        self.assertEqual(parse_command('endelea 0712 345 678'), ('resume', '0712345678'))

    def test_web_refs(self):
        from apps.chatbot.handoff import parse_command
        self.assertEqual(parse_command('endelea a1b2c3'), ('resume', 'a1b2c3'))
        self.assertEqual(parse_command('endelea 482913'), ('resume', '482913'))
        self.assertEqual(parse_command('endelea'), ('resume', None))


class WordingTests(SimpleTestCase):
    """Mteja anaambiwa "mtoa huduma", si "mtu wa kweli" au "mtu wa timu"."""

    def test_default_handoff_message_says_mtoa_huduma(self):
        from apps.chatbot.models import BotConfig
        msg = BotConfig._meta.get_field('human_handoff_msg').default
        self.assertIn('mtoa huduma', msg)
        self.assertNotIn('mtu wa kweli', msg)

    def test_asking_for_mtoa_huduma_starts_handoff(self):
        from apps.chatbot.handoff import detect
        self.assertTrue(detect('Naomba kuongea na mtoa huduma')[0])

    def test_widget_status_says_mtoa_huduma(self):
        from apps.chatbot.webchat import _WIDGET_JS
        self.assertIn('Mtoa huduma yuko hapa', _WIDGET_JS)
        self.assertNotIn('mtu wa timu', _WIDGET_JS.lower())
