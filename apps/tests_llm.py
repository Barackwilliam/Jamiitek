"""Gemini kwanza, Groq akiba — kwa uandishi wote wa JamiiTek (apps/llm.py)."""
import json
from unittest import mock

from django.test import TestCase, override_settings

from apps import llm


def _http(status, body):
    r = mock.Mock(status_code=status, text=json.dumps(body))
    r.json.return_value = body
    return r


GEMINI_OK = {"candidates": [{"content": {"parts": [{"text": "Makala safi ya Kiswahili."}]}, "finishReason": "STOP"}]}
MSGS = [{"role": "system", "content": "Wewe ni mwandishi."}, {"role": "user", "content": "Andika."}]


@override_settings(GEMINI_API_KEY="g", GROQ_API_KEY="q")
class LlmShimTests(TestCase):
    def test_sdk_shim_uses_gemini_first(self):
        with mock.patch("apps.llm.requests.post", return_value=_http(200, GEMINI_OK)) as post, \
             mock.patch("groq.Groq") as groq:
            resp = llm.client().chat.completions.create(model="llama-3.3-70b-versatile", messages=MSGS,
                                                        max_tokens=500, response_format={"type": "json_object"})
        self.assertEqual(resp.choices[0].message.content, "Makala safi ya Kiswahili.")
        self.assertEqual(resp.choices[0].finish_reason, "stop")
        body = post.call_args.kwargs["json"]
        self.assertEqual(body["systemInstruction"]["parts"][0]["text"], "Wewe ni mwandishi.")
        self.assertEqual(body["generationConfig"]["responseMimeType"], "application/json")
        self.assertFalse(groq.called)

    def test_gemini_failure_falls_back_to_groq_with_same_request(self):
        with mock.patch("apps.llm.requests.post", return_value=_http(429, {"error": "quota"})), \
             mock.patch("groq.Groq") as groq:
            groq.return_value.chat.completions.create.return_value = "groq-reply"
            out = llm.client().chat.completions.create(model="llama-3.3-70b-versatile", messages=MSGS,
                                                       max_tokens=500, temperature=0.4)
        self.assertEqual(out, "groq-reply")
        kwargs = groq.return_value.chat.completions.create.call_args.kwargs
        self.assertEqual((kwargs["model"], kwargs["max_tokens"]), ("llama-3.3-70b-versatile", 500))
        groq.assert_called_with(api_key="q")

    def test_ai_provider_groq_skips_gemini(self):
        with mock.patch.dict("os.environ", {"AI_PROVIDER": "groq"}), \
             mock.patch("apps.llm.requests.post") as post, mock.patch("groq.Groq") as groq:
            llm.client().chat.completions.create(model="m", messages=MSGS)
            self.assertIsNone(llm.gemini_response({"messages": MSGS}))
        self.assertFalse(post.called)
        self.assertTrue(groq.called)

    def test_raw_shim_returns_groq_shaped_json(self):
        with mock.patch("apps.llm.requests.post", return_value=_http(200, GEMINI_OK)):
            r = llm.gemini_response({"messages": MSGS, "max_tokens": 300})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["choices"][0]["message"]["content"], "Makala safi ya Kiswahili.")

    def test_max_tokens_maps_to_length(self):
        cut = {"candidates": [{"content": {"parts": [{"text": "nusu"}]}, "finishReason": "MAX_TOKENS"}]}
        with mock.patch("apps.llm.requests.post", return_value=_http(200, cut)):
            resp = llm.client().chat.completions.create(model="m", messages=MSGS)
        self.assertEqual(resp.choices[0].finish_reason, "length")

    def test_writers_get_the_shim(self):
        from apps import blog_ai, docs_ai, proposal_ai
        for mod in (blog_ai, docs_ai, proposal_ai):
            self.assertIsInstance(mod._client(), llm._Client, mod.__name__)

    def test_wafanyakazi_writes_with_gemini(self):
        from apps.wafanyakazi import ai
        ai.reset_budget(3)
        with mock.patch("apps.llm.gemini_chat", return_value=("Makala safi ya Kiswahili.", "stop")), \
             mock.patch("requests.post") as groq_post:
            text = ai.write("mfumo", "andika")
        self.assertEqual(text, "Makala safi ya Kiswahili.")
        self.assertFalse(groq_post.called)


