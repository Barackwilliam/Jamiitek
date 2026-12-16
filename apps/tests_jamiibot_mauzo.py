"""
JamiiBot kama chombo cha mauzo: sheria za huduma, leads, taarifa kwa mmiliki, amri `wateja`.
"""
import json
from datetime import timedelta
from unittest import mock

from django.test import TestCase, SimpleTestCase
from django.utils import timezone

from apps.tests_jamiibot_brain import _BotMixin, _groq

HOT = json.dumps({"jina": "Asha", "anachotaka": "Website ya duka", "bajeti": "300,000",
                  "lini": "wiki ijayo", "hatua": "anataka",
                  "muhtasari": "Anataka website ya duka lake, bajeti 300,000."})
COLD = json.dumps({"jina": "", "anachotaka": "", "bajeti": "", "lini": "",
                   "hatua": "anauliza", "muhtasari": "Anauliza tu."})


def _wa():
    wa = mock.Mock()
    wa.send_text.return_value = {'success': True, 'message_id': 'x'}
    return wa


class LeadParseTests(SimpleTestCase):
    def test_parse_accepts_fenced_json_and_cleans_stage(self):
        from apps.chatbot import leads
        out = leads.parse('```json\n{"jina": "Juma", "hatua": "SIJUI", "bajeti": null}\n```')
        self.assertEqual(out['jina'], 'Juma')
        self.assertEqual(out['hatua'], 'anauliza')
        self.assertEqual(out['bajeti'], '')

    def test_parse_rejects_garbage(self):
        from apps.chatbot import leads
        self.assertIsNone(leads.parse('samahani, siwezi'))
        self.assertIsNone(leads.parse('{haina json'))

    def test_hot_rules(self):
        from apps.chatbot import leads
        self.assertTrue(leads.is_hot({'hatua': 'tayari'}))
        self.assertTrue(leads.is_hot({'anachotaka': 'logo', 'lini': 'kesho'}))
        self.assertFalse(leads.is_hot({'anachotaka': 'logo'}))
        self.assertFalse(leads.is_hot(None))

    def test_buying_words_in_both_languages(self):
        from apps.chatbot import leads
        for text in ('Bei ya website ni ngapi?', 'Nahitaji app', 'How much is the plan?', 'I want to order'):
            self.assertTrue(leads.has_intent(text), text)
        self.assertFalse(leads.has_intent('Habari za asubuhi'))


