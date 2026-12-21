"""
Mtiririko wa mazungumzo ya JamiiBot (apps/chatbot/flow.py): salamu moja yenye
swali moja, jina linaulizwa na AI mara moja wakati unaofaa, na kinachojulikana
(jina, namba) hakiulizwi tena. Pia Kiswahili cha kawaida badala ya tafsiri ya
neno kwa neno ("Kwa njia, nikuite nani?").
"""
import json
from unittest import mock

from django.test import TestCase, SimpleTestCase

from apps.chatbot import flow
from apps.tests_jamiibot_brain import _BotMixin


class NameAndPhoneParsingTests(SimpleTestCase):
    def test_name_from_an_introduction_anywhere(self):
        self.assertEqual(flow.name_in('Habari, naitwa asha na nataka website'), 'Asha')
        self.assertEqual(flow.name_in('Jina langu ni Asha Juma, nahitaji app'), 'Asha Juma')
        self.assertEqual(flow.name_in('My name is John'), 'John')

    def test_plain_words_are_not_a_name_unless_the_bot_asked(self):
        self.assertEqual(flow.name_in('Asha'), '')
        self.assertEqual(flow.name_in('Asha', asked=True), 'Asha')
        self.assertEqual(flow.name_in('Bei ya website ni ngapi?', asked=True), '')
        self.assertEqual(flow.name_in('Nataka website', asked=True), '')

    def test_phone_numbers(self):
        self.assertEqual(flow.phone_in('namba yangu ni 0712 345 678'), '0712 345 678')
        self.assertEqual(flow.phone_in('+255712345678'), '+255712345678')
        self.assertEqual(flow.phone_in('bei ni 150,000 kwa mwezi'), '')

    def test_reply_that_asks_for_the_name(self):
        self.assertTrue(flow.ASKS_NAME.search('Naomba nikufahamu, jina lako nani? 😊'))
        self.assertFalse(flow.ASKS_NAME.search('Website inaanzia 180,000.'))


class FlowTests(_BotMixin, TestCase):
    def setUp(self):
        self.make_bot(collect_name=True, collect_phone=True,
                      greeting_msg='Karibu JamiiTek! Nikusaidie nini leo?')

    def _wa(self, text, phone='255722000222', mid='m1'):
        from apps.chatbot.views import _process_message
        wa = mock.Mock()
        wa.send_text.return_value = {'success': True}
        _process_message(self.bot, {'from': phone, 'text': text, 'message_id': mid,
                                    'jid': f'{phone}@s.whatsapp.net'}, handler=wa)
        return [c.args[1] for c in wa.send_text.call_args_list]

    def _conv(self, phone='255722000222'):
        from apps.chatbot.models import Conversation
        return Conversation.objects.get(bot=self.bot, customer_phone=phone)

    def test_website_opens_with_one_message_and_one_question(self):
        r = self.client.post(f'/chatbot/web/{self.bot.id}/', json.dumps({'visitor': 'abc123def456'}),
                             content_type='application/json')
        replies = r.json()['replies']
        self.assertEqual(replies, ['Karibu JamiiTek! Nikusaidie nini leo?'])
        self.assertFalse(any('Kwa njia' in x or 'jina lako' in x for x in replies))

    def test_whatsapp_greeting_is_one_message_without_name_gate(self):
        sent = self._wa('Habari')
        self.assertEqual(sent, ['Karibu JamiiTek! Nikusaidie nini leo?'])
        self.assertEqual(self._conv().metadata.get('state'), 'chat')

    def test_first_question_is_answered_and_name_not_asked_yet(self):
        self._wa('Habari')
        conv = self._conv()
        from apps.chatbot.models import Message
        Message.objects.create(conversation=conv, role='user', content='Bei ya website ni ngapi?')
        text = flow.context_text(self.bot, conv)
        self.assertIn('USIULIZE jina sasa', text)
        self.assertIn('Swali MOJA tu', text)

    def test_name_is_asked_once_then_remembered(self):
        conv = self.conv
        from apps.chatbot.models import Message
        Message.objects.create(conversation=conv, role='user', content='Bei ya website?')
        Message.objects.create(conversation=conv, role='assistant', content='Inaanzia 180,000.')
        Message.objects.create(conversation=conv, role='user', content='Sawa, inachukua muda gani?')
        self.assertIn('MARA MOJA tu', flow.context_text(self.bot, conv))

        flow.after_reply(conv, 'Ni wiki 2. Naomba nikufahamu, jina lako nani?')
        self.assertTrue(conv.metadata['name_asked'])
        self.assertIn('USIULIZE tena', flow.context_text(self.bot, conv))

        flow.learn(self.bot, conv, 'Asha')
        conv.refresh_from_db()
        self.assertEqual(conv.customer_name, 'Asha')
        self.assertIn('Amejitambulisha sasa hivi kama "Asha"', flow.context_text(self.bot, conv))

        flow.learn(self.bot, conv, 'Nataka ya duka')
        self.assertIn('Usiulize jina tena', flow.context_text(self.bot, conv))

    def test_skipped_name_is_not_pushed_again(self):
        conv = self.conv
        flow.after_reply(conv, 'Naomba nikufahamu, jina lako nani?')
        flow.learn(self.bot, conv, 'Mnafanya app za Android?')
        conv.refresh_from_db()
        self.assertEqual(conv.customer_name, '')
        self.assertIn('USIULIZE tena', flow.context_text(self.bot, conv))

    def test_phone_given_any_time_is_kept_and_not_asked_again(self):
        conv = self.conv
        flow.learn(self.bot, conv, 'Nipigie 0712 345 678 nataka website')
        conv.refresh_from_db()
        self.assertTrue(conv.metadata['phone_collected'])
        self.assertEqual(conv.metadata['provided_phone'], '0712345678')
        self.assertIn('Ameshatoa namba yake', flow.context_text(self.bot, conv))

    def test_owner_who_turned_off_name_collection_gets_no_name_question(self):
        self.bot.collect_name = False
        self.bot.collect_phone = False
        text = flow.context_text(self.bot, self.conv)
        self.assertNotIn('jina lako', text)
        self.assertNotIn('namba yake ya simu MARA MOJA', text)

    def test_ai_sees_the_flow_rules(self):
        from apps.chatbot.ai_engine import BotAIEngine
        msgs = BotAIEngine(self.bot).build_messages(self.conv, 'Mnatengeneza website?')
        self.assertTrue(any('MTIRIRIKO WA MAZUNGUMZO' in m['content'] for m in msgs if m['role'] == 'system'))

    def test_prompt_tells_the_ai_not_to_translate_word_for_word(self):
        prompt = self.bot.build_system_prompt()
        self.assertIn('USITAFSIRI neno kwa neno', prompt)


class JamiiTekGreetingMigrationTests(_BotMixin, TestCase):
    def test_old_owner_greeting_is_replaced_for_jamiitek_only(self):
        import importlib
        from django.apps import apps as django_apps
        mig = importlib.import_module('apps.chatbot.migrations.0031_salamu_ya_jamiitek')
        old = ('Karibu! Mimi ni *JamiiBot* wa JamiiTek. Nipo tayari kukusaidia kuhudumia wateja wako '
               '24/7. Unapenda kujua kuhusu nini?')
        self.make_bot(business_name='JamiiTek', greeting_msg=old)
        mig.forwards(django_apps, None)
        self.bot.refresh_from_db()
        self.assertEqual(self.bot.greeting_msg, mig.NEW)
        self.assertEqual(self.bot.greeting_msg.count('?'), 1)
        self.assertNotIn('wateja wako', self.bot.greeting_msg)
