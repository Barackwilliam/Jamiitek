"""
JamiiBot — ubongo: maarifa yanayohusika, bidhaa, oda, muda, ukaguzi wa bei, handoff.
"""
import json
from datetime import datetime
from unittest import mock
from zoneinfo import ZoneInfo

from django.core.cache import cache
from django.test import TestCase, SimpleTestCase, override_settings


def _http(status, body):
    r = mock.Mock(status_code=status)
    r.json.return_value = body
    r.text = json.dumps(body)
    return r


def _groq(text):
    return _http(200, {"choices": [{"message": {"content": text}}], "usage": {"total_tokens": 10}})


class _BotMixin:
    def make_bot(self, **kw):
        from django.contrib.auth.models import User
        from apps.chatbot.models import BotConfig, ChatbotClient, Conversation
        cache.clear()
        user = User.objects.create_user("duka", "d@x.com", "x")
        client = ChatbotClient.objects.create(user=user, full_name="D", business_name="Duka Bora",
                                              email="d@x.com")
        fields = dict(client=client, bot_name="Bora", business_name="Duka Bora",
                      description="Duka la viatu na nguo Kariakoo.", status="active", is_active=True)
        fields.update(kw)
        self.bot = BotConfig.objects.create(**fields)
        # Mteja wa kifurushi cha Pro (10,000/=): vipengele vyote vya dashboard
        # viko wazi (angalia apps/chatbot/plans.py; vikomo vina majaribio yake
        # kwenye tests_jamiibot_plans.py)
        from apps.chatbot.models import BotSubscription, SubscriptionPlan
        BotSubscription.objects.create(bot=self.bot, plan=SubscriptionPlan.objects.get(slug='pro'),
                                       status='active')
        self.conv = Conversation.objects.create(bot=self.bot, customer_phone="255711000111")
        return self.bot

    def add_many_faqs(self, n=60):
        from apps.chatbot.models import BotFAQ
        for i in range(n):
            BotFAQ.objects.create(bot=self.bot, question=f"Swali la jumla namba {i} kuhusu mpangilio wa ndani",
                                  answer=f"Jibu refu la mfano namba {i} " + "maelezo " * 12)


class KnowledgeSelectionTests(_BotMixin, TestCase):
    def test_small_knowledge_sends_everything_like_before(self):
        from apps.chatbot.models import BotFAQ
        self.make_bot()
        BotFAQ.objects.create(bot=self.bot, question="Mnafungua saa ngapi?", answer="Saa 2 asubuhi.")
        BotFAQ.objects.create(bot=self.bot, question="Mnapeleka mikoani?", answer="Ndiyo, kwa basi.")
        prompt = self.bot.build_system_prompt(question="Mnafungua saa ngapi?")
        self.assertIn("Saa 2 asubuhi.", prompt)
        self.assertIn("Ndiyo, kwa basi.", prompt)
        self.assertNotIn("sehemu ya taarifa zetu", prompt)

    def test_large_knowledge_sends_only_what_matches(self):
        from apps.chatbot.models import BotFAQ
        self.make_bot()
        self.add_many_faqs()
        BotFAQ.objects.create(bot=self.bot, question="Mnapeleka mikoani? Usafirishaji ukoje?",
                              answer="Tunatuma mikoani kwa basi kila siku.")
        prompt = self.bot.build_system_prompt(question="Je mnapeleka mzigo mikoani?")
        self.assertIn("Tunatuma mikoani kwa basi", prompt)
        self.assertNotIn("namba 59", prompt)
        self.assertIn("sehemu ya taarifa zetu", prompt)
        self.assertLess(len(prompt), 12000)

    def test_follow_up_uses_previous_message(self):
        from apps.chatbot.models import BotFAQ
        self.make_bot()
        self.add_many_faqs()
        BotFAQ.objects.create(bot=self.bot, question="Usafirishaji wa mikoani unagharimu kiasi gani?",
                              answer="Mikoani ni TZS 10,000.")
        prompt = self.bot.build_system_prompt(question="na gharama yake?",
                                              context="Mnapeleka mikoani usafirishaji?")
        self.assertIn("Mikoani ni TZS 10,000.", prompt)

    def test_products_with_price_and_stock_are_known(self):
        from apps.chatbot.models import Product
        self.make_bot(shop_enabled=True)
        Product.objects.create(bot=self.bot, name="Raba za Nike", price=45000, category="Viatu")
        Product.objects.create(bot=self.bot, name="Kofia ya jua", price=8000, in_stock=False)
        prompt = self.bot.build_system_prompt(question="mna raba?")
        self.assertIn("Raba za Nike: TZS 45,000", prompt)
        self.assertIn("Kofia ya jua: TZS 8,000 — IMEISHA", prompt)
        self.assertIn("aandike *bidhaa*", prompt)

    def test_large_catalog_still_lists_every_name(self):
        from apps.chatbot.models import Product
        self.make_bot()
        self.add_many_faqs()
        Product.objects.create(bot=self.bot, name="Raba za Nike", price=45000)
        Product.objects.create(bot=self.bot, name="Shati la kitenge", price=30000)
        prompt = self.bot.build_system_prompt(question="Raba za Nike bei gani?")
        self.assertIn("Raba za Nike: TZS 45,000", prompt)
        self.assertIn("Bidhaa zote tulizonazo: ", prompt)
        self.assertIn("Shati la kitenge", prompt)

    def test_prompt_knows_today(self):
        self.make_bot()
        fixed = datetime(2026, 12, 12, 9, 30, tzinfo=ZoneInfo("Africa/Dar_es_Salaam"))
        with mock.patch("django.utils.timezone.now", return_value=fixed):
            prompt = self.bot.build_system_prompt()
        self.assertIn("MUDA WA SASA: Jumamosi, 12/12/2026, saa 09:30", prompt)

    def test_owner_rules_still_close_the_prompt(self):
        self.make_bot(custom_rules="Usitoe punguzo.")
        prompt = self.bot.build_system_prompt(question="punguzo?")
        self.assertTrue(prompt.startswith("SHERIA ZA MMILIKI"))
        self.assertTrue(prompt.rstrip().endswith("Zinashinda kila kitu kingine."))


