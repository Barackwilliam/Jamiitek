"""Vifurushi vipya vya JamiiBot (Bure / 1,000 / 5,000 / 10,000) na nyongeza zake.

Kikomo cha jumbe, kufunga vipengele, top-up, mwaka, rufaa, miadi, bot 3,
wahudumu, lugha EN/SW na bei za dola kwa wateja wa nje (Pesapal).
Hakuna malipo halisi: PesapalClient inaigizwa.
"""
from datetime import date, timedelta
from decimal import Decimal
from unittest import mock

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone


class Rec:
    """Handler ya majaribio: inarekodi kila kinachotumwa (kama BaileysHandler)."""

    def __init__(self):
        self.sent, self.paused = [], False

    def send_text(self, to, message, jid=None):
        self.sent.append((to, message))
        return {'success': True}

    def send_image(self, to, url, caption='', jid=None):
        return self.send_text(to, caption)

    def mark_as_read(self, message_id):
        return {'success': True}

    def send_interactive_list(self, to, header, body, button_text, sections):
        return self.send_text(to, header)


CUSTOMER, OWNER = '255700000009', '255754111999'


class Base(TestCase):
    plan_slug = 'pro'
    currency = 'TZS'

    def setUp(self):
        from apps.chatbot.models import BotConfig, BotSubscription, ChatbotClient, SubscriptionPlan
        cache.clear()
        # Kazi za ratiba (thread ya nyuma) zisianze kwa sababu cache imesafishwa
        for name in ('_maybe_run_daily', '_maybe_run_periodic'):
            p = mock.patch(f'apps.daily_tasks.DailyTasksMiddleware.{name}')
            p.start()
            self.addCleanup(p.stop)
        self.plan = SubscriptionPlan.objects.get(slug=self.plan_slug)
        self.user = User.objects.create_user('mwenye', 'mw@x.com', 'Sahihi-Kabisa-2026')
        self.cl = ChatbotClient.objects.create(
            user=self.user, full_name='Mwenye Biashara', business_name='Biashara Yetu',
            email='mw@x.com', currency=self.currency,
            country='Tanzania' if self.currency == 'TZS' else 'Kenya')
        self.bot = BotConfig.objects.create(
            client=self.cl, bot_name='MsaidiziBot', business_name='Biashara Yetu', description='Duka',
            status='active', is_active=True, owner_whatsapp=OWNER, collect_name=False)
        self.sub = BotSubscription.objects.create(
            bot=self.bot, plan=self.plan, status='active', end_date=date.today() + timedelta(days=20))
        # Kipindi cha mwezi huu tayari kimeanza (vinginevyo hesabu inarudishwa sifuri)
        self.sub.usage_period_start = self.sub._period_start()
        self.sub.save(update_fields=['usage_period_start'])
        # Mteja ameshasalimiwa — majaribio yanaanza kwenye mazungumzo yenyewe
        from apps.chatbot.models import Conversation
        Conversation.objects.create(bot=self.bot, customer_phone=CUSTOMER, metadata={'state': 'chat'})
        ai = mock.patch('apps.chatbot.views.BotAIEngine')
        engine = ai.start()
        engine.return_value.get_response.return_value = {
            'content': 'Jibu la AI', 'success': True, 'tokens': 5, 'model': 'x', 'latency_ms': 1}
        self.addCleanup(ai.stop)
        self.notices = []
        owner = mock.patch('apps.chatbot.plans._notify_owner',
                           side_effect=lambda bot, kind, old='': self.notices.append(kind))
        owner.start()
        self.addCleanup(owner.stop)
        self.n = 0

    def say(self, text, channel=None):
        from apps.chatbot.views import _process_message
        self.n += 1
        wa = Rec()
        data = {'from': CUSTOMER, 'text': text, 'message_id': f'm{self.n}',
                'jid': f'{CUSTOMER}@s.whatsapp.net', 'msg_type': 'text'}
        if channel:
            data['channel'] = channel
        _process_message(self.bot, data, handler=wa)
        return wa

    def to_customer(self, wa):
        return [m for to, m in wa.sent if to == CUSTOMER]