class NoKeysTests(TestCase):
    @override_settings(GEMINI_API_KEY="", GROQ_API_KEY="")
    def test_no_keys(self):
        with mock.patch.dict("os.environ", {"GEMINI_API_KEY": "", "GROQ_API_KEY": ""}):
            self.assertIsNone(llm.client())
            self.assertIsNone(llm.gemini_response({"messages": MSGS}))


@override_settings(GEMINI_API_KEY="g", GROQ_API_KEY="q")
class AiHealthWarningTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def _fail(self, status=429, body=None):
        with mock.patch("apps.llm.requests.post", return_value=_http(status, body or {"error": "RESOURCE_EXHAUSTED"})), \
             mock.patch("groq.Groq"):
            llm.client().chat.completions.create(model="m", messages=MSGS)

    def test_failure_is_recorded_and_cleared_by_success(self):
        self.assertIsNone(llm.health())
        self._fail()
        self._fail()
        h = llm.health()
        self.assertEqual(h["level"], "fallback")
        self.assertIn("Groq ndiyo inaandika", h["title"])
        self.assertIn("Kikomo cha bure", h["reason"])
        self.assertEqual(h["count"], 2)
        with mock.patch("apps.llm.requests.post", return_value=_http(200, GEMINI_OK)):
            llm.gemini_chat(MSGS)
        self.assertIsNone(llm.health())

    def test_bad_key_reason(self):
        self._fail(400, {"error": {"message": "API key not valid. Please pass a valid API key."}})
        self.assertIn("GEMINI_API_KEY haikubaliki", llm.health()["reason"])

    @override_settings(GEMINI_API_KEY="")
    def test_missing_key_warns(self):
        self.assertIn("Gemini haijawekwa", llm.health()["title"])

    @mock.patch.dict("os.environ", {"STAFF_2FA_REQUIRED": "false"})
    def test_staff_see_warning_on_manage_and_ai_admin(self):
        from django.contrib.auth.models import User
        self._fail()
        staff = User.objects.create_superuser("boss", "b@x.com", "x")
        self.client.force_login(staff)
        from apps.two_factor import SESSION_FLAG
        session = self.client.session
        session[SESSION_FLAG] = True
        session.save()
        for url in ("/manage/", "/admin/apps/blogpost/"):
            r = self.client.get(url, secure=True, follow=True)
            self.assertContains(r, "Gemini imeshindwa", msg_prefix=url)

    def test_non_staff_do_not_get_it(self):
        from django.test import RequestFactory
        from django.contrib.auth.models import AnonymousUser
        from apps.context_processors import ai_health
        req = RequestFactory().get("/")
        req.user = AnonymousUser()
        self.assertEqual(ai_health(req), {})


@override_settings(GEMINI_API_KEY="g", GROQ_API_KEY="q")
class GeminiModelReplacementTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    @override_settings(GEMINI_MODEL="gemini-2.5-flash")
    def test_model_suggested_by_google_is_used_and_remembered(self):
        gone = _http(404, {"error": {"message": "This model models/gemini-2.5-flash is no longer available to new "
                                                "users. Please update your code to use models/gemini-3.8-flash for "
                                                "the latest features."}})
        listing = _http(200, {"models": []})
        with mock.patch("apps.llm.requests.post", side_effect=[gone, _http(200, GEMINI_OK)]) as post, \
             mock.patch("apps.llm.requests.get", return_value=listing):
            text, _ = llm.gemini_chat(MSGS)
        self.assertEqual(text, "Makala safi ya Kiswahili.")
        self.assertIn("gemini-3.8-flash:generateContent", post.call_args.args[0])
        with mock.patch("apps.llm.requests.post", return_value=_http(200, GEMINI_OK)) as post:
            llm.gemini_chat(MSGS)
        self.assertIn("gemini-3.8-flash:generateContent", post.call_args.args[0])

    def test_newest_listed_model_of_same_family(self):
        listing = _http(200, {"models": [{"name": f"models/{n}", "supportedGenerationMethods": ["generateContent"]}
                                         for n in ("gemini-2.5-flash", "gemini-3.1-flash", "gemini-3.1-flash-lite",
                                                   "gemini-3.1-pro")]})
        with mock.patch("apps.llm.requests.get", return_value=listing):
            self.assertEqual(llm.replacement_models("gemini-2.5-flash")[0], "gemini-3.1-flash")