@override_settings(GROQ_API_KEY="q", GEMINI_API_KEY="", JAMIIBOT_GEMINI_API_KEY="")
class EngineBrainTests(_BotMixin, TestCase):
    def setUp(self):
        patcher = mock.patch.dict("os.environ", {"JAMIIBOT_AI": "groq"})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.make_bot()

    def reply(self, text, responses):
        from apps.chatbot.ai_engine import BotAIEngine
        with mock.patch("requests.post", side_effect=responses) as post:
            return BotAIEngine(self.bot).get_response(self.conv, text), post

    def test_customer_message_is_not_sent_twice(self):
        from apps.chatbot.models import Message
        Message.objects.create(conversation=self.conv, role="user", content="Mnafungua saa ngapi?")
        res, post = self.reply("Mnafungua saa ngapi?", [_groq("Saa mbili asubuhi.")])
        users = [m for m in post.call_args.kwargs["json"]["messages"] if m["role"] == "user"]
        self.assertEqual(len(users), 1)

    def test_customer_orders_are_in_context(self):
        from apps.chatbot.models import Order
        Order.objects.create(bot=self.bot, conversation=self.conv, code="K7Q2", total=90000, status="paid",
                             items=[{"name": "Raba za Nike", "price": 45000, "qty": 2}], delivery="Sinza")
        res, post = self.reply("Oda yangu imefika wapi?", [_groq("Oda #K7Q2 imelipwa, inaandaliwa.")])
        system = "\n".join(m["content"] for m in post.call_args.kwargs["json"]["messages"]
                           if m["role"] == "system")
        self.assertIn("Oda #K7Q2", system)
        self.assertIn("2 x Raba za Nike", system)
        self.assertIn("imelipwa", system)
        self.assertEqual(res["content"], "Oda #K7Q2 imelipwa, inaandaliwa.")   # TZS 90,000 si lazima

    def test_invented_price_is_rewritten(self):
        from apps.chatbot.models import BotService
        BotService.objects.create(bot=self.bot, name="Raba", description="Raba za Nike", price="TZS 45,000")
        res, post = self.reply("Raba bei gani?", [_groq("Raba ni TZS 38,000 tu."), _groq("Raba ni TZS 45,000.")])
        self.assertEqual(res["content"], "Raba ni TZS 45,000.")
        self.assertEqual(post.call_count, 2)
        second = post.call_args.kwargs["json"]["messages"]
        self.assertIn("UKAGUZI", second[-1]["content"])
        self.assertEqual(res["guarded"], ["bei TZS 38,000"])

    def test_invented_price_twice_gets_safe_reply(self):
        res, post = self.reply("Bei ya raba?", [_groq("TZS 38,000."), _groq("Ni Tsh 39,000.")])
        self.assertTrue(res["success"])
        self.assertIn("sina taarifa kamili", res["content"].lower())
        self.assertNotIn("38,000", res["content"])

    def test_invented_phone_is_caught(self):
        res, _ = self.reply("Namba yenu?", [_groq("Piga 0712 345 678."), _groq("Sina namba ya kukupa.")])
        self.assertEqual(res["content"], "Sina namba ya kukupa.")

    def test_quantity_maths_is_allowed(self):
        from apps.chatbot.models import Product
        Product.objects.create(bot=self.bot, name="Raba za Nike", price=45000)
        res, post = self.reply("Nataka raba 3", [_groq("Raba 3 ni TZS 135,000.")])
        self.assertEqual(post.call_count, 1)
        self.assertEqual(res["content"], "Raba 3 ni TZS 135,000.")

    def test_english_customer_gets_english_safe_reply(self):
        self.bot.language = "sw+en"
        self.bot.save()
        res, _ = self.reply("How much are the shoes please?", [_groq("$ 9,999"), _groq("They are 8,888 shillings")])
        self.assertIn("confirmed details", res["content"])


