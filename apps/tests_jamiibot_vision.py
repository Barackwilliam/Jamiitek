"""
JamiiBot inaona picha za wateja (apps/chatbot/vision.py).
"""
import base64
import json
from unittest import mock

from django.core.cache import cache
from django.test import TestCase, override_settings

from apps.chatbot import vision
from apps import tests_jamiibot_shop as shop_tests

CUSTOMER, Rec = shop_tests.CUSTOMER, shop_tests.Rec

IMG = base64.b64encode(b'\xff\xd8\xff' + b'x' * 500).decode()


def _gemini(text, status=200):
    r = mock.Mock(status_code=status)
    r.json.return_value = {'candidates': [{'content': {'parts': [{'text': text}]}}]}
    r.text = json.dumps(r.json.return_value)
    return r


@override_settings(JAMIIBOT_GEMINI_API_KEY='k', GEMINI_API_KEY='')
class VisionUnitTests(TestCase):
    def setUp(self):
        from apps.tests_jamiibot_brain import _BotMixin
        cache.clear()
        self.bot = _BotMixin.make_bot(self)

    def test_describe_sends_the_picture_and_returns_short_text(self):
        with mock.patch('apps.chatbot.vision.requests.post',
                        return_value=_gemini('Kiatu cha ngozi cheusi, size 42.')) as post:
            text = vision.describe(self.bot, IMG, 'image/jpeg', 'mna hiki?')
        self.assertEqual(text, 'Kiatu cha ngozi cheusi, size 42.')
        body = post.call_args.kwargs['json']
        parts = body['contents'][0]['parts']
        self.assertEqual(parts[0]['inline_data'], {'mime_type': 'image/jpeg', 'data': IMG})
        self.assertIn('Duka Bora', parts[1]['text'])
        self.assertIn('mna hiki?', parts[1]['text'])
        self.assertEqual(post.call_args.kwargs['params'], {'key': 'k'})

    def test_uses_current_model_and_retries_400_without_thinking(self):
        """Gemini 3 inakataa thinkingBudget 0; picha zinatumia model ile ile ya majibu."""
        from apps import llm
        cache.set(llm.MODEL_KEY, {llm.flash_model(): 'gemini-3.5-flash-lite'})
        with mock.patch('apps.chatbot.vision.requests.post',
                        side_effect=[_gemini('', status=400), _gemini('Kiatu.')]) as post:
            text = vision.describe(self.bot, IMG)
        self.assertEqual(text, 'Kiatu.')
        first, second = post.call_args_list
        self.assertIn('gemini-3.5-flash-lite:generateContent', first.args[0])
        self.assertEqual(first.kwargs['json']['generationConfig']['thinkingConfig'], {'thinkingLevel': 'minimal'})
        self.assertNotIn('thinkingConfig', second.kwargs['json']['generationConfig'])

    def test_no_key_big_picture_or_odd_type_is_skipped(self):
        big = base64.b64encode(b'x' * (vision.MAX_BYTES + 1)).decode()
        with mock.patch('apps.chatbot.vision.requests.post') as post:
            self.assertEqual(vision.describe(self.bot, big, 'image/jpeg'), '')
            self.assertEqual(vision.describe(self.bot, IMG, 'image/gif'), '')
            with mock.patch('apps.chatbot.ai_engine.jamiibot_gemini_key', return_value=''):
                self.assertEqual(vision.describe(self.bot, IMG, 'image/jpeg'), '')
        post.assert_not_called()

    def test_limit_reached_pauses_gemini(self):
        from apps.chatbot import ai_engine
        with mock.patch('apps.chatbot.vision.requests.post', return_value=_gemini('', status=429)):
            self.assertEqual(vision.describe(self.bot, IMG), '')
        self.assertTrue(cache.get(ai_engine.GEMINI_COOL_KEY))
        with mock.patch('apps.chatbot.vision.requests.post') as post:
            self.assertEqual(vision.describe(self.bot, IMG), '')
        post.assert_not_called()

    def test_payment_reads_reference_and_amount(self):
        reply = json.dumps({'is_payment': True, 'ref': 'QWE12345RT', 'amount': 'Tsh 40,000'})
        with mock.patch('apps.chatbot.vision.requests.post', return_value=_gemini(reply)):
            self.assertEqual(vision.payment(IMG), ('QWE12345RT', 'Tsh 40,000'))
        with mock.patch('apps.chatbot.vision.requests.post',
                        return_value=_gemini(json.dumps({'is_payment': False, 'ref': 'X'}))):
            self.assertEqual(vision.payment(IMG), ('', ''))
        with mock.patch('apps.chatbot.vision.requests.post', return_value=_gemini('si json')):
            self.assertEqual(vision.payment(IMG), ('', ''))


