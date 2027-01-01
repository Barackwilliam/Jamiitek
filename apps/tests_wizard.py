"""Wizard ya JamiiBot (/chatbot/setup/): muonekano mpya + kasi (Des 16 2026).

William: "ifunguke chini ya 0.4 second". Safari ya Tanzania -> Oregon pekee ni ~0.45s,
kwa hiyo kila swali la Supabase (~0.2s) lilikuwa linaongeza muda unaoonekana.
Sasa GET haigusi database (hali iko RAM, wizard_state) na hatua zinabadilika
kwa JavaScript bila kupakia ukurasa upya.
"""
import json

from django.contrib.auth.models import User
from django.core.cache import caches
from django.test import TestCase

from apps.chatbot import wizard_state
from apps.chatbot.models import BotConfig, BotService, ChatbotClient

FETCH = {'HTTP_X_JT_WIZARD': '1'}


class WizardSpeedAndDesignTest(TestCase):
    def setUp(self):
        caches['fast'].clear()
        self.user = User.objects.create_user('juma_w', 'jw@example.com', 'Sahihi-Kabisa-2026')
        self.cb = ChatbotClient.objects.create(user=self.user, full_name='Juma', business_name='Duka', email='jw@example.com')
        self.client.force_login(self.user)

    def _bot(self, **kw):
        data = dict(client=self.cb, bot_name='Amina', business_name='Duka la Juma', description='Tunauza saruji.')
        data.update(kw)
        return BotConfig.objects.create(**data)

    def _step1(self, **kw):
        data = {'action': 'save_step1', 'bot_name': 'Amina', 'business_name': 'Duka la Juma',
                'description': 'Tunauza saruji na nondo Kariakoo.', 'whatsapp_number': '+255 712 345 678',
                'language': 'sw+en', 'tone': 'friendly'}
        data.update(kw)
        return self.client.post('/chatbot/setup/?step=1', data, **FETCH)

    # ── Kasi ──
    def test_warm_get_makes_no_database_queries(self):
        bot = self._bot()
        BotService.objects.create(bot=bot, name='Saruji', description='50kg', price='18,000')
        self.client.get('/chatbot/setup/?step=2')          # inajaza RAM
        for step in (1, 2, 3):
            with self.assertNumQueries(0):
                r = self.client.get(f'/chatbot/setup/?step={step}&edit=1')
            self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Saruji')

    def test_primed_after_register_makes_no_queries(self):
        wizard_state.prime(self.user, self.cb.pk)
        caches['fast'].delete(__import__('apps.speed', fromlist=['user_key']).user_key(self.user.pk))
        wizard_state.prime(self.user, self.cb.pk)
        with self.assertNumQueries(0):
            r = self.client.get('/chatbot/setup/')
        self.assertContains(r, 'Tell us about your business')

    def test_cache_follows_changes_made_elsewhere(self):
        bot = self._bot()
        self.client.get('/chatbot/setup/?step=2&edit=1')
        BotService.objects.create(bot=bot, name='Nondo 12mm', description='kipande', price='24,500')
        self.assertContains(self.client.get('/chatbot/setup/?step=2&edit=1'), 'Nondo 12mm')
        bot.business_name = 'Duka Jipya'
        bot.save()
        self.assertContains(self.client.get('/chatbot/setup/?step=1&edit=1'), 'Duka Jipya')

    def test_page_is_self_contained(self):
        r = self.client.get('/chatbot/setup/')
        html = r.content.decode()
        self.assertNotIn('rel="stylesheet"', html)           # CSS yote iko ndani
        self.assertNotIn('<script src=', html)
        self.assertIn('font-display:swap', html)
        self.assertIn('no-store', r.get('Cache-Control', ''))  # never_cache: token ya CSRF haiwi ya zamani
        for text in ('Step 1 of 3', 'What do you sell?', 'Launch my bot', 'data-jt-wait="Saving'):
            self.assertIn(text, html)

    # ── Hatua kwa fetch (JSON) ──
    def test_step1_by_fetch_saves_and_answers_json(self):
        r = self._step1()
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()['ok'])
        bot = BotConfig.objects.get(client=self.cb)
        self.assertEqual((bot.bot_name, bot.whatsapp_number), ('Amina', '+255 712 345 678'))

    def test_step1_errors_come_back_per_field(self):
        r = self._step1(bot_name='', description='', whatsapp_number='12')
        self.assertEqual(r.status_code, 400)
        errors = r.json()['errors']
        self.assertEqual(set(errors), {'bot_name', 'description', 'whatsapp_number'})
        self.assertFalse(BotConfig.objects.exists())

    def test_add_and_delete_service_by_fetch(self):
        self._step1()
        r = self.client.post('/chatbot/setup/?step=2', {'action': 'add_service', 'service_name': 'Saruji Twiga',
                                                        'service_desc': 'Mfuko wa 50kg', 'service_price': 'TZS 18,000'}, **FETCH)
        svc = r.json()['service']
        self.assertEqual((svc['name'], svc['price']), ('Saruji Twiga', 'TZS 18,000'))
        r = self.client.post('/chatbot/setup/?step=2', {'action': 'delete_service', 'service_id': svc['id']}, **FETCH)
        self.assertTrue(r.json()['ok'])
        self.assertFalse(BotService.objects.exists())

    def test_service_needs_name_and_detail(self):
        self._step1()
        r = self.client.post('/chatbot/setup/?step=2', {'action': 'add_service', 'service_name': '', 'service_desc': ''}, **FETCH)
        self.assertEqual(r.status_code, 400)
        self.assertEqual(set(r.json()['errors']), {'service_name', 'service_desc'})

    # ── Bila JavaScript bado inafanya kazi ──
    def test_without_js_forms_still_redirect(self):
        r = self.client.post('/chatbot/setup/', {'action': 'save_step1', 'bot_name': 'Amina', 'business_name': 'Duka',
                                                 'description': 'Saruji', 'language': 'sw', 'tone': 'casual'})
        self.assertEqual(r.status_code, 302)
        self.assertIn('step=2', r['Location'])
        r = self.client.post('/chatbot/setup/', {'action': 'save_step1', 'bot_name': '', 'business_name': 'Duka', 'description': ''})
        self.assertEqual(r.status_code, 400)
        self.assertContains(r, 'Give your bot a name.', status_code=400)
        self.assertContains(r, 'field bad', status_code=400)

    def test_steps_two_and_three_need_a_bot_first(self):
        r = self.client.get('/chatbot/setup/?step=3')
        self.assertContains(r, 'data-step="1"')

    def test_dashboard_sends_new_user_to_setup(self):
        r = self.client.get('/chatbot/dashboard/')
        self.assertEqual(r.status_code, 302)
        self.assertIn('/chatbot/setup/', r['Location'])

    def test_other_users_service_cannot_be_deleted(self):
        other = User.objects.create_user('mwingine', 'm@example.com', 'Sahihi-Kabisa-2026')
        ocb = ChatbotClient.objects.create(user=other, full_name='M', business_name='X', email='m@example.com')
        obot = BotConfig.objects.create(client=ocb, bot_name='B', business_name='X', description='d')
        svc = BotService.objects.create(bot=obot, name='Siri', description='d')
        self._step1()
        self.client.post('/chatbot/setup/?step=2', {'action': 'delete_service', 'service_id': svc.id}, **FETCH)
        self.assertTrue(BotService.objects.filter(pk=svc.pk).exists())


