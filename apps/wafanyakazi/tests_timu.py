"""Majaribio ya mawazo 9 ya timu ya kitaalamu."""
from datetime import timedelta
from unittest import mock

from django.utils import timezone

from apps.models import Client, ManagedWebsite, Proposal

from . import amri, kadi, maamuzi, maendeleo, mhakiki, mlinzi, sauti, ukweli
from .ai import persona
from .board import found
from .models import Alama, Kazi, Mradi, Somo, Ukweli
from .team import signature
from .tests import Base, _at


def _friday(hour=10):
    day = timezone.localdate()
    while day.weekday() != 4:
        day += timedelta(days=1)
    return _at(hour, day)


class TimuBase(Base):
    def setUp(self):
        super().setUp()
        for model in (Somo, Mradi):
            model.objects.all().delete()


class UkweliTests(TimuBase):
    def test_migration_seeds_the_book(self):
        self.assertEqual(ukweli.get('simu'), Ukweli.objects.get(key='simu').thamani)
        self.assertIn('0750 910 158', ukweli.get('simu'))
        self.assertIn('180,000', ukweli.get('website'))

    def test_prompt_and_edits_reach_the_team(self):
        Ukweli.objects.filter(key='website').update(thamani='Kuanzia TZS 200,000')
        text = persona('Selvester', 'mauzo')
        self.assertIn('TZS 200,000', text)
        self.assertIn('0750 910 158', text)

    def test_jamiibot_gets_one_faq_without_old_numbers(self):
        from apps.chatbot.models import BotFAQ
        bot = self.bot()
        self.assertEqual(ukweli.sync_jamiibot(), 1)
        ukweli.sync_jamiibot()
        faq = BotFAQ.objects.get(bot=bot, question=ukweli.FAQ_QUESTION)
        self.assertIn('0750 910 158', faq.answer)
        self.assertNotIn('0629', faq.answer)


class SignatureTests(TimuBase):
    def test_client_messages_are_signed_by_department(self):
        self.assertEqual(signature('diana'), 'Timu ya Malipo\nJamiiTek')
        self.assertEqual(signature('selvester', 'en'), 'Sales Team\nJamiiTek')
        self.assertNotIn('Diana', signature('diana'))


class MhakikiTests(TimuBase):
    def kazi(self, draft, **kw):
        fields = dict(worker='ibrahimu', key='k1', title='t', channel='whatsapp',
                      recipient_phone='0712345678', draft=draft, status=Kazi.AWAITING)
        fields.update(kw)
        return Kazi.objects.create(**fields)

    def test_old_phone_is_fixed(self):
        k = self.kazi('Tupigie 0629 712 678 leo.')
        mhakiki.kagua(k, use_ai=False)
        k.refresh_from_db()
        self.assertNotIn('0629', k.draft)
        self.assertIn('0750 910 158', k.draft)

    def test_unknown_phone_and_loose_price_lower_the_score(self):
        k = self.kazi('Website ni TZS 90,000 tu. Piga 0655 111 222.')
        mhakiki.kagua(k, use_ai=False)
        k.refresh_from_db()
        self.assertLess(k.ubora, 7)
        self.assertIn('Namba isiyojulikana', k.ukaguzi)
        self.assertIn('90,000', k.ukaguzi)

    def test_placeholder_is_caught_and_clean_draft_passes(self):
        bad = self.kazi('Habari [Client Name], karibu.')
        mhakiki.kagua(bad, use_ai=False)
        bad.refresh_from_db()
        self.assertLess(bad.ubora, 10)
        good = self.kazi('Habari Asha, website yako iko tayari.', key='k2')
        mhakiki.kagua(good, use_ai=False)
        good.refresh_from_db()
        self.assertEqual(good.ubora, 10)
        self.assertEqual(good.ukaguzi, 'Imepita ukaguzi wote.')

    def test_new_drafts_are_reviewed_automatically(self):
        kazi, _ = found('ibrahimu', 'k3', 't', draft='Piga 0757 854 907.', channel='whatsapp')
        self.assertIsNotNone(kazi.ubora)
        self.assertIn('0750 910 158', kazi.draft)

    def test_your_edits_become_lessons(self):
        k = self.kazi('Habari ndugu mteja, tunakushukuru sana sana.')
        mhakiki.record_edit(k, k.draft, 'Habari Asha, asante.')
        self.assertEqual(Somo.objects.filter(worker='ibrahimu').count(), 1)
        self.assertIn('Habari Asha, asante.', persona('Ibrahimu', 'huduma'))
        mhakiki.record_edit(k, 'sawa', 'sawa')   # bila mabadiliko: si somo
        self.assertEqual(Somo.objects.count(), 1)


