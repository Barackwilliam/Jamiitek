"""
Hatua 6 ya JamiiBot kama tawk.to: daftari la wateja (Contacts), Deals na Reports.
"""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.tests_jamiibot_widget import _WidgetMixin, KEY


class _CrmMixin(_WidgetMixin):
    def setUp(self):
        super().setUp()
        from django.contrib.auth.models import User
        self.client.force_login(User.objects.get(username='duka'))

    def ticket(self, conv, n=1, **kw):
        from apps.chatbot.models import Ticket
        return Ticket.objects.create(bot=self.bot, conversation=conv, number=n, **kw)

    def order(self, conv, code='K7Q2', total=50000, status='new', **kw):
        from apps.chatbot.models import Order
        return Order.objects.create(bot=self.bot, conversation=conv, code=code, total=total,
                                    status=status, **kw)

    def other_bot(self):
        from django.contrib.auth.models import User
        from apps.chatbot.models import BotConfig, ChatbotClient, Conversation
        u = User.objects.create_user('jirani', 'j@x.com', 'x')
        cl = ChatbotClient.objects.create(user=u, full_name='J', business_name='Jirani', email='j@x.com')
        bot = BotConfig.objects.create(client=cl, bot_name='J', business_name='Jirani', status='active')
        return bot, Conversation.objects.create(bot=bot, customer_phone='255799000999',
                                                customer_name='Mteja wa jirani')


class ContactsTests(_CrmMixin, TestCase):
    def test_contact_details_come_from_chat_tickets_and_orders(self):
        from apps.chatbot import crm
        self.conv.customer_name = 'Asha'
        self.conv.save()
        self.ticket(self.web, name='Juma', phone='0712345678', email='juma@mail.co.tz')
        self.order(self.conv, total=50000, status='paid')
        self.order(self.conv, code='B2', total=99000, status='cancelled')
        rows = {c.id: c for c in crm.contacts(self.bot)}
        wa, web = rows[self.conv.id], rows[self.web.id]
        self.assertEqual((wa.channel, wa.display_name, wa.tel), ('whatsapp', 'Asha', '+255711000111'))
        self.assertEqual((wa.n_orders, wa.spent), (2, 50000))
        self.assertEqual((web.channel, web.display_name), ('web', 'Juma'))
        self.assertEqual((web.tel, web.email), ('+255712345678', 'juma@mail.co.tz'))
        self.assertEqual(web.wa_link, 'https://wa.me/255712345678')
        self.assertEqual(web.n_tickets, 1)

    def test_lid_is_not_a_phone_number_but_provided_number_is(self):
        from apps.chatbot import crm
        self.conv.customer_phone = '158351803576497'
        self.conv.save()
        c = [c for c in crm.contacts(self.bot) if c.id == self.conv.id][0]
        self.assertEqual(c.tel, '')
        self.conv.metadata = {'provided_phone': '0755111222'}
        self.conv.save()
        c = [c for c in crm.contacts(self.bot) if c.id == self.conv.id][0]
        self.assertEqual((c.tel, c.display_name), ('+255755111222', 'WhatsApp customer'))

    def test_search_filters_and_tags(self):
        from apps.chatbot import crm
        self.ticket(self.web, email='juma@mail.co.tz')
        self.conv.tags = ['lead', 'jumla']
        self.conv.save()
        self.assertEqual([c.id for c in crm.contacts(self.bot, q='juma@mail')], [self.web.id])
        self.assertEqual([c.id for c in crm.contacts(self.bot, tag='jumla')], [self.conv.id])
        self.assertEqual([c.id for c in crm.contacts(self.bot, channel='web')], [self.web.id])
        self.assertEqual([c.id for c in crm.contacts(self.bot, channel='whatsapp')], [self.conv.id])
        self.assertEqual(crm.contacts(self.bot, channel='banned'), [])
        self.assertEqual(crm.tag_options(self.bot), ['jumla', 'lead'])

    def test_page_lists_only_own_customers(self):
        _, theirs = self.other_bot()
        self.conv.customer_name = 'Asha'
        self.conv.save()
        r = self.client.get('/chatbot/contacts/')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Asha')
        self.assertContains(r, 'Website visitor')
        self.assertNotContains(r, 'Mteja wa jirani')
        self.assertContains(r, f'/chatbot/deals/?conv={self.web.id}')

    def test_page_filters_and_empty_search(self):
        r = self.client.get('/chatbot/contacts/?q=hakuna&channel=junk')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'No customers match')
        self.assertEqual(r.context['channel'], '')

    def test_csv_export(self):
        self.conv.customer_name = 'Asha'
        self.conv.tags = ['lead']
        self.conv.save()
        r = self.client.get('/chatbot/contacts/?export=csv')
        self.assertEqual(r.status_code, 200)
        self.assertIn('attachment; filename="contacts-', r['Content-Disposition'])
        text = r.content.decode('utf-8')
        self.assertTrue(text.startswith('﻿Name,Channel,Phone'))
        self.assertIn('Asha,WhatsApp,+255711000111,,lead', text)
        self.assertIn('Website visitor,Website', text)

    def test_needs_login(self):
        self.client.logout()
        r = self.client.get('/chatbot/contacts/')
        self.assertEqual(r.status_code, 302)