class DeployStartsOnFreeTest(TestCase):
    """Hakuna majaribio ya siku 7 (mmiliki, Des 17 2026): mteja mpya anaanza Bure moja kwa moja."""

    def setUp(self):
        caches['fast'].clear()
        self.user = User.objects.create_user('neema_w', 'nw@example.com', 'Sahihi-Kabisa-2026')
        self.cb = ChatbotClient.objects.create(user=self.user, full_name='Neema', business_name='Saluni', email='nw@example.com')
        self.bot = BotConfig.objects.create(client=self.cb, bot_name='Neema', business_name='Saluni', description='Tunasuka.')
        self.client.force_login(self.user)

    def test_deploy_creates_free_subscription_even_if_paid_plan_posted(self):
        from apps.chatbot.models import BotSubscription, SubscriptionPlan
        pro = SubscriptionPlan.objects.get(slug='pro')
        r = self.client.post('/chatbot/setup/', {'action': 'deploy', 'plan_id': pro.id})
        sub = BotSubscription.objects.get(bot=self.bot)
        self.assertEqual(sub.plan.slug, 'free')
        self.assertEqual(sub.status, 'active')
        self.assertIsNone(sub.trial_ends)
        self.assertIsNotNone(sub.usage_period_start)
        # Bure haina WhatsApp: mteja anapelekwa kuweka bot kwenye website
        self.assertRedirects(r, '/chatbot/website/', fetch_redirect_response=False)

    def test_signup_pages_say_free_not_trial(self):
        self.client.logout()
        for url in ('/chatbot/register/', '/chatbot/login/', '/bot/'):
            html = self.client.get(url).content.decode()
            self.assertNotIn('7 days', html, url)
            self.assertNotIn('7-day', html, url)