class LeadCaptureTests(_BotMixin, TestCase):
    def setUp(self):
        self.make_bot(owner_whatsapp='+255750000001', notify_handoff=True)

    def say(self, text, role='user'):
        from apps.chatbot.models import Message
        Message.objects.create(conversation=self.conv, role=role, content=text)

    def test_no_intent_no_ai_call(self):
        from apps.chatbot import leads
        self.say('Habari')
        with mock.patch('apps.llm.post') as post:
            self.assertIsNone(leads.maybe_capture(self.bot, _wa(), self.conv, 'Habari'))
        post.assert_not_called()

    def test_hot_lead_is_saved_and_owner_told_once(self):
        from apps.chatbot import leads
        wa = _wa()
        self.say('Nahitaji website ya duka, bajeti 300,000, wiki ijayo')
        with mock.patch('apps.llm.post', return_value=_groq(HOT)):
            lead = leads.maybe_capture(self.bot, wa, self.conv, 'Nahitaji website ya duka')
        self.conv.refresh_from_db()
        self.assertEqual(lead['anachotaka'], 'Website ya duka')
        self.assertEqual(self.conv.metadata['lead']['bajeti'], '300,000')
        self.assertEqual(self.conv.customer_name, 'Asha')
        self.assertIn('notified_at', self.conv.metadata['lead'])
        wa.send_text.assert_called_once()
        to, text = wa.send_text.call_args[0]
        self.assertEqual(to, '+255750000001')
        self.assertIn('Website ya duka', text)
        self.assertIn('simamisha 255711000111', text)

        # Ujumbe unaofuata wenye nia: lead inasasishwa lakini mmiliki hapigiwi tena
        self.say('Bei ya hosting je?')
        with mock.patch('apps.llm.post', return_value=_groq(HOT)):
            leads.maybe_capture(self.bot, wa, self.conv, 'Bei ya hosting je?')
        wa.send_text.assert_called_once()

    def test_owner_told_again_after_a_week(self):
        from apps.chatbot import leads
        wa = _wa()
        old = (timezone.now() - timedelta(days=8)).isoformat()
        self.conv.metadata = {'lead': {'anachotaka': 'logo', 'lini': 'kesho', 'notified_at': old}}
        self.conv.save()
        self.say('Nataka kuagiza logo')
        with mock.patch('apps.llm.post', return_value=_groq(HOT)):
            leads.maybe_capture(self.bot, wa, self.conv, 'Nataka kuagiza logo')
        wa.send_text.assert_called_once()

    def test_cold_lead_saved_without_telling_owner(self):
        from apps.chatbot import leads
        wa = _wa()
        self.say('Bei ni ngapi?')
        with mock.patch('apps.llm.post', return_value=_groq(COLD)):
            leads.maybe_capture(self.bot, wa, self.conv, 'Bei ni ngapi?')
        self.conv.refresh_from_db()
        self.assertEqual(self.conv.metadata['lead']['hatua'], 'anauliza')
        wa.send_text.assert_not_called()

    def test_respects_notification_switch(self):
        from apps.chatbot import leads
        self.bot.notify_handoff = False
        self.bot.save()
        wa = _wa()
        self.say('Nataka website')
        with mock.patch('apps.llm.post', return_value=_groq(HOT)):
            leads.maybe_capture(self.bot, wa, self.conv, 'Nataka website')
        wa.send_text.assert_not_called()

    def test_ai_failure_never_breaks_the_chat(self):
        from apps.chatbot import leads
        self.say('Nataka website')
        with mock.patch('apps.llm.post', side_effect=RuntimeError('mtandao')):
            self.assertIsNone(leads.maybe_capture(self.bot, _wa(), self.conv, 'Nataka website'))

    def test_owner_command_lists_leads(self):
        from apps.chatbot import handoff
        self.conv.last_message_at = timezone.now()
        self.conv.metadata = {'lead': {'jina': 'Asha', 'anachotaka': 'Website ya duka', 'hatua': 'tayari'}}
        self.conv.save()
        wa = _wa()
        self.assertTrue(handoff.handle_owner_command(self.bot, wa, '255750000001', 'wateja'))
        text = wa.send_text.call_args[0][1]
        self.assertIn('Asha', text)
        self.assertIn('Website ya duka', text)

    def test_handoff_alert_shows_what_the_customer_wants(self):
        from apps.chatbot import handoff
        self.conv.metadata = {'lead': {'anachotaka': 'App ya simu', 'bajeti': '1,000,000'}}
        self.conv.save()
        wa = _wa()
        handoff.notify_owner(self.bot, wa, self.conv, 'Ameomba')
        text = wa.send_text.call_args[0][1]
        self.assertIn('Anataka kununua', text)
        self.assertIn('App ya simu', text)


class SalesRulesInPromptTests(_BotMixin, TestCase):
    def test_every_bot_gets_customer_care_and_sales_rules(self):
        self.make_bot()
        prompt = self.bot.build_system_prompt(question='Bei ya viatu?')
        self.assertIn('HUDUMA KWA MTEJA NA MAUZO', prompt)
        self.assertIn('usishushe bei', prompt)

    def test_owner_rules_still_come_first(self):
        self.make_bot(custom_rules='Usitaje bei kabisa.')
        prompt = self.bot.build_system_prompt()
        self.assertLess(prompt.index('Usitaje bei kabisa.'), prompt.index('HUDUMA KWA MTEJA NA MAUZO'))