class GuardUnitTests(SimpleTestCase):
    def test_amount_formats(self):
        from apps.chatbot.guard import amounts
        self.assertEqual(amounts("TZS 15,000"), {15000})
        self.assertEqual(amounts("Tsh 15k"), {15000})
        self.assertEqual(amounts("shilingi 30 elfu"), {30000})
        self.assertEqual(amounts("25,000/="), {25000})
        self.assertEqual(amounts("TZS 1.500.000"), {1500000})
        self.assertEqual(amounts("saa 2 hadi saa 12, mwaka 2026"), set())

    def test_check(self):
        from apps.chatbot.guard import check
        kb = "Website TZS 450,000. Hosting 15000. WhatsApp +255750910158"
        self.assertTrue(check("Website ni 450,000 na hosting ni 15k.", kb)[0])
        self.assertTrue(check("Zote mbili ni TZS 465,000.", kb)[0])
        self.assertTrue(check("Tupigie 0750 910 158.", kb)[0])
        self.assertFalse(check("Bei ni Tsh 12,000.", kb)[0])
        self.assertFalse(check("Piga 0712 345 678.", kb)[0])


class HandoffWordsTests(SimpleTestCase):
    def test_product_names_are_not_handoff(self):
        from apps.chatbot.handoff import detect
        self.assertFalse(detect("Mnauza human hair? Bei gani?")[0])
        self.assertFalse(detect("Mimi ni agent wa M-Pesa, nataka website")[0])
        self.assertFalse(detect("Kazi ya humanitarian")[0])

    def test_real_requests_still_handoff(self):
        from apps.chatbot.handoff import detect
        self.assertTrue(detect("Nataka kuongea na binadamu")[0])
        self.assertTrue(detect("I want a real person")[0])
        self.assertTrue(detect("Can I talk to an agent?")[0])
        self.assertTrue(detect("Nipigie simu tafadhali")[0])


class JinaUsilolijuaTests(_BotMixin, TestCase):
    """Mteja aliuliza "JamiiLite" (ya WiFi), bot ikajibu kuhusu "JamiiTek".
    Sheria ya 8 inakataza kubadilisha jina usilolijua kuwa jina linalofanana."""

    def setUp(self):
        self.make_bot()

    def test_sheria_ya_jina_iko_kwenye_prompt(self):
        prompt = self.bot.build_system_prompt('Unaijua Jamiilite?')
        self.assertIn('USILIBADILISHE kuwa jina unalolijua', prompt)
        self.assertIn('Tumia jina lile lile alilotaja', prompt)

    def test_demo_ya_jamiitek_inaijua_jamiilite(self):
        from apps.chatbot.demo_seed import seed_demo_bot
        seed_demo_bot(self.bot)
        prompt = self.bot.build_system_prompt('JamiiLite ile ya wifi')
        self.assertIn('JamiiLite 5G', prompt)
        self.assertIn('MikroTik', prompt)