class WizardFollowsDashboardLookTest(TestCase):
    """William (Des 22): "Setup wizard uliisahau kabisa" — ifuate muundo, mandhari na lugha ya dashibodi."""

    def setUp(self):
        caches['fast'].clear()
        self.user = User.objects.create_user('juma_l', 'jl@example.com', 'Sahihi-Kabisa-2026')
        self.cb = ChatbotClient.objects.create(user=self.user, full_name='Juma', business_name='Duka',
                                               email='jl@example.com', ui_language='sw')
        self.client.force_login(self.user)

    def test_uses_chosen_design_and_theme(self):
        self.client.cookies['jb_look'] = 'bold.ivory'
        r = self.client.get('/chatbot/setup/')
        self.assertContains(r, 'data-skin="ivory" data-design="bold"')
        html = r.content.decode()
        self.assertIn('html[data-skin=ivory]{', html)      # vigezo vile vile vya dashibodi
        self.assertIn('id="jbLook"', html)                  # kitufe cha Look
        self.assertIn('data-jb-look', html)
        self.assertNotIn('fas fa-', html)                   # hakuna Font Awesome ya kusubiri

    def test_swahili_owner_sees_swahili_without_extra_queries(self):
        wizard_state.prime(self.user, self.cb.pk, 'sw')
        with self.assertNumQueries(0):
            r = self.client.get('/chatbot/setup/')
        self.assertContains(r, 'Tueleze kuhusu biashara yako')
        self.assertContains(r, 'lang="sw"')
        self.client.get('/chatbot/lang/en/')
        r = self.client.get('/chatbot/setup/')
        self.assertContains(r, 'Tell us about your business')

    def test_errors_come_back_in_swahili(self):
        r = self.client.post('/chatbot/setup/?step=1', {'action': 'save_step1', 'bot_name': '',
                             'business_name': 'Duka', 'description': 'x'}, **FETCH)
        self.assertEqual(r.json()['errors']['bot_name'], 'Ipe bot yako jina.')

    def test_dashboard_look_picker_still_works(self):
        BotConfig.objects.create(client=self.cb, bot_name='A', business_name='B', description='C', status='active')
        html = self.client.get('/chatbot/website/').content.decode()
        self.assertEqual(html.count('id="jbLook"'), 1)
        self.assertIn("document.cookie='jb_look='", html)