@override_settings(GEMINI_API_KEY="g", GROQ_API_KEY="q")
class AiChoiceTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def test_default_is_gemini_flash(self):
        self.assertEqual(llm.selected(), "gemini-flash")
        self.assertTrue(llm.gemini_first())

    def test_groq_choice_goes_groq_first_system_wide(self):
        llm.choose("groq")
        self.assertFalse(llm.gemini_first())
        self.assertIsNone(llm.gemini_response({"messages": MSGS}))
        with mock.patch("apps.llm.requests.post") as post, mock.patch("groq.Groq") as groq:
            groq.return_value.chat.completions.create.return_value = "groq-reply"
            out = llm.client().chat.completions.create(model="llama-3.3-70b-versatile", messages=MSGS)
        self.assertEqual(out, "groq-reply")
        self.assertFalse(post.called)

    def test_groq_failure_falls_back_to_gemini(self):
        llm.choose("groq")
        with mock.patch("apps.llm.requests.post", return_value=_http(200, GEMINI_OK)), \
             mock.patch("groq.Groq") as groq:
            groq.return_value.chat.completions.create.side_effect = RuntimeError("rate limit")
            out = llm.client().chat.completions.create(model="m", messages=MSGS)
        self.assertEqual(out.choices[0].message.content, "Makala safi ya Kiswahili.")

    def test_post_shim_groq_error_falls_back_to_gemini(self):
        llm.choose("groq")
        with mock.patch("apps.llm.requests.post",
                        side_effect=[_http(429, {"error": "limit"}), _http(200, GEMINI_OK)]):
            r = llm.post("https://api.groq.com/openai/v1/chat/completions", json={"messages": MSGS})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["choices"][0]["message"]["content"], "Makala safi ya Kiswahili.")

    def test_pro_choice_uses_pro_model(self):
        llm.choose("gemini-pro")
        with mock.patch("apps.llm.requests.post", return_value=_http(200, GEMINI_OK)) as post:
            llm.gemini_chat(MSGS)
        self.assertIn("gemini-3.1-pro-preview:generateContent", post.call_args.args[0])

    @mock.patch.dict("os.environ", {"STAFF_2FA_REQUIRED": "false"})
    def test_manage_page_switches_and_tests(self):
        from django.contrib.auth.models import User
        from apps.models import AIConfig
        from apps.two_factor import SESSION_FLAG
        staff = User.objects.create_superuser("boss", "b@x.com", "x")
        self.client.force_login(staff)
        session = self.client.session
        session[SESSION_FLAG] = True
        session.save()
        r = self.client.get("/manage/ai/", secure=True)
        self.assertContains(r, "Gemini Flash")
        # kitufe cha Jaribu kinazimwa kikibonyezwa, kwa hiyo "action" lazima iwe hidden input
        self.assertContains(r, '<input type="hidden" name="action" value="test">', count=3)
        self.client.post("/manage/ai/", {"choice": "groq"}, secure=True)   # bila action: haibadilishi
        self.assertEqual(AIConfig.load().choice, "gemini-flash")
        self.assertContains(r, "Tumia hii")
        self.client.post("/manage/ai/", {"choice": "groq", "action": "choose"}, secure=True)
        self.assertEqual(AIConfig.load().choice, "groq")
        self.assertEqual(llm.selected(), "groq")
        self.client.post("/manage/ai/", {"choice": "evil", "action": "choose"}, secure=True)
        self.assertEqual(AIConfig.load().choice, "groq")
        with mock.patch("apps.llm.requests.post", return_value=_http(200, GEMINI_OK)):
            r = self.client.post("/manage/ai/", {"choice": "gemini-flash", "action": "test"}, secure=True, follow=True)
        self.assertContains(r, "Makala safi ya Kiswahili.")
        self.assertEqual(AIConfig.load().choice, "groq")   # kujaribu hakubadili chaguo


def _with_fernet(test_case):
    """Weka FERNET_KEY ya majaribio ili ai_secrets ziweze kuhifadhiwa."""
    from cryptography.fernet import Fernet
    from apps import crypto
    patcher = mock.patch.dict("os.environ", {"FERNET_KEY": Fernet.generate_key().decode(),
                                             "STAFF_2FA_REQUIRED": "false"})
    patcher.start()
    test_case.addCleanup(patcher.stop)
    crypto._CHECKED, crypto._FERNET = False, None
    test_case.addCleanup(lambda: setattr(crypto, "_CHECKED", False))


GROQ_OK = {"choices": [{"message": {"content": "Jibu la Groq"}}], "usage": {"total_tokens": 9}}


