"""
Maneno ya bot yaliyoandikwa kwenye code ni Kiswahili cha kawaida, si tafsiri
ya neno kwa neno ya Kiingereza (zamani: "Kwa njia, nikuite nani?" = "By the way").
"""
import json
from unittest import mock

from django.test import TestCase

from apps.chatbot.models import ASK_NAME_EN, ASK_NAME_SW
from apps.tests_jamiibot_brain import _BotMixin


class AskNameTests(_BotMixin, TestCase):
    def setUp(self):
        self.make_bot(collect_name=True, collect_phone=False)

    def test_question_is_natural_kiswahili(self):
        self.assertEqual(self.bot.ask_name_msg, ASK_NAME_SW)
        self.assertNotIn('Kwa njia', ASK_NAME_SW)
        self.assertIn('jina', ASK_NAME_SW)

    def test_english_only_bot_asks_in_english(self):
        self.bot.language = 'en'
        self.assertEqual(self.bot.ask_name_msg, ASK_NAME_EN)

    def test_website_chat_asks_for_the_name_after_the_welcome(self):
        r = self.client.post(f'/chatbot/web/{self.bot.id}/', json.dumps({'visitor': 'abc123def456'}),
                             content_type='application/json')
        replies = r.json()['replies']
        self.assertEqual(replies[-1], ASK_NAME_SW)
        self.assertFalse(any('Kwa njia' in x for x in replies))

    def test_whatsapp_asks_for_the_name_after_the_welcome(self):
        from apps.chatbot.views import _process_message
        wa = mock.Mock()
        wa.send_text.return_value = {'success': True}
        _process_message(self.bot, {'from': '255722000222', 'text': 'Habari',
                                    'message_id': 'm1', 'jid': '255722000222@s.whatsapp.net'},
                         handler=wa)
        sent = [c.args[1] if len(c.args) > 1 else c.kwargs.get('text', '') for c in wa.send_text.call_args_list]
        self.assertIn(ASK_NAME_SW, sent)
        self.assertFalse(any('Kwa njia' in str(x) for x in sent))

    def test_prompt_tells_the_ai_not_to_translate_word_for_word(self):
        prompt = self.bot.build_system_prompt()
        self.assertIn('USITAFSIRI neno kwa neno', prompt)
        self.assertIn('"by the way" si "kwa njia"', prompt)