class MaamuziTests(TimuBase):
    def awaiting(self, n=2):
        return [Kazi.objects.create(worker='diana', key=f'm{i}', title=f'Kazi {i}', draft=f'rasimu {i}',
                                    channel='email', recipient_email='a@b.co', status=Kazi.AWAITING)
                for i in range(n)]

    def test_parse(self):
        self.assertEqual(maamuzi.parse('1 ndio 2 hapana'), [(1, 'ndio', ''), (2, 'hapana', '')])
        d = maamuzi.parse('3 badilisha iwe fupi zaidi')
        self.assertEqual(d[0][:2], (3, 'badilisha'))
        self.assertIn('fupi', d[0][2])
        self.assertEqual(maamuzi.parse('1. ndio, 2) tuma'), [(1, 'ndio', ''), (2, 'ndio', '')])
        self.assertEqual(maamuzi.parse('zote ndio'), [('all', 'ndio', '')])
        self.assertIsNone(maamuzi.parse('habari za asubuhi'))
        self.assertIsNone(maamuzi.parse('ndio'))

    def test_sends_once_per_decision_hour(self):
        self.awaiting()
        with mock.patch.object(maamuzi, 'to_owner', return_value='whatsapp') as send:
            self.assertEqual(maamuzi.run(_at(8))['slot'], 8)
            maamuzi.run(_at(9))
            self.assertEqual(send.call_count, 1)
            self.assertEqual(maamuzi.run(_at(11))['detail'], 'si saa ya maamuzi')
            maamuzi.run(_at(13))
            self.assertEqual(send.call_count, 2)
        text = send.call_args[0][0]
        self.assertIn('1.', text)
        self.assertIn('Kazi 0', text)

    def test_answers_approve_and_dismiss(self):
        a, b = self.awaiting()
        maamuzi.remember([a.pk, b.pk], timezone.now())
        with mock.patch('apps.wafanyakazi.actions.approve', return_value=(True, 'Imetumwa')) as ok:
            reply = maamuzi.execute(maamuzi.parse('1 ndio 2 hapana'))
        ok.assert_called_once_with(a.pk)
        b.refresh_from_db()
        self.assertEqual(b.status, Kazi.DISMISSED)
        self.assertIn('1', reply)

    def test_routine_approvals_wait_for_the_decision_hour(self):
        from .runner import _push_approvals
        self.awaiting()
        with mock.patch.dict('os.environ', {'WILIFE_URL': 'https://wilife.test'}), \
                mock.patch('apps.wafanyakazi.wilife.push_approval', return_value=True) as push:
            self.assertEqual(_push_approvals(), 0)
            Kazi.objects.filter(key='m0').update(priority=1)
            self.assertEqual(_push_approvals(), 1)
        push.assert_called_once()