@override_settings(JAMIIBOT_GEMINI_API_KEY='k', GEMINI_API_KEY='')
class VisionFlowTests(TestCase):
    """Picha inapita kwenye `_process_message` kama ujumbe halisi wa bridge."""

    # Duka na bot ileile ya majaribio ya duka (bila kurudia majaribio yake)
    setUp = shop_tests.JamiiBotShopTest.setUp
    say = shop_tests.JamiiBotShopTest.say
    conv = shop_tests.JamiiBotShopTest.conv

    def picture(self, caption=''):
        from apps.chatbot.views import _baileys_to_msg_data, _process_message
        self.n += 1
        data = _baileys_to_msg_data({'phone': CUSTOMER, 'jid': f'{CUSTOMER}@s.whatsapp.net',
                                     'message_id': f'p{self.n}', 'msg_type': 'image', 'text': caption,
                                     'image_base64': IMG, 'image_mime': 'image/jpeg'})
        wa = Rec()
        _process_message(self.bot, data, handler=wa)
        return wa

    def test_picture_without_words_is_understood_and_answered_by_ai(self):
        from apps.chatbot import views
        with mock.patch('apps.chatbot.vision.requests.post',
                        return_value=_gemini('Kiatu cha ngozi cheusi.')):
            wa = self.picture()
        self.assertEqual(wa.to_customer(), ['Jibu la AI'])
        asked = views.BotAIEngine.return_value.get_response.call_args.args[1]
        self.assertIn('Kiatu cha ngozi cheusi.', asked)
        saved = self.conv().messages.filter(role='user').first()
        self.assertIn('Mfumo umeiona hivi: Kiatu cha ngozi cheusi.', saved.content)

    def test_picture_with_words_keeps_the_words(self):
        from apps.chatbot import views
        with mock.patch('apps.chatbot.vision.requests.post', return_value=_gemini('Shati jekundu.')):
            self.picture('mna size L?')
        asked = views.BotAIEngine.return_value.get_response.call_args.args[1]
        self.assertIn('Shati jekundu.', asked)
        self.assertIn('mna size L?', asked)

    def test_when_gemini_fails_the_old_reply_is_kept(self):
        from apps.chatbot import views
        with mock.patch('apps.chatbot.vision.requests.post', return_value=_gemini('', status=500)):
            wa = self.picture()
        self.assertIn('Nimepokea picha yako', wa.to_customer()[0])
        views.BotAIEngine.return_value.get_response.assert_not_called()

    def test_payment_picture_gives_owner_the_reference(self):
        from apps.chatbot.models import Order
        for t in ('bidhaa', '2', '1', '2', 'nitachukua', '1'):
            self.say(t)
        reply = json.dumps({'is_payment': True, 'ref': 'QWE12345RT', 'amount': 'Tsh 15,000'})
        with mock.patch('apps.chatbot.vision.requests.post', return_value=_gemini(reply)) as post:
            wa = self.picture()
        order = Order.objects.get()
        self.assertEqual(order.status, 'payment_sent')
        self.assertIn('QWE12345RT', order.payment_ref)
        self.assertIn('kutoka picha', order.payment_ref)
        self.assertIn('QWE12345RT', wa.to_owner()[0])
        self.assertEqual(post.call_count, 1)          # picha ya malipo haielezwi mara ya pili
