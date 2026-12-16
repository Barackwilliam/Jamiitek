"""
Inbox moja (hatua 2): mazungumzo ya tovuti na WhatsApp sehemu moja, tag,
maelezo, kumzuia mteja (ban) na majibu ya haraka.
"""
import json
from unittest import mock

from django.test import TestCase, SimpleTestCase

from apps.tests_jamiibot_brain import _BotMixin

RAW = 'abc123def456'
KEY = 'w' + RAW
REF = 'def456'


class _InboxMixin(_BotMixin):
    def setUp(self):
        from django.contrib.auth.models import User
        from apps.chatbot.models import Conversation, Message
        self.make_bot(owner_whatsapp='+255750000001', notify_handoff=True, collect_name=False)
        self.web = Conversation.objects.create(bot=self.bot, customer_phone=KEY,
                                               customer_name='Neema', metadata={'state': 'chat'})
        Message.objects.create(conversation=self.conv, role='user', content='Bei ya viatu?')
        Message.objects.create(conversation=self.conv, role='assistant', content='Ni 25,000')
        Message.objects.create(conversation=self.web, role='user', content='Mnafungua saa ngapi?')
        self.client.force_login(User.objects.get(username='duka'))

    def contact(self, conv, **data):
        return self.client.post(f'/chatbot/conversations/{conv.id}/contact/', data)


class InboxListTests(_InboxMixin, TestCase):
    def test_list_shows_both_channels_with_the_right_label(self):
        html = self.client.get('/chatbot/conversations/').content.decode()
        self.assertIn('data-channel="web"', html)
        self.assertIn('data-channel="whatsapp"', html)
        self.assertIn(f'Website · ref {REF}', html)
        self.assertIn('255711000111', html)
        # Mgeni wa tovuti haonyeshwi kama namba ya WhatsApp
        self.assertNotIn(f'fa-whatsapp ch-wa"></i> {KEY}', html)

    def test_list_shows_the_last_message(self):
        html = self.client.get('/chatbot/conversations/').content.decode()
        self.assertIn('Ni 25,000', html)
        self.assertIn('Mnafungua saa ngapi?', html)

    def test_tags_appear_and_can_be_filtered(self):
        self.web.tags = ['lead']
        self.web.save()
        html = self.client.get('/chatbot/conversations/').content.decode()
        self.assertIn('#lead', html)
        self.assertIn('<option value="lead">', html)
        self.assertIn('data-tags="|lead|"', html)

    def test_waiting_web_visitor_shows_ref_not_internal_key(self):
        self.web.start_handoff(by='customer', reason='Ameomba')
        html = self.client.get('/chatbot/conversations/').content.decode()
        self.assertIn(f'jibu {REF} ujumbe', html)
        self.assertIn(f'endelea {REF}', html)
        self.assertNotIn(f'endelea {KEY}', html)

    def test_other_owners_cannot_see_or_change_this_inbox(self):
        from django.contrib.auth.models import User
        User.objects.create_user('mwingine', 'm@x.com', 'x')
        self.client.force_login(User.objects.get(username='mwingine'))
        r = self.contact(self.web, action='ban')
        self.assertIn(r.status_code, (302, 404))
        self.web.refresh_from_db()
        self.assertFalse(self.web.is_banned)


class ContactTests(_InboxMixin, TestCase):
    def test_tags_are_cleaned(self):
        r = self.contact(self.web, action='tags', tags='Lead, VIP!!, lead,  jumla  ')
        self.assertEqual(r.json()['tags'], ['lead', 'vip', 'jumla'])
        self.web.refresh_from_db()
        self.assertEqual(self.web.tags, ['lead', 'vip', 'jumla'])

    def test_notes_are_saved(self):
        self.contact(self.web, action='notes', notes='Anataka bei ya jumla, mpigie Jumatatu')
        self.web.refresh_from_db()
        self.assertEqual(self.web.notes, 'Anataka bei ya jumla, mpigie Jumatatu')

    def test_unknown_action_is_refused(self):
        self.assertEqual(self.contact(self.web, action='futa').status_code, 400)

    def test_get_is_refused(self):
        r = self.client.get(f'/chatbot/conversations/{self.web.id}/contact/')
        self.assertEqual(r.status_code, 405)

    def test_ban_ends_waiting_and_unban_undoes_it(self):
        self.web.start_handoff(by='customer', reason='Ameomba')
        d = self.contact(self.web, action='ban').json()
        self.assertTrue(d['banned'])
        self.assertFalse(d['handoff'])
        self.contact(self.web, action='unban')
        self.web.refresh_from_db()
        self.assertFalse(self.web.is_banned)
        self.assertIsNone(self.web.banned_at)

    def test_detail_page_has_contact_panel_and_quick_reply_picker(self):
        self.bot.quick_replies = [{'key': 'bei', 'text': 'Bei zetu ziko hapa'}]
        self.bot.save()
        html = self.client.get(f'/chatbot/conversations/{self.web.id}/').content.decode()
        self.assertIn('id="contactCard"', html)
        self.assertIn('id="qrPop"', html)
        self.assertIn('"key": "bei"', html)