class MessageLimitTest(Base):
    plan_slug = 'basic'

    def test_limit_stops_ai_then_bonus_messages_continue(self):
        self.sub.messages_used = self.plan.msg_limit
        self.sub.save()
        wa = self.say('bei?')
        self.assertFalse(any('Jibu la AI' in m for m in self.to_customer(wa)))
        self.assertTrue(wa.paused)

        self.sub.bonus_messages = 2
        self.sub.save()
        wa = self.say('bei tena?')
        self.assertIn('Jibu la AI', self.to_customer(wa))
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.bonus_messages, 1)            # ya ziada imetumika
        self.assertEqual(self.sub.messages_used, self.plan.msg_limit)

    def test_expired_paid_plan_drops_to_free_and_keeps_replying_on_web(self):
        self.sub.end_date = date.today() - timedelta(days=1)
        self.sub.save()
        wa = self.say('habari', channel='web')
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.plan.slug, 'free')
        self.assertIn('downgraded', self.notices)
        self.assertIn('Jibu la AI', self.to_customer(wa))


class FreePlanWhatsAppTest(Base):
    plan_slug = 'free'

    def test_free_plan_is_silent_on_whatsapp_and_tells_owner(self):
        wa = self.say('habari')
        self.assertEqual(self.to_customer(wa), [])
        self.assertIn('whatsapp', self.notices)

    def test_free_plan_replies_on_website_chat(self):
        wa = self.say('habari', channel='web')
        self.assertIn('Jibu la AI', self.to_customer(wa))


class GatesTest(Base):
    plan_slug = 'free'

    def test_locked_page_and_json_403(self):
        self.client.force_login(self.user)
        r = self.client.get('/chatbot/tickets/')
        self.assertContains(r, 'Starter')
        self.assertContains(r, 'TZS 1,000')
        r = self.client.post('/chatbot/tickets/', {})
        self.assertEqual(r.status_code, 403)

    def test_locked_page_shows_dollars_for_foreign_client(self):
        self.cl.currency = 'USD'
        self.cl.save()
        self.client.force_login(self.user)
        r = self.client.get('/chatbot/tickets/')
        self.assertContains(r, '$2')

    def test_feature_tiers(self):
        from apps.chatbot import plans
        self.assertFalse(plans.has(self.bot, 'hide_branding'))
        for slug, yes, no in (('mwanzo', 'tickets', 'whatsapp'), ('basic', 'whatsapp', 'deals'),
                              ('pro', 'appointments', None)):
            self.sub.plan = type(self.plan).objects.get(slug=slug)
            self.sub.save()
            self.assertTrue(plans.has(self.bot, yes), slug)
            if no:
                self.assertFalse(plans.has(self.bot, no), slug)


class BillingTest(Base):
    plan_slug = 'basic'

    def test_annual_is_pay_ten_get_twelve(self):
        from apps.chatbot.billing import clean_months, price_for
        self.assertEqual(price_for(self.plan, 12), 50000)
        self.assertEqual(price_for(self.plan, 12, 'USD'), 50)
        self.assertEqual(price_for(self.plan, 1, 'USD'), 5)
        self.assertEqual(clean_months('3', 'USD'), 1)           # dola: mwezi 1 au 12 tu
        self.assertEqual(clean_months('12', 'USD'), 12)
        self.assertEqual(clean_months('6'), 6)

    def test_topup_prices(self):
        from apps.chatbot.billing import topup_messages, topup_price
        self.assertEqual(topup_price(500), 500)
        self.assertEqual(topup_price(500, 'USD'), 1)
        self.assertIsNone(topup_price(777))
        self.assertEqual(topup_messages(Decimal('2.00'), 'USD'), 1000)
        self.assertEqual(topup_messages(2000), 2000)

    def test_manual_topup_then_staff_verifies(self):
        from apps.chatbot.billing import verify_payment
        from apps.chatbot.models import SubscriptionPayment
        self.client.force_login(self.user)
        self.client.post('/chatbot/billing/', {'kind': 'topup', 'pack': '1000', 'amount': '1,000',
                                               'transaction_ref': 'TOP123', 'payment_method': 'M-Pesa'})
        pay = SubscriptionPayment.objects.get(transaction_ref='TOP123')
        self.assertEqual((pay.kind, pay.messages, pay.currency), ('topup', 1000, 'TZS'))
        verify_payment(pay)
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.bonus_messages, 1000)

    def test_billing_page_in_shillings(self):
        self.client.force_login(self.user)
        r = self.client.get('/chatbot/billing/')
        self.assertContains(r, 'TZS / ')
        self.assertContains(r, 'name="transaction_ref"')       # M-Pesa / benki ipo

    def test_usd_client_cannot_submit_manual_payment(self):
        from apps.chatbot.models import SubscriptionPayment
        self.cl.currency = 'USD'
        self.cl.save()
        self.client.force_login(self.user)
        self.client.post('/chatbot/billing/', {'plan_id': self.plan.pk, 'amount': '5',
                                               'transaction_ref': 'X1', 'months': '1'})
        self.assertFalse(SubscriptionPayment.objects.exists())