@override_settings(GEMINI_API_KEY="system-key", GROQ_API_KEY="q")
class JamiiBotModelChoiceTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        from django.contrib.auth.models import User
        from apps.chatbot.models import BotConfig, ChatbotClient, Conversation
        cache.clear()
        _with_fernet(self)
        self.owner = User.objects.create_user("mteja", "m@x.com", "x")
        self.boss = User.objects.create_superuser("bossbot", "bb@x.com", "x")
        cl = ChatbotClient.objects.create(user=self.owner, full_name="B", business_name="Biz", email="m@x.com")
        self.bot = BotConfig.objects.create(client=cl, bot_name="DukaBot", business_name="Duka",
                                            status="active", is_active=True)
        self.conv = Conversation.objects.create(bot=self.bot, customer_phone="255700000000")

    def _reply(self, post_side_effect):
        from apps.chatbot.ai_engine import BotAIEngine
        # apps.llm na ai_engine zinashiriki requests.post moja
        with mock.patch("requests.post", side_effect=post_side_effect) as post:
            return BotAIEngine(self.bot).get_response(self.conv, "Bei ya website ni ngapi?"), post

    def _give_key(self, key="AIzaMtejaKey123"):
        with mock.patch("requests.get", return_value=_http(200, {"models": []})):
            ok, _ = self.bot.set_gemini_key(key)
        self.assertTrue(ok)
        self.bot.refresh_from_db()

    def test_default_bot_uses_free_gemini_first(self):
        # Mmiliki alichagua Gemini ya bure (Des 2026): bot za default zinajibu kwa Gemini
        res, post = self._reply([_http(200, GEMINI_OK)])
        self.assertEqual(res["content"], "Makala safi ya Kiswahili.")
        self.assertEqual(res["model"], "gemini")
        self.assertEqual(post.call_args.kwargs["params"]["key"], "system-key")

    def test_free_gemini_limit_falls_back_to_groq_and_cools_down(self):
        from apps import llm
        res, post = self._reply([_http(429, {"error": "quota"}), _http(200, GROQ_OK)])
        self.assertEqual(res["content"], "Jibu la Groq")
        self.assertEqual(res["model"], "llama-3.3-70b-versatile")
        self.assertIsNone(llm.health())   # trafiki ya bot haiwashi onyo la /manage
        res, post = self._reply([_http(200, GROQ_OK)])   # dakika 10: Gemini hairudiwi
        self.assertEqual(post.call_count, 1)
        self.assertIn("groq.com", post.call_args.args[0])

    @override_settings(JAMIIBOT_GEMINI_API_KEY="AIzaBotKey")
    def test_dedicated_bot_gemini_key_is_preferred(self):
        res, post = self._reply([_http(200, GEMINI_OK)])
        self.assertEqual(post.call_args.kwargs["params"]["key"], "AIzaBotKey")

    def test_groq_switch_turns_gemini_off(self):
        with mock.patch.dict("os.environ", {"JAMIIBOT_AI": "groq"}):
            res, post = self._reply([_http(200, GROQ_OK)])
        self.assertEqual(res["model"], "llama-3.3-70b-versatile")

    def test_bot_with_a_chosen_groq_model_stays_on_groq(self):
        self.bot.ai_model = "openai/gpt-oss-120b"
        self.bot.save()
        res, post = self._reply([_http(200, GROQ_OK)])
        self.assertEqual(res["model"], "openai/gpt-oss-120b")
        self.assertIn("groq.com", post.call_args.args[0])

    def test_gemini_bot_uses_the_clients_own_key(self):
        self._give_key()
        self.bot.ai_model = "gemini"
        self.bot.save()
        self.bot.refresh_from_db()
        self.assertEqual(self.bot.gemini_key, "AIzaMtejaKey123")   # encrypted round-trip
        res, post = self._reply([_http(200, GEMINI_OK)])
        self.assertEqual(res["content"], "Makala safi ya Kiswahili.")
        self.assertEqual(res["model"], "gemini")
        self.assertEqual(post.call_args.kwargs["params"]["key"], "AIzaMtejaKey123")
        self.assertIn("gemini-3.8-flash:generateContent", post.call_args.args[0])

    def test_gemini_bot_without_key_never_uses_system_key(self):
        self.bot.ai_model = "gemini"
        self.bot.save()
        res, post = self._reply([_http(200, GROQ_OK)])
        self.assertEqual(res["content"], "Jibu la Groq")
        self.assertEqual(post.call_count, 1)
        self.assertIn("groq.com", post.call_args.args[0])

    def test_client_key_failure_falls_back_to_groq_without_system_warning(self):
        from apps import llm
        self._give_key()
        self.bot.ai_model = "gemini"
        self.bot.save()
        res, post = self._reply([_http(429, {"error": "quota"}), _http(200, GROQ_OK)])
        self.assertEqual(res["content"], "Jibu la Groq")
        self.assertEqual(post.call_args.kwargs["json"]["model"], "llama-3.3-70b-versatile")
        self.assertIsNone(llm.health())   # key ya mteja haiwashi onyo la /manage

    def test_bad_key_is_rejected(self):
        with mock.patch("requests.get", return_value=_http(400, {"error": "API key not valid"})):
            ok, msg = self.bot.set_gemini_key("AIzaMbaya")
        self.assertFalse(ok)
        self.bot.refresh_from_db()
        self.assertEqual(self.bot.gemini_key, "")

    def test_client_portal_ai_tab(self):
        self.client.force_login(self.owner)
        r = self.client.get("/chatbot/config/")
        self.assertContains(r, "aistudio.google.com/apikey")
        self.assertContains(r, "Create API key")
        self.assertContains(r, "JamiiTek AI (Default)")
        self.assertContains(r, "Gemini (Custom)")
        with mock.patch("requests.get", return_value=_http(200, {"models": []})):
            self.client.post("/chatbot/config/", {"section": "ai", "ai_engine": "gemini",
                                                  "gemini_api_key": " AIzaYangu999 "})
        self.bot.refresh_from_db()
        self.assertEqual(self.bot.ai_model, "gemini")
        self.assertEqual(self.bot.gemini_key, "AIzaYangu999")
        r = self.client.get("/chatbot/config/")
        self.assertNotContains(r, "AIzaYangu999")          # key haionyeshwi tena
        self.assertContains(r, "AIza")                     # ila iliyofichwa (mask)
        self.client.post("/chatbot/config/", {"section": "ai", "ai_engine": "groq", "delete_key": "on"})
        self.bot.refresh_from_db()
        self.assertEqual(self.bot.ai_model, "")
        self.assertEqual(self.bot.gemini_key, "")

    def test_manage_page_sets_bot_model(self):
        self.client.force_login(self.boss)
        url = f"/manage/chatbot/bots/{self.bot.id}/"
        self.assertContains(self.client.get(url, secure=True), "Gemini Flash")
        self.client.post(url + "action/", {"action": "set_model", "ai_model": "gemini"}, secure=True)
        self.bot.refresh_from_db()
        self.assertEqual(self.bot.ai_model, "gemini")
        self.client.post(url + "action/", {"action": "set_model", "ai_model": "evil"}, secure=True)
        self.bot.refresh_from_db()
        self.assertEqual(self.bot.ai_model, "gemini")