class SautiTests(TimuBase):
    def test_money_words(self):
        self.assertEqual(sauti.money_in('bajeti ni laki tano'), 500000)
        self.assertEqual(sauti.money_in('milioni 1.5'), 1500000)
        self.assertEqual(sauti.money_in('ana TZS 300,000'), 300000)
        self.assertIsNone(sauti.money_in('hana pesa'))

    def test_voice_note_becomes_proposal_lead_and_invoice(self):
        ai_json = ('{"jina": "Juma", "kampuni": "Duka la Kariakoo", "huduma": "Website ya duka", '
                   '"bajeti": 400000, "maelezo": "Anataka website"}')
        with mock.patch('apps.wafanyakazi.ai.write', side_effect=[ai_json, 'Habari Juma, karibu.']), \
                mock.patch('apps.proposal_ai.generate_proposal', return_value=(False, {})):
            reply = sauti.intake('Timu, mteja Juma wa Kariakoo anataka website, laki nne, '
                                 'namba yake 0712 345 678')
        self.assertIn('Juma', reply)
        proposal = Proposal.objects.get(client_name='Juma')
        self.assertEqual(proposal.status, 'draft')
        lead = Kazi.objects.get(worker='selvester', key__startswith='selv:sauti:')
        self.assertEqual((lead.priority, lead.channel, lead.recipient_phone), (1, 'whatsapp', '0712345678'))
        self.assertIn('Timu ya Mauzo', lead.draft)
        self.assertEqual(lead.status, Kazi.AWAITING)
        self.assertTrue(Kazi.objects.filter(worker='diana', title__contains='200,000').exists())

    def test_works_without_ai(self):
        with mock.patch('apps.wafanyakazi.ai.write', return_value=None):
            reply = sauti.intake('Timu, kuna mteja anataka app, simu 0765 000 111')
        self.assertIn('AI haikupatikana', reply)
        self.assertTrue(Kazi.objects.filter(worker='selvester').exists())


class AmriTests(TimuBase):
    def test_only_owner_team_bot_gets_commands(self):
        bot = self.bot()
        wa = mock.Mock()
        self.assertTrue(amri.handle(bot, wa, '255750910158', 'maamuzi'))
        self.assertIn('Hakuna kinachosubiri', wa.send_text.call_args[0][1])
        self.assertFalse(amri.handle(bot, wa, '255750910158', 'habari'))
        other = mock.Mock(pk=99999)
        self.assertFalse(amri.handle(other, wa, '255750910158', 'maamuzi'))


class MlinziTests(TimuBase):
    def site_obj(self):
        client = Client.objects.create(name='Neema', email='neema@example.com', phone='0712000111')
        return ManagedWebsite.objects.create(client=client, name='Neema Shop', url='https://neema.test',
                                             hosting_start_date=timezone.localdate(),
                                             hosting_end_date=timezone.localdate() + timedelta(days=300),
                                             monthly_cost=15000)

    def test_alerts_after_two_failures_and_closes_when_back(self):
        s = self.site_obj()
        with mock.patch.object(mlinzi, 'is_up', return_value=(False, 'haijibu')), \
                mock.patch.object(mlinzi, 'ssl_days_left', return_value=None):
            mlinzi.run(_at(8))
            self.assertFalse(Kazi.objects.filter(key=f'ibra:mlinzi:{s.pk}:down').exists())
            mlinzi.run(_at(8) + timedelta(hours=3))
        kazi = Kazi.objects.get(key=f'ibra:mlinzi:{s.pk}:down')
        self.assertEqual((kazi.priority, kazi.channel), (1, 'whatsapp'))
        self.assertIn('Timu ya Huduma kwa Wateja', kazi.draft)
        with mock.patch.object(mlinzi, 'is_up', return_value=(True, 'ok')), \
                mock.patch.object(mlinzi, 'ssl_days_left', return_value=60):
            mlinzi.run(_at(8) + timedelta(hours=6))
        kazi.refresh_from_db()
        self.assertEqual(kazi.status, Kazi.DONE)

    def test_ssl_warning(self):
        s = self.site_obj()
        with mock.patch.object(mlinzi, 'is_up', return_value=(True, 'ok')), \
                mock.patch.object(mlinzi, 'ssl_days_left', return_value=5):
            mlinzi.run(_at(8))
        self.assertTrue(Kazi.objects.filter(key=f'ibra:mlinzi:{s.pk}:ssl', priority=2).exists())