@override_settings(PESAPAL_ENABLED=True)
class DollarBillingTest(Base):
    plan_slug = 'basic'
    currency = 'USD'

    def pesapal(self):
        p = mock.patch('apps.pesapal_views.PesapalClient')
        cls = p.start()
        self.addCleanup(p.stop)
        inst = cls.return_value
        inst.configured = True
        inst.get_ipn_id.return_value = 'ipn-1'
        inst.submit_order.return_value = {'order_tracking_id': 'trk-1',
                                          'redirect_url': 'https://pay.example/1'}
        return inst

    def test_billing_page_in_dollars_card_only(self):
        self.client.force_login(self.user)
        r = self.client.get('/chatbot/billing/')
        self.assertContains(r, 'USD / ')
        self.assertContains(r, '$10')
        self.assertNotContains(r, 'name="transaction_ref"')    # hakuna fomu ya M-Pesa
        self.assertNotContains(r, 'value="3"')                 # dola: mwezi 1 au 12

    def test_plan_payment_goes_to_pesapal_in_usd(self):
        from apps.pesapal_models import PesapalTransaction
        inst = self.pesapal()
        pro = type(self.plan).objects.get(slug='pro')
        self.client.force_login(self.user)
        r = self.client.post('/pay/subscription/', {'plan_id': pro.pk, 'months': '12'})
        self.assertEqual(r.status_code, 302)
        tx = PesapalTransaction.objects.get()
        self.assertEqual((tx.currency, tx.amount, tx.months, tx.plan_id), ('USD', Decimal('100'), 12, pro.pk))
        self.assertEqual(inst.submit_order.call_args.kwargs['currency'], 'USD')

    def test_free_plan_cannot_be_paid(self):
        from apps.pesapal_models import PesapalTransaction
        self.pesapal()
        free = type(self.plan).objects.get(slug='free')
        self.client.force_login(self.user)
        self.client.post('/pay/subscription/', {'plan_id': free.pk, 'months': '1'})
        self.assertFalse(PesapalTransaction.objects.exists())

    def test_topup_via_pesapal_and_fulfil(self):
        from apps.pesapal_fulfill import fulfill
        from apps.pesapal_models import PesapalTransaction
        self.pesapal()
        self.client.force_login(self.user)
        self.client.post('/pay/subscription/', {'kind': 'topup', 'pack': '2000'})
        tx = PesapalTransaction.objects.get()
        self.assertEqual((tx.purpose, tx.currency, tx.amount), ('chatbot_topup', 'USD', Decimal('4')))
        tx.status, tx.confirmation_code = 'completed', 'CONF1'
        tx.save()
        fulfill(tx)
        fulfill(PesapalTransaction.objects.get(pk=tx.pk))          # mara ya pili: hakuna mara mbili
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.bonus_messages, 2000)
        pay = self.sub.payments.get()
        self.assertEqual((pay.kind, pay.currency, pay.status), ('topup', 'USD', 'verified'))