def _clear_caches():
    from django.core.cache import caches
    for alias in caches:
        caches[alias].clear()


class JamiiLiteAnnouncementTests(TestCase):
    def setUp(self):
        _clear_caches()

    def test_homepage_shows_announcement_and_service(self):
        from apps.models import Service
        svc = Service.objects.get(service_type__startswith="JamiiLite")   # data migration 0057
        self.assertTrue(svc.show_on_home)
        self.assertEqual(svc.icon, "network")
        r = self.client.get("/")
        self.assertContains(r, 'id="jamiilite"')
        self.assertContains(r, "Now live · JamiiLite 5G")
        self.assertContains(r, 'href="https://wifi.jamiitek.co.tz/jisajili/"')
        self.assertNotContains(r, "Notify me at launch")
        self.assertContains(r, svc.service_type)
        # data migration 0060: kadi ya huduma inapeleka kwenye kujisajili
        self.assertEqual(svc.link_label, "Start free")
        self.assertEqual(svc.link_url, "https://wifi.jamiitek.co.tz/jisajili/")
        self.assertNotIn("Coming soon", svc.summary)


class HomepageServiceArtTests(TestCase):
    def setUp(self):
        _clear_caches()
        self.addCleanup(_clear_caches)   # homepage imehifadhiwa (cache) — isivuje kwenye majaribio mengine

    def test_first_service_card_uses_its_own_art(self):
        from apps.models import Service
        Service.objects.update(show_on_home=False)
        Service.objects.create(service_type="Website Development", description="Websites", show_on_home=True, order=0)
        body = self.client.get("/").content.decode()
        self.assertIn('class="wb"', body)            # tovuti inajengwa live
        self.assertNotIn('class="orb"', body)
        Service.objects.update(show_on_home=False)
        Service.objects.create(service_type="AI WhatsApp Bot", description="JamiiBot", icon="bot",
                               show_on_home=True, order=0)
        _clear_caches()
        body = self.client.get("/").content.decode()
        self.assertNotIn('class="wb"', body)
        self.assertIn('class="svc__art"', body)       # mchoro wa huduma husika
        self.assertIn("css/jt-art", body)