class MaendeleoTests(TimuBase):
    def test_accepted_proposal_becomes_project_once(self):
        Proposal.objects.create(status='accepted', client_name='Asha', title='Website',
                                project_name='Website ya Asha', client_phone='0712345678')
        maendeleo.sync_from_proposals()
        maendeleo.sync_from_proposals()
        self.assertEqual(Mradi.objects.get().jina, 'Website ya Asha')

    def test_friday_update_or_reminder(self):
        fresh = Mradi.objects.create(jina='Duka', mteja='Asha', simu='0712345678', asilimia=60,
                                     kilichofanyika='Ukurasa wa bidhaa')
        old = Mradi.objects.create(jina='Shule', mteja='Baraka', email='b@example.com')
        Mradi.objects.filter(pk=old.pk).update(updated_at=timezone.now() - timedelta(days=10))
        friday = max(_friday(), timezone.now())
        if friday.weekday() != 4:
            friday = _friday() + timedelta(days=7)
        with mock.patch('apps.wafanyakazi.ai.write', return_value=None):
            maendeleo.weekly(friday)
            maendeleo.weekly(friday)
        update = Kazi.objects.get(worker='ibrahimu', key__startswith=f'ibra:maendeleo:{fresh.pk}:')
        self.assertIn('60', update.draft)
        self.assertEqual(update.status, Kazi.AWAITING)
        self.assertTrue(Kazi.objects.filter(worker='william', key__startswith=f'wm:mradi:{old.pk}:').exists())
        self.assertFalse(Kazi.objects.filter(key__startswith=f'ibra:maendeleo:{old.pk}:').exists())
        self.assertEqual(maendeleo.weekly(_friday() - timedelta(days=1)), 0)

    def test_handover_creates_checklist_review_and_case_study_once(self):
        m = Mradi.objects.create(jina='Duka', mteja='Asha', simu='0712345678', status=Mradi.HANDED)
        with mock.patch('apps.wafanyakazi.ai.write', return_value=None):
            maendeleo.handover(timezone.now())
            maendeleo.handover(timezone.now())
        self.assertTrue(Kazi.objects.filter(key=f'wm:makabidhiano:{m.pk}').exists())
        review = Kazi.objects.get(key=f'ibra:review:{m.pk}')
        self.assertIn('g.page', review.draft)
        case = Kazi.objects.get(key=f'grace:kesi:{m.pk}')
        self.assertIn('/admin/apps/portfolioitem/add/?', case.link)
        self.assertEqual(Kazi.objects.count(), 3)
        m.refresh_from_db()
        self.assertIsNotNone(m.handed_at)


class KadiTests(TimuBase):
    def test_scorecard(self):
        now = timezone.now()
        a = Kazi.objects.create(worker='diana', key='a', title='a', draft='x', status=Kazi.AWAITING, ubora=9)
        b = Kazi.objects.create(worker='diana', key='b', title='b', draft='y', status=Kazi.AWAITING, ubora=5)
        a.close(Kazi.SENT)
        b.close(Kazi.DISMISSED)
        row = next(r for r in kadi.scores(now + timedelta(minutes=1)) if r['slug'] == 'diana')
        self.assertEqual((row['rasimu'], row['zimekubaliwa'], row['zimekataliwa'], row['ubora']),
                         (2, 1, 1, 7.0))
        self.assertTrue(any('Diana' in line for line in kadi.lines(now)))