class WidgetBrandingTest(Base):
    plan_slug = 'free'

    def test_branding_only_hidden_on_paid_plan(self):
        from apps.chatbot import plans
        self.assertFalse(plans.has(self.bot, 'hide_branding'))
        self.sub.plan = type(self.plan).objects.get(slug='mwanzo')
        self.sub.save()
        self.assertTrue(plans.has(self.bot, 'hide_branding'))


class ReferralTest(Base):
    plan_slug = 'free'

    def test_friend_bonus_when_friend_bot_goes_live(self):
        from apps.chatbot import referrals
        from apps.chatbot.models import BotConfig, BotSubscription, ChatbotClient
        code = self.cl.referral_code
        u2 = User.objects.create_user('rafiki', 'r@x.com', 'Sahihi-Kabisa-2026')
        friend = ChatbotClient.objects.create(user=u2, full_name='Rafiki', business_name='B2',
                                              email='r@x.com', referred_by=self.cl)
        b2 = BotConfig.objects.create(client=friend, bot_name='B2', business_name='B2', description='x',
                                      status='active', is_active=True)
        s2 = BotSubscription.objects.create(bot=b2, plan=self.plan, status='active')
        referrals.reward(friend)
        referrals.reward(friend)                                   # mara moja tu
        self.sub.refresh_from_db()
        s2.refresh_from_db()
        self.assertTrue(code)
        self.assertEqual(self.sub.bonus_messages, 100)
        self.assertEqual(s2.bonus_messages, 100)


class AppointmentTest(Base):
    plan_slug = 'pro'

    def setUp(self):
        super().setUp()
        self.bot.booking_enabled = True
        self.bot.booking_settings = {'services': ['Kunyoa', 'Kusuka'], 'days': list(range(7)),
                                     'start': '08:00', 'end': '20:00', 'slot': 60}
        self.bot.save()
        self.send = mock.patch('apps.chatbot.appointments._notify_owner')
        self.send.start()
        self.addCleanup(self.send.stop)

    def test_booking_flow_without_ai_and_reminder(self):
        from apps.chatbot import appointments
        from apps.chatbot.models import Appointment
        wa = self.say('nataka miadi')
        self.assertIn('Kunyoa', self.to_customer(wa)[-1])
        self.say('1')                       # huduma
        self.say('2')                       # siku (kesho)
        self.say('1')                       # saa ya kwanza iliyo wazi
        self.say('Asha')                    # jina
        wa = self.say('1')                  # thibitisha
        appt = Appointment.objects.get()
        self.assertEqual((appt.customer_name, appt.service, appt.status), ('Asha', 'Kunyoa', 'booked'))
        self.assertFalse(any('Jibu la AI' in m for m in self.to_customer(wa)))

        # Kumbusho: ndani ya saa 24 kabla, mara moja tu
        conv = self.bot.conversations.get(customer_phone=CUSTOMER)
        conv.metadata = {**(conv.metadata or {}), 'jid': f'{CUSTOMER}@s.whatsapp.net'}
        conv.save()
        Appointment.objects.filter(pk=appt.pk).update(created_at=timezone.now() - timedelta(days=2))
        sent = []
        with mock.patch('apps.chatbot.bridge.BaileysHandler') as h:
            h.return_value.send_text.side_effect = lambda *a, **k: sent.append(a) or {'success': True}
            # Saa ya kwanza ni 08:00 kesho; kumbusho linatumwa mchana wa leo (si usiku)
            n1 = appointments.send_reminders(appt.starts_at - timedelta(hours=19))
            n2 = appointments.send_reminders(appt.starts_at - timedelta(hours=18))
        self.assertEqual((n1, n2), (1, 0))

    def test_slot_cannot_be_double_booked(self):
        from apps.chatbot import appointments
        from apps.chatbot.models import Appointment
        tomorrow = (timezone.localtime() + timedelta(days=1)).date()
        slots = appointments.open_slots(self.bot, tomorrow, timezone.now())
        Appointment.objects.create(bot=self.bot, customer_name='X', starts_at=slots[0])
        self.assertNotIn(slots[0], appointments.open_slots(self.bot, tomorrow, timezone.now()))

    def test_appointments_page_and_settings(self):
        self.client.force_login(self.user)
        r = self.client.post('/chatbot/appointments/', {
            'action': 'settings', 'enabled': '1', 'services': 'A\nB', 'days': ['0', '1'],
            'start': '09:00', 'end': '12:00', 'slot': '30'})
        self.assertEqual(r.status_code, 302)
        self.bot.refresh_from_db()
        self.assertEqual(self.bot.booking_settings['services'], ['A', 'B'])
        self.assertContains(self.client.get('/chatbot/appointments/'), 'Booking settings')

    def test_appointments_locked_below_pro(self):
        self.sub.plan = type(self.plan).objects.get(slug='basic')
        self.sub.save()
        self.client.force_login(self.user)
        self.assertContains(self.client.get('/chatbot/appointments/'), 'Pro')