OPENAI_OK = {"choices": [{"message": {"content": "Jibu la OpenAI"}}], "usage": {"total_tokens": 12}}


@override_settings(GEMINI_API_KEY="system-key", GROQ_API_KEY="q")
class JamiiBotOwnKeyProvidersTests(TestCase):
    """OpenAI, DeepSeek na Claude kwa key ya mteja + Bot Rules za mmiliki."""

    def setUp(self):
        from django.core.cache import cache
        from django.contrib.auth.models import User
        from apps.chatbot.models import BotConfig, ChatbotClient, Conversation
        cache.clear()
        _with_fernet(self)
        self.owner = User.objects.create_user("mteja2", "m2@x.com", "x")
        cl = ChatbotClient.objects.create(user=self.owner, full_name="B", business_name="Biz", email="m2@x.com")
        self.bot = BotConfig.objects.create(client=cl, bot_name="DukaBot", business_name="Duka",
                                            status="active", is_active=True)
        self.conv = Conversation.objects.create(bot=self.bot, customer_phone="255700000001")

    def _set(self, provider, key):
        with mock.patch("requests.get", return_value=_http(200, {"data": []})) as get:
            ok, _ = self.bot.set_ai_key(provider, key)
        self.assertTrue(ok)
        self.bot.ai_model = provider
        self.bot.save()
        self.bot.refresh_from_db()
        return get

    def _reply(self, post_side_effect):
        from apps.chatbot.ai_engine import BotAIEngine
        with mock.patch("requests.post", side_effect=post_side_effect) as post:
            return BotAIEngine(self.bot).get_response(self.conv, "Bei ya website ni ngapi?"), post

    def test_openai_uses_the_clients_key(self):
        get = self._set("openai", "sk-proj-mteja1")
        self.assertEqual(get.call_args.kwargs["headers"]["Authorization"], "Bearer sk-proj-mteja1")
        self.assertEqual(self.bot.ai_key("openai"), "sk-proj-mteja1")
        res, post = self._reply([_http(200, OPENAI_OK)])
        self.assertEqual(res["content"], "Jibu la OpenAI")
        self.assertEqual(res["model"], "openai")
        self.assertEqual(post.call_args.args[0], "https://api.openai.com/v1/chat/completions")
        self.assertEqual(post.call_args.kwargs["headers"]["Authorization"], "Bearer sk-proj-mteja1")
        self.assertEqual(post.call_args.kwargs["json"]["messages"][0]["role"], "system")

    def test_deepseek_failure_falls_back_to_groq(self):
        self._set("deepseek", "sk-deep1")
        res, post = self._reply([_http(402, {"error": "Insufficient Balance"}), _http(200, GROQ_OK)])
        self.assertEqual(res["content"], "Jibu la Groq")
        self.assertEqual(post.call_args_list[0].args[0], "https://api.deepseek.com/chat/completions")
        self.assertIn("groq.com", post.call_args.args[0])

    def test_bad_openai_key_is_rejected(self):
        with mock.patch("requests.get", return_value=_http(401, {"error": "invalid"})):
            ok, msg = self.bot.set_ai_key("openai", "sk-mbaya")
        self.assertFalse(ok)
        self.assertIn("rejected", msg)
        self.bot.refresh_from_db()
        self.assertEqual(self.bot.ai_key("openai"), "")

    def _claude_client(self, text="Jibu la Claude", stop="end_turn"):
        resp = mock.Mock(stop_reason=stop, content=[mock.Mock(type="text", text=text)],
                         usage=mock.Mock(input_tokens=5, output_tokens=7))
        client = mock.Mock()
        client.beta.messages.create.return_value = resp
        return client

    def test_claude_uses_the_clients_key_and_system_prompt(self):
        from apps.chatbot.models import Message
        with mock.patch("anthropic.Anthropic") as cls:
            cls.return_value.models.list.return_value = []
            ok, _ = self.bot.set_ai_key("claude", "sk-ant-mteja1")
        self.assertTrue(ok)
        self.bot.ai_model = "claude"
        self.bot.save()
        # mazungumzo yanaanza na salamu ya bot — Claude inahitaji ujumbe wa kwanza uwe wa mteja
        Message.objects.create(conversation=self.conv, role="assistant", content="Karibu!")
        client = self._claude_client()
        with mock.patch("anthropic.Anthropic", return_value=client) as cls:
            res, post = self._reply([])
        self.assertEqual(res["content"], "Jibu la Claude")
        self.assertEqual(res["model"], "claude")
        self.assertEqual(res["tokens"], 12)
        self.assertEqual(post.call_count, 0)
        self.assertEqual(cls.call_args.kwargs["api_key"], "sk-ant-mteja1")
        kw = client.beta.messages.create.call_args.kwargs
        self.assertEqual(kw["model"], "claude-opus-5-5")
        self.assertIn("DukaBot", kw["system"])
        self.assertEqual(kw["messages"][0]["role"], "user")
        self.assertNotIn("temperature", kw)
        self.assertEqual(kw["fallbacks"], "default")

    def test_claude_refusal_falls_back_to_groq(self):
        with mock.patch("anthropic.Anthropic") as cls:
            cls.return_value.models.list.return_value = []
            self.bot.set_ai_key("claude", "sk-ant-mteja1")
        self.bot.ai_model = "claude"
        self.bot.save()
        with mock.patch("anthropic.Anthropic", return_value=self._claude_client("", "refusal")):
            res, _ = self._reply([_http(200, GROQ_OK)])
        self.assertEqual(res["content"], "Jibu la Groq")

    def test_bad_claude_key_is_rejected(self):
        import anthropic
        err = anthropic.AuthenticationError("invalid x-api-key", response=mock.Mock(status_code=401, headers={}),
                                            body=None)
        with mock.patch("anthropic.Anthropic") as cls:
            cls.return_value.models.list.side_effect = err
            ok, msg = self.bot.set_ai_key("claude", "sk-ant-mbaya")
        self.assertFalse(ok)
        self.assertIn("sk-ant-", msg)

    def test_owner_rules_lead_the_prompt_and_lower_temperature(self):
        from apps.chatbot.ai_engine import BotAIEngine
        self.bot.ai_temperature = 0.9
        self.bot.custom_rules = "- Salimia kwa 'Karibu Duka Letu!'\n- Jibu kwa sentensi 2 tu."
        self.bot.save()
        prompt = self.bot.build_system_prompt()
        self.assertTrue(prompt.startswith("SHERIA ZA MMILIKI"))
        self.assertIn("Karibu Duka Letu!", prompt)
        self.assertIn("SHERIA ZA MMILIKI NDIZO ZINASHINDA", prompt)
        self.assertTrue(prompt.rstrip().endswith("Zinashinda kila kitu kingine."))
        self.assertEqual(BotAIEngine(self.bot).temperature, 0.3)
        with mock.patch.dict("os.environ", {"JAMIIBOT_AI": "groq"}):
            res, post = self._reply([_http(200, GROQ_OK)])
        self.assertEqual(post.call_args.kwargs["json"]["temperature"], 0.3)

    def test_no_rules_keeps_prompt_unchanged(self):
        from apps.chatbot.ai_engine import BotAIEngine
        prompt = self.bot.build_system_prompt()
        self.assertTrue(prompt.startswith("Wewe ni DukaBot"))
        self.assertNotIn("SHERIA ZA MMILIKI", prompt)
        self.assertEqual(BotAIEngine(self.bot).temperature, 0.7)

    def test_knowledge_page_saves_rules(self):
        self.client.force_login(self.owner)
        r = self.client.get("/chatbot/knowledge/")
        self.assertContains(r, "Bot Rules")
        self.assertContains(r, "What DukaBot didn")
        r = self.client.post("/chatbot/knowledge/", {"action": "save_rules",
                                                     "custom_rules": " Never offer discounts.\r\n"})
        self.assertRedirects(r, "/chatbot/knowledge/#rules", fetch_redirect_response=False)
        self.bot.refresh_from_db()
        self.assertEqual(self.bot.custom_rules, "Never offer discounts.")
        self.client.post("/chatbot/knowledge/", {"action": "save_rules", "custom_rules": "x" * 9000})
        self.bot.refresh_from_db()
        self.assertEqual(self.bot.custom_rules, "Never offer discounts.")   # ndefu mno — haikuhifadhiwa
        self.assertContains(self.client.get("/chatbot/knowledge/"), "Never offer discounts.")

    def test_portal_ai_tab_offers_each_provider(self):
        self.client.force_login(self.owner)
        r = self.client.get("/chatbot/config/")
        for text in ("platform.openai.com/api-keys", "platform.deepseek.com/api_keys",
                     "console.anthropic.com/settings/keys", "OpenAI (Custom)", "DeepSeek (Custom)",
                     "Claude (Custom)"):
            self.assertContains(r, text)
        with mock.patch("requests.get", return_value=_http(200, {"data": []})):
            self.client.post("/chatbot/config/", {"section": "ai", "ai_engine": "deepseek",
                                                  "deepseek_api_key": "sk-deepYangu1"})
        self.bot.refresh_from_db()
        self.assertEqual(self.bot.ai_model, "deepseek")
        self.assertEqual(self.bot.ai_key("deepseek"), "sk-deepYangu1")
        r = self.client.get("/chatbot/config/")
        self.assertNotContains(r, "sk-deepYangu1")
        self.assertContains(r, "✓ in use")
        # key mbaya: AI haibadiliki
        with mock.patch("requests.get", return_value=_http(401, {})):
            self.client.post("/chatbot/config/", {"section": "ai", "ai_engine": "openai",
                                                  "openai_api_key": "sk-mbaya"})
        self.bot.refresh_from_db()
        self.assertEqual(self.bot.ai_model, "deepseek")
        self.client.post("/chatbot/config/", {"section": "ai", "ai_engine": "groq", "delete_deepseek": "on"})
        self.bot.refresh_from_db()
        self.assertEqual(self.bot.ai_model, "")
        self.assertEqual(self.bot.ai_key("deepseek"), "")