class DealTests(_CrmMixin, TestCase):
    def post(self, **data):
        return self.client.post('/chatbot/deals/', data)

    def test_create_deal_for_a_customer(self):
        from apps.chatbot.models import Deal
        r = self.post(title='Viatu 20  jumla', amount='600,000', stage='new', conv=str(self.conv.id),
                      note='Nusu analipa mapema')
        self.assertEqual(r.status_code, 302)
        d = Deal.objects.get()
        self.assertEqual((d.title, d.amount, d.stage, d.conversation_id), ('Viatu 20 jumla', 600000, 'new', self.conv.id))
        self.assertIsNone(d.closed_at)

    def test_bad_input_creates_nothing(self):
        from apps.chatbot.models import Deal
        self.post(title='', amount='1000')
        self.post(title='X', amount='elfu kumi')
        self.post(title='X', amount='1000', stage='junk')
        self.post(title='X', amount='1000', conv='si-uuid')
        _, theirs = self.other_bot()
        self.post(title='X', amount='1000', conv=str(theirs.id))
        self.assertEqual(Deal.objects.count(), 0)
        r = self.client.get('/chatbot/deals/')
        self.assertEqual(r.status_code, 200)

    def test_amount_parsing(self):
        from apps.chatbot import crm
        self.assertEqual(crm.parse_amount('TZS 600 000'), 600000)
        self.assertEqual(crm.parse_amount(''), 0)
        self.assertIsNone(crm.parse_amount('bure'))
        self.assertIsNone(crm.parse_amount('9' * 12))

    def test_stages_set_and_clear_closed_at(self):
        from apps.chatbot import crm
        deal, err = crm.save_deal(self.bot, {'title': 'Mkataba', 'amount': '100000'})
        self.assertEqual(err, '')
        url = f'/chatbot/deals/{deal.id}/'
        r = self.client.post(url, {'action': 'move', 'stage': 'won'})
        self.assertEqual(r.json(), {'ok': True, 'stage': 'won'})
        deal.refresh_from_db()
        won_at = deal.closed_at
        self.assertIsNotNone(won_at)
        self.client.post(url, {'action': 'move', 'stage': 'lost'})
        deal.refresh_from_db()
        self.assertEqual((deal.stage, deal.closed_at), ('lost', won_at))
        self.client.post(url, {'action': 'move', 'stage': 'talks'})
        deal.refresh_from_db()
        self.assertEqual((deal.stage, deal.closed_at), ('talks', None))
        self.assertEqual(self.client.post(url, {'action': 'move', 'stage': 'x'}).status_code, 400)
        self.assertEqual(self.client.get(url).status_code, 405)

    def test_edit_keeps_customer_and_delete(self):
        from apps.chatbot import crm
        from apps.chatbot.models import Deal
        deal, _ = crm.save_deal(self.bot, {'title': 'A', 'amount': '5', 'conv': str(self.web.id)})
        self.post(deal_id=str(deal.id), title='B', amount='7', stage='talks', conv='')
        deal.refresh_from_db()
        self.assertEqual((deal.title, deal.amount, deal.stage, deal.conversation_id), ('B', 7, 'talks', self.web.id))
        self.assertEqual(self.post(deal_id='abc', title='C', amount='1').status_code, 302)
        r = self.client.post(f'/chatbot/deals/{deal.id}/', {'action': 'delete'})
        self.assertEqual(r.json(), {'ok': True})
        self.assertFalse(Deal.objects.exists())

    def test_cannot_touch_another_owners_deal(self):
        from apps.chatbot import crm
        bot, _ = self.other_bot()
        deal, _ = crm.save_deal(bot, {'title': 'Siri', 'amount': '1'})
        self.assertEqual(self.client.post(f'/chatbot/deals/{deal.id}/', {'action': 'delete'}).status_code, 404)
        self.assertEqual(self.post(deal_id=str(deal.id), title='X', amount='1').status_code, 404)
        self.assertNotContains(self.client.get('/chatbot/deals/'), 'Siri')

    def test_board_and_prefill(self):
        from apps.chatbot import crm
        self.conv.customer_name = 'Asha'
        self.conv.save()
        crm.save_deal(self.bot, {'title': 'Jumla', 'amount': '600000', 'conv': str(self.conv.id)})
        crm.save_deal(self.bot, {'title': 'Zamani', 'amount': '1', 'stage': 'won'})
        old, _ = crm.save_deal(self.bot, {'title': 'Ya mwaka jana', 'amount': '1', 'stage': 'lost'})
        type(old).objects.filter(id=old.id).update(closed_at=timezone.now() - timedelta(days=200))
        cols = {c['key']: c for c in crm.board(self.bot)}
        self.assertEqual([d.title for d in cols['new']['deals']], ['Jumla'])
        self.assertEqual(cols['new']['deals'][0].who, 'Asha')
        self.assertEqual(cols['new']['total'], 600000)
        self.assertEqual(cols['lost']['deals'], [])
        r = self.client.get(f'/chatbot/deals/?conv={self.conv.id}')
        self.assertContains(r, 'Customer: <b>Asha</b>')
        self.assertContains(r, 'TZS 600,000')
        self.assertEqual(self.client.get('/chatbot/deals/?conv=junk').status_code, 200)

    def test_chat_page_links_to_add_a_deal(self):
        r = self.client.get(f'/chatbot/conversations/{self.conv.id}/')
        self.assertContains(r, f'/chatbot/deals/?conv={self.conv.id}')