class BanTests(_InboxMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.ai = mock.patch('apps.chatbot.views.BotAIEngine')
        engine = self.ai.start()
        engine.return_value.get_response.return_value = {
            'content': 'Jibu la AI', 'success': True, 'tokens': 5, 'model': 'x', 'latency_ms': 1}
        self.addCleanup(self.ai.stop)
        self.engine = engine

    def test_banned_whatsapp_customer_gets_no_reply_but_message_is_kept(self):
        from apps.chatbot import inbox
        from apps.chatbot.views import _process_message
        inbox.ban(self.conv)
        wa = mock.Mock()
        _process_message(self.bot, {'from': '255711000111', 'text': 'Nataka kuongea na mtu',
                                    'message_id': 'spam1', 'jid': '255711000111@s.whatsapp.net'},
                         handler=wa)
        wa.send_text.assert_not_called()
        self.engine.return_value.get_response.assert_not_called()
        self.conv.refresh_from_db()
        self.assertFalse(self.conv.is_human_handoff)
        self.assertTrue(self.conv.messages.filter(content='Nataka kuongea na mtu').exists())

    def test_banned_website_visitor_gets_no_reply(self):
        from apps.chatbot import inbox
        inbox.ban(self.web)
        r = self.client.post(f'/chatbot/web/{self.bot.id}/', json.dumps(
            {'visitor': RAW, 'message': 'Habari'}), content_type='application/json')
        d = r.json()
        self.assertEqual(d['replies'], [])
        self.assertFalse(d['handoff'])
        self.engine.return_value.get_response.assert_not_called()

    def test_owner_commands_still_work_if_owner_chat_is_banned(self):
        from apps.chatbot import inbox
        from apps.chatbot.models import Conversation
        from apps.chatbot.views import _process_message
        owner = Conversation.objects.create(bot=self.bot, customer_phone='255750000001')
        inbox.ban(owner)
        wa = mock.Mock()
        wa.send_text.return_value = {'success': True}
        _process_message(self.bot, {'from': '255750000001', 'text': 'orodha',
                                    'message_id': 'own1', 'jid': '255750000001@s.whatsapp.net'},
                         handler=wa)
        wa.send_text.assert_called()


class QuickReplyTests(_InboxMixin, TestCase):
    URL = '/chatbot/conversations/quick-replies/'

    def test_save_list_and_delete(self):
        r = self.client.post(self.URL, {'action': 'save', 'key': '/Bei Zetu', 'text': 'Viatu ni 25,000'})
        self.assertEqual(r.json()['items'], [{'key': 'bei-zetu', 'text': 'Viatu ni 25,000'}])
        self.client.post(self.URL, {'action': 'save', 'key': 'saa', 'text': 'Tunafungua saa 2'})
        self.assertEqual([q['key'] for q in self.client.get(self.URL).json()['items']], ['bei-zetu', 'saa'])
        # Jina lile lile linabadilisha, halirudii
        self.client.post(self.URL, {'action': 'save', 'key': 'saa', 'text': 'Saa 3 asubuhi'})
        self.bot.refresh_from_db()
        self.assertEqual(len(self.bot.quick_replies), 2)
        self.client.post(self.URL, {'action': 'delete', 'key': 'saa'})
        self.bot.refresh_from_db()
        self.assertEqual([q['key'] for q in self.bot.quick_replies], ['bei-zetu'])

    def test_empty_fields_are_refused_in_english(self):
        r = self.client.post(self.URL, {'action': 'save', 'key': '', 'text': 'x'})
        self.assertEqual(r.status_code, 400)
        self.assertIn('name', r.json()['error'])
        r = self.client.post(self.URL, {'action': 'save', 'key': 'x', 'text': '  '})
        self.assertIn('text', r.json()['error'])

    def test_limit(self):
        from apps.chatbot import inbox
        self.bot.quick_replies = [{'key': f'k{i}', 'text': 't'} for i in range(inbox.MAX_QUICK)]
        self.bot.save()
        r = self.client.post(self.URL, {'action': 'save', 'key': 'mpya', 'text': 'x'})
        self.assertEqual(r.status_code, 400)
        # Kubadilisha lililopo bado kunaruhusiwa
        r = self.client.post(self.URL, {'action': 'save', 'key': 'k1', 'text': 'mpya'})
        self.assertEqual(r.status_code, 200)

    def test_quick_replies_show_on_the_inbox_page(self):
        self.bot.quick_replies = [{'key': 'bei', 'text': 'Bei zetu ziko hapa'}]
        self.bot.save()
        html = self.client.get('/chatbot/conversations/').content.decode()
        self.assertIn('/bei', html)
        self.assertIn('1 saved', html)


class CleanTagsTests(SimpleTestCase):
    def test_limits(self):
        from apps.chatbot import inbox
        self.assertEqual(len(inbox.clean_tags([f't{i}' for i in range(20)])), inbox.MAX_TAGS)
        self.assertEqual(inbox.clean_tags('a' * 50), ['a' * inbox.MAX_TAG_LEN])
        self.assertEqual(inbox.clean_tags('<script>, ok'), ['script', 'ok'])
        self.assertEqual(inbox.clean_tags(''), [])