@override_settings(GEMINI_API_KEY="g", GROQ_API_KEY="q")
class GeminiThreeThinkingTests(TestCase):
    """Gemini 3+ haikubali thinkingBudget 0 (HTTP 400) — tunatuma thinkingLevel."""

    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def test_default_model_is_current(self):
        self.assertEqual(llm.flash_model(), "gemini-3.8-flash")

    def test_thinking_config_per_model(self):
        self.assertEqual(llm.thinking_config("gemini-2.5-flash"), {"thinkingBudget": 0})
        self.assertIsNone(llm.thinking_config("gemini-2.5-pro"))
        self.assertEqual(llm.thinking_config("gemini-3.8-flash"), {"thinkingLevel": "low"})
        self.assertEqual(llm.thinking_config("gemini-3.5-flash-lite"), {"thinkingLevel": "minimal"})
        self.assertEqual(llm.thinking_config("gemini-3.1-pro-preview"), {"thinkingLevel": "low"})

    def test_request_for_gemini_three_has_no_thinking_budget(self):
        with mock.patch("apps.llm.requests.post", return_value=_http(200, GEMINI_OK)) as post:
            llm.gemini_chat(MSGS, max_tokens=500)
        config = post.call_args.kwargs["json"]["generationConfig"]
        self.assertEqual(config["thinkingConfig"], {"thinkingLevel": "low"})
        self.assertEqual(config["maxOutputTokens"], 1524)

    def test_400_retries_without_thinking_config(self):
        bad = _http(400, {"error": {"code": 400, "message": "Request contains an invalid argument."}})
        with mock.patch("apps.llm.requests.post", side_effect=[bad, _http(200, GEMINI_OK)]) as post:
            text, _ = llm.gemini_chat(MSGS)
        self.assertEqual(text, "Makala safi ya Kiswahili.")
        self.assertNotIn("thinkingConfig", post.call_args.kwargs["json"]["generationConfig"])

    @override_settings(GEMINI_MODEL="gemini-2.5-flash")
    def test_old_model_404_then_lite_works_and_is_remembered(self):
        """Hali halisi ya Render (Des 14-15): 2.5 -> 404, Google inapendekeza 3.5 Flash-Lite."""
        gone = _http(404, {"error": {"message": "This model models/gemini-2.5-flash is no longer available "
                                                "to new users. Please use models/gemini-3.5-flash-lite."}})
        with mock.patch("apps.llm.requests.post", side_effect=[gone, _http(200, GEMINI_OK)]) as post, \
             mock.patch("apps.llm.requests.get", return_value=_http(200, {"models": []})):
            text, _ = llm.gemini_chat(MSGS)
        self.assertEqual(text, "Makala safi ya Kiswahili.")
        sent = post.call_args.kwargs["json"]["generationConfig"]["thinkingConfig"]
        self.assertEqual(sent, {"thinkingLevel": "minimal"})
        self.assertEqual(llm.resolved_model("gemini-2.5-flash"), "gemini-3.5-flash-lite")