class MultiBotTeamTest(Base):
    plan_slug = 'pro'

    def test_pro_can_add_three_bots_sharing_one_plan(self):
        from apps.chatbot import plans
        from apps.chatbot.models import BotConfig
        self.client.force_login(self.user)
        for _ in range(2):
            self.client.post('/chatbot/bots/', {'action': 'add'})
        self.client.post('/chatbot/bots/', {'action': 'add'})     # ya nne: hairuhusiwi
        bots = BotConfig.objects.filter(client=self.cl)
        self.assertEqual(bots.count(), 3)
        extra = bots.exclude(pk=self.bot.pk).first()
        self.assertEqual(plans.account_sub(extra).pk, self.sub.pk)

    def test_business_plan_has_one_bot(self):
        from apps.chatbot.models import BotConfig
        self.sub.plan = type(self.plan).objects.get(slug='basic')
        self.sub.save()
        self.client.force_login(self.user)
        self.client.post('/chatbot/bots/', {'action': 'add'})
        self.assertEqual(BotConfig.objects.filter(client=self.cl).count(), 1)

    def test_agent_sees_inbox_but_not_billing(self):
        from apps.chatbot.models import TeamMember
        self.client.force_login(self.user)
        self.client.post('/chatbot/team/', {'action': 'add', 'name': 'Juma Hassan',
                                            'username': 'juma', 'password': 'Ngumu-Sana-2026!x'})
        m = TeamMember.objects.get()
        self.client.logout()
        self.client.force_login(m.user)
        self.assertEqual(self.client.get('/chatbot/conversations/').status_code, 200)
        r = self.client.get('/chatbot/billing/')
        self.assertRedirects(r, '/chatbot/conversations/', fetch_redirect_response=False)
        self.assertEqual(self.client.get('/chatbot/team/').status_code, 302)

    def test_agents_locked_below_pro(self):
        from apps.chatbot.models import TeamMember
        self.sub.plan = type(self.plan).objects.get(slug='basic')
        self.sub.save()
        self.client.force_login(self.user)
        self.client.post('/chatbot/team/', {'action': 'add', 'name': 'Juma',
                                            'username': 'juma2', 'password': 'Ngumu-Sana-2026!x'})
        self.assertFalse(TeamMember.objects.exists())


class LanguageCurrencyTest(TestCase):

    def test_register_page_english_by_default_and_switch_to_swahili(self):
        r = self.client.get('/chatbot/register/')
        self.assertContains(r, 'lang="en"')
        self.client.get('/chatbot/lang/sw/?next=/chatbot/register/')
        r = self.client.get('/chatbot/register/')
        self.assertContains(r, 'lang="sw"')

    def test_tanzania_visitor_starts_in_swahili(self):
        r = self.client.get('/chatbot/register/', HTTP_CF_IPCOUNTRY='TZ')
        self.assertContains(r, 'lang="sw"')

    def test_language_switch_rejects_outside_redirect(self):
        r = self.client.get('/chatbot/lang/en/?next=https://evil.example/')
        self.assertEqual(r['Location'], '/chatbot/dashboard/')

    def test_register_country_sets_currency(self):
        from apps.chatbot.models import ChatbotClient
        for user, country, cur in (('mtz', 'Tanzania', 'TZS'), ('mke', 'Kenya', 'USD')):
            self.client.post('/chatbot/register/', {
                'username': user, 'email': f'{user}@x.com', 'full_name': 'Jina Kamili',
                'business_name': 'Biz', 'password': 'Ngumu-Sana-2026!x', 'country': country})
            self.client.logout()
            self.assertEqual(ChatbotClient.objects.get(user__username=user).currency, cur)

    def test_unknown_country_falls_back(self):
        from apps.chatbot.i18n import currency_for_country
        self.assertEqual(currency_for_country('Tanzania'), 'TZS')
        self.assertEqual(currency_for_country('Nigeria'), 'USD')