class ReportTests(_CrmMixin, TestCase):
    def test_numbers(self):
        from apps.chatbot import crm, livechat
        from apps.chatbot.models import Conversation, Deal, Message, WebVisitor
        now = timezone.now()
        # Mteja aliomba muhudumu; timu ilijibu baada ya dakika 4
        Conversation.objects.filter(id=self.conv.id).update(
            handoff_at=now - timedelta(minutes=30), handoff_by='customer', rating='')
        m = Message.objects.create(conversation=self.conv, role='assistant', content='Habari',
                                   ai_model=livechat.HUMAN)
        Message.objects.filter(id=m.id).update(created_at=now - timedelta(minutes=26))
        Message.objects.create(conversation=self.conv, role='user', content='Bei?')
        # Mgeni wa tovuti hakujibiwa; bot ilimwokoa
        Conversation.objects.filter(id=self.web.id).update(
            handoff_at=now - timedelta(minutes=20), handoff_by='ai', rating='up', rated_at=now)
        Message.objects.create(conversation=self.web, role='assistant', content='Acha namba',
                               ai_model=livechat.RESCUE)
        # Mmiliki mwenyewe alichukua: haihesabiwi kwenye muda wa jibu
        Conversation.objects.create(bot=self.bot, customer_phone='255700000002',
                                    handoff_at=now, handoff_by='owner', rating='down', rated_at=now)
        # Mazungumzo ya zamani hayaingii
        old = Conversation.objects.create(bot=self.bot, customer_phone='255700000003')
        Conversation.objects.filter(id=old.id).update(started_at=now - timedelta(days=40))
        self.ticket(self.web, n=1)
        t2 = self.ticket(self.conv, n=2, status='closed')
        type(t2).objects.filter(id=t2.id).update(closed_at=now)
        WebVisitor.objects.create(bot=self.bot, key=KEY, session_start=now, last_seen=now)
        self.order(self.conv, total=30000, status='paid', paid_at=now)
        self.order(self.conv, code='C1', total=99, status='cancelled')
        crm.save_deal(self.bot, {'title': 'A', 'amount': '600000', 'stage': 'won'})
        crm.save_deal(self.bot, {'title': 'B', 'amount': '200000'})

        r = crm.report(self.bot, 7)
        self.assertEqual(r['convs'], {'total': 3, 'web': 1, 'wa': 2})
        self.assertEqual(r['handoffs'], 3)
        self.assertEqual((r['answered'], r['missed'], r['median_reply']), (1, 1, 4.0))
        self.assertEqual(r['within5'], 100)
        self.assertEqual(r['msgs']['rescues'], 1)
        self.assertEqual(r['msgs']['team'], 1)
        self.assertEqual(r['msgs']['inbound'], 1)
        self.assertEqual(r['satisfaction'], 50)
        self.assertEqual(r['tickets'], {'opened': 2, 'closed': 1, 'open_now': 1})
        self.assertEqual(r['visitors'], {'seen': 1, 'new': 1})
        self.assertEqual((r['orders']['placed'], r['orders']['paid'], r['orders']['revenue']), (1, 1, 30000))
        self.assertEqual((r['deals']['won'], r['deals']['won_value'], r['deals']['open_value']), (1, 600000, 200000))
        self.assertEqual(len(r['daily']), 7)
        self.assertEqual(sum(d['web'] + d['wa'] for d in r['daily']), 3)
        self.assertEqual(sum(r['hours']), 1)
        self.assertIsNotNone(r['peak_hour'])

    def test_empty_report_and_page(self):
        from apps.chatbot import crm
        from apps.chatbot.models import Conversation
        Conversation.objects.filter(bot=self.bot).delete()
        r = crm.report(self.bot, 99)
        self.assertEqual(r['days'], 7)
        self.assertIsNone(r['median_reply'])
        self.assertIsNone(r['satisfaction'])
        self.assertIsNone(r['peak_hour'])
        page = self.client.get('/chatbot/reports/?days=30')
        self.assertEqual(page.status_code, 200)
        self.assertEqual(len(page.context['r']['daily']), 30)
        self.assertContains(page, 'Last 30 days')
        self.assertEqual(self.client.get('/chatbot/reports/?days=abc').status_code, 200)

    def test_sidebar_links(self):
        r = self.client.get('/chatbot/reports/')
        for url in ('/chatbot/contacts/', '/chatbot/deals/', '/chatbot/reports/'):
            self.assertContains(r, f'href="{url}"')