class BoldFillsScreenTest(TestCase):
    """William (Des 22): muundo wa Bold haukujaa skrini nzima kwenye dashibodi ya JamiiBot."""

    def test_bold_main_area_has_no_width_cap(self):
        user = User.objects.create_user('juma_b', 'jb@example.com', 'Sahihi-Kabisa-2026')
        cb = ChatbotClient.objects.create(user=user, full_name='Juma', business_name='Duka', email='jb@example.com')
        BotConfig.objects.create(client=cb, bot_name='A', business_name='B', description='C', status='active')
        self.client.force_login(user)
        self.client.cookies['jb_look'] = 'bold.royal'
        html = self.client.get('/chatbot/website/').content.decode()
        self.assertIn('html[data-design=bold] .jt-main{max-width:none}', html)
        self.assertIn('data-design="bold"', html)

    def test_bold_has_no_side_gap_on_phones(self):
        # html[data-design=bold]{--sbw:108px} ni mahususi kuliko html{...}; simu lazima ishinde zote
        user = User.objects.create_user('juma_p', 'jp@example.com', 'Sahihi-Kabisa-2026')
        cb = ChatbotClient.objects.create(user=user, full_name='Juma', business_name='Duka', email='jp@example.com')
        BotConfig.objects.create(client=cb, bot_name='A', business_name='B', description='C', status='active')
        self.client.force_login(user)
        self.client.cookies['jb_look'] = 'bold.royal'
        html = self.client.get('/chatbot/website/').content.decode()
        self.assertIn('html,html[data-design]{--sbw:0px; --top:58px}', html)


class OneQuestionAtATimeTest(TestCase):
    """William (Jan 1 2027) alichagua muundo "B · Swali moja kwa wakati" kwa fomu ya kusanidi."""

    def setUp(self):
        caches['fast'].clear()
        self.user = User.objects.create_user('juma_q', 'jq@example.com', 'Sahihi-Kabisa-2026')
        self.cb = ChatbotClient.objects.create(user=self.user, full_name='Juma', business_name='Duka',
                                               email='jq@example.com', ui_language='sw')
        self.client.force_login(self.user)

    def test_step1_has_six_questions_with_every_field(self):
        html = self.client.get('/chatbot/setup/').content.decode()
        for n in range(6):
            self.assertIn(f'data-q="{n}"', html)
        self.assertNotIn('data-q="6"', html)
        for name in ('business_name', 'bot_name', 'description', 'whatsapp_number', 'language', 'tone'):
            self.assertIn(f'name="{name}"', html)
        # Lugha na mtindo ni kadi zenye mfano wa jibu la bot
        self.assertIn('class="card"', html)
        self.assertIn('Shikamoo. Tafadhali eleza', html)
        # Bila JS maswali yote yanaonekana; JS ndiyo inaficha yasiyo ya sasa
        self.assertIn("html.js #f1 .q:not(.on){display:none}", html)

    def test_new_words_are_in_swahili(self):
        html = self.client.get('/chatbot/setup/').content.decode()
        for text in ('Biashara yako inaitwaje?', 'Bot yako iitwe nani?', 'Bot ijibu kwa lugha gani?',
                     'Iongee kwa mtindo gani?', 'Au anza na mfano', 'Ruka'):
            self.assertIn(text, html)

    def test_server_error_opens_on_the_question_with_the_error(self):
        r = self.client.post('/chatbot/setup/', {'action': 'save_step1', 'bot_name': 'Amina', 'business_name': 'Duka',
                                                 'description': 'Saruji', 'whatsapp_number': '12'})
        self.assertEqual(r.status_code, 400)
        self.assertContains(r, 'class="q field bad" data-q="3"', status_code=400)
        self.assertContains(r, 'value="Amina"', status_code=400)

    def test_launch_summary_names_language_and_tone(self):
        BotConfig.objects.create(client=self.cb, bot_name='Amina', business_name='Duka la Juma',
                                 description='Saruji', language='en', tone='formal')
        html = self.client.get('/chatbot/setup/?step=3').content.decode()
        self.assertIn('Kiingereza · Rasmi sana', html)
        self.assertIn('data-go="1" data-q="4"', html)