from apps.tests_jamiibot_brain import _BotMixin  # noqa: E402


class DeleteBotTest(_BotMixin, TestCase):
    """William (Des 21 2026): sehemu ya kufuta bot kwenye dashboard."""
    def setUp(self):
        from django.core.cache import caches
        from apps.chatbot.models import BotConfig, BotSubscription, Conversation, Message, SubscriptionPlan
        self.make_bot()
        caches['fast'].clear()
        self.extra = BotConfig.objects.create(client=self.bot.client, bot_name='Bot ya Majaribio',
                                              business_name='Duka Bora', status='active', is_active=True)
        BotSubscription.objects.create(bot=self.extra, plan=SubscriptionPlan.objects.get(slug='pro'), status='active')
        c = Conversation.objects.create(bot=self.extra, customer_phone='255700111222')
        Message.objects.create(conversation=c, role='user', content='Habari')
        self.client.force_login(self.bot.client.user)

    def post(self, bot, typed):
        return self.client.post('/chatbot/bots/', {'action': 'delete', 'bot': str(bot.pk), 'confirm': typed})

    def test_page_offers_delete_only_for_extra_bots(self):
        html = self.client.get('/chatbot/bots/').content.decode()
        self.assertIn(f'<input type="hidden" name="bot" value="{self.extra.pk}">', html)
        self.assertEqual(html.count('value="delete"'), 1)
        self.assertIn("carries your plan", html)

    def test_wrong_name_deletes_nothing(self):
        from apps.chatbot.models import BotConfig
        self.post(self.extra, 'bot nyingine')
        self.assertTrue(BotConfig.objects.filter(pk=self.extra.pk).exists())

    def test_right_name_deletes_bot_and_its_data(self):
        from apps.chatbot.models import BotConfig, Conversation
        self.client.post('/chatbot/bots/', {'action': 'switch', 'bot': str(self.extra.pk)})
        r = self.post(self.extra, '  bot ya  majaribio ')
        self.assertEqual(r.status_code, 302)
        self.assertFalse(BotConfig.objects.filter(pk=self.extra.pk).exists())
        self.assertFalse(Conversation.objects.filter(bot_id=self.extra.pk).exists())
        self.assertNotIn('jb_bot', self.client.session)
        self.assertEqual(self.client.get('/chatbot/dashboard/').status_code, 200)

    def test_main_bot_and_other_accounts_are_safe(self):
        from django.contrib.auth.models import User
        from apps.chatbot.models import BotConfig, ChatbotClient
        self.post(self.bot, self.bot.bot_name)
        self.assertTrue(BotConfig.objects.filter(pk=self.bot.pk).exists())
        u = User.objects.create_user('mwingine', 'm@x.com', 'x')
        other = BotConfig.objects.create(client=ChatbotClient.objects.create(user=u, full_name='M', business_name='M',
                                                                            email='m@x.com'),
                                         bot_name='Wao', business_name='M', status='active', is_active=True)
        self.post(other, 'Wao')
        self.assertTrue(BotConfig.objects.filter(pk=other.pk).exists())

    def test_agent_cannot_delete(self):
        from django.contrib.auth.models import User
        from apps.chatbot.models import BotConfig, TeamMember
        u = User.objects.create_user('mhudumu', 'h@x.com', 'x')
        TeamMember.objects.create(client=self.bot.client, user=u, name='Mhudumu', is_active=True)
        self.client.force_login(u)
        self.post(self.extra, 'Bot ya Majaribio')
        self.assertTrue(BotConfig.objects.filter(pk=self.extra.pk).exists())