class PanelTimuTests(TimuBase):
    def test_dashboard_shows_new_tools(self):
        from django.contrib.auth.models import User
        user = User.objects.create_user('boss', 'b@example.com', 'p', is_staff=True, is_superuser=True)
        self.client.force_login(user)
        Kazi.objects.create(worker='diana', key='p', title='t', draft='d', channel='email',
                            status=Kazi.AWAITING, ubora=4, ukaguzi='Kiasi hakijulikani')
        r = self.client.get('/manage/wafanyakazi/')
        self.assertContains(r, 'Kitabu cha ukweli')
        self.assertContains(r, 'Mhakiki: 4/10')
        self.assertContains(r, 'Kiasi hakijulikani')
        self.assertNotContains(r, '/admin/wafanyakazi/')   # kila kitu kinabaki ndani ya panel
        for path in ('/manage/wafanyakazi/kitabu/', '/manage/wafanyakazi/miradi/',
                     '/manage/wafanyakazi/miradi/mpya/', '/manage/wafanyakazi/masomo/',
                     '/admin/wafanyakazi/ukweli/', '/admin/wafanyakazi/mradi/', '/admin/wafanyakazi/somo/'):
            self.assertEqual(self.client.get(path).status_code, 200, path)

    def _login(self):
        from django.contrib.auth.models import User
        self.client.force_login(User.objects.create_user('boss2', 'c@example.com', 'p', is_staff=True))

    def test_dashboard_is_light_on_queries(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        self._login()
        for i in range(40):
            Kazi.objects.create(worker=['diana', 'grace', 'selvester', 'ibrahimu', 'william'][i % 5],
                                key=f'q{i}', title=f't{i}', draft='d', status=Kazi.AWAITING)
        with CaptureQueriesContext(connection) as c:
            self.assertEqual(self.client.get('/manage/wafanyakazi/').status_code, 200)
        self.assertLessEqual(len(c.captured_queries), 25)

    def test_kitabu_edit_add_delete(self):
        from .models import Ukweli
        self._login()
        u = Ukweli.objects.first()
        r = self.client.post('/manage/wafanyakazi/kitabu/', {f'u{u.pk}': 'Thamani mpya', 'jina': 'Bei ya X',
                                                             'thamani': 'TZS 1,000', 'kundi': 'Bei'})
        self.assertRedirects(r, '/manage/wafanyakazi/kitabu/')
        u.refresh_from_db()
        self.assertEqual(u.thamani, 'Thamani mpya')
        new = Ukweli.objects.get(jina='Bei ya X')
        self.assertEqual((new.key, new.kundi), ('bei-ya-x', 'Bei'))
        self.client.post('/manage/wafanyakazi/kitabu/', {'futa': new.pk})
        self.assertFalse(Ukweli.objects.filter(pk=new.pk).exists())

    def test_mradi_add_edit_list(self):
        from .models import Mradi
        self._login()
        r = self.client.post('/manage/wafanyakazi/miradi/mpya/', {
            'jina': 'Website ya Juma', 'mteja': 'Juma', 'status': 'inaendelea', 'asilimia': 150})
        self.assertRedirects(r, '/manage/wafanyakazi/miradi/')
        m = Mradi.objects.get(jina='Website ya Juma')
        self.assertEqual(m.asilimia, 100)
        self.client.post(f'/manage/wafanyakazi/miradi/{m.pk}/', {
            'jina': 'Website ya Juma', 'mteja': 'Juma', 'status': 'imekabidhiwa', 'asilimia': 100})
        m.refresh_from_db()
        self.assertEqual(m.status, Mradi.HANDED)
        self.assertContains(self.client.get('/manage/wafanyakazi/miradi/?hali=zilizokabidhiwa'), 'Website ya Juma')
        self.assertNotContains(self.client.get('/manage/wafanyakazi/miradi/'), 'Website ya Juma')

    def test_masomo_list_and_delete(self):
        from .models import Somo
        self._login()
        s = Somo.objects.create(worker='grace', maelekezo='Usiweke link', kabla='a', baada='b')
        self.assertContains(self.client.get('/manage/wafanyakazi/masomo/?w=grace'), 'Usiweke link')
        self.client.post('/manage/wafanyakazi/masomo/', {'futa': s.pk})
        self.assertFalse(Somo.objects.filter(pk=s.pk).exists())


class EmailReplyToTests(TimuBase):
    def test_client_replies_go_to_info(self):
        from django.core import mail

        from . import actions
        k = Kazi.objects.create(worker='selvester', key='e', title='t', channel='email',
                                recipient_email='asha@example.com', subject='Hello', draft='Hello Asha',
                                status=Kazi.AWAITING)
        with mock.patch.dict('os.environ', {'WORKERS_EMAIL_MAUZO': 'mauzo@jamiitek.com'}):
            ok, _ = actions.approve(k.pk)
        self.assertTrue(ok)
        msg = mail.outbox[-1]
        self.assertEqual(msg.reply_to, ['info@jamiitek.com'])
        self.assertIn('Sales Team', msg.from_email)
