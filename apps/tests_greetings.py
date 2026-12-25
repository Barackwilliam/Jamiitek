"""Salamu za sikukuu: kalenda, wapokeaji, kujiondoa, kikomo cha siku, Manage."""
from datetime import date, datetime, timedelta
from unittest import mock

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps import greetings, holidays
from apps.models import (Client, EmailLog, GreetingDelivery, GreetingOptOut, GreetingSettings,
                         HolidayGreeting, NewsletterSubscriber)


class CalendarTest(TestCase):
    def test_fixed_and_moving_tanzanian_holidays(self):
        days = {o.key: o.when for o in holidays.occasions_for_year(2027)}
        self.assertEqual(days['christmas'], date(2027, 12, 25))
        self.assertEqual(days['saba-saba'], date(2027, 7, 7))
        self.assertEqual(days['nyerere-day'], date(2027, 10, 14))
        self.assertEqual(days['easter'], date(2027, 3, 28))
        self.assertEqual(days['good-friday'], date(2027, 3, 26))
        for key in ('new-year', 'zanzibar-revolution', 'karume-day', 'union-day', 'workers-day', 'nane-nane',
                    'independence-day', 'boxing-day', 'easter-monday', 'eid-al-fitr', 'eid-al-adha', 'maulid'):
            self.assertIn(key, days)

    def test_hijri_dates_match_tanzania_2025(self):
        days = {o.key: o.when for o in holidays.occasions_for_year(2025)}
        self.assertEqual(days['eid-al-fitr'], date(2025, 3, 31))
        self.assertEqual(days['maulid'], date(2025, 9, 5))

    def test_find_and_every_occasion_has_written_copy(self):
        self.assertEqual(holidays.find('christmas-2026').when, date(2026, 12, 25))
        self.assertIsNone(holidays.find('nonsense'))
        for occ in holidays.occasions_for_year(2027):
            self.assertIn(occ.key, greetings.WRITTEN)
            copy = greetings.written_copy(occ)
            self.assertNotIn('{', copy['body'] + copy['subject'] + copy['subline'])


def _greeting(status='approved', day=None):
    occ = holidays.find('christmas-2026')
    return HolidayGreeting.objects.create(code=occ.code, occasion_key=occ.key, name=occ.name, kind=occ.kind,
                                          date=day or timezone.localdate(), status=status,
                                          **greetings.written_copy(occ))


class RecipientsTest(TestCase):
    def setUp(self):
        User.objects.create_user('asha', email='Asha@Mail.co.tz', first_name='ASHA', password='x')
        Client.objects.create(name='asha mussa', email='asha@mail.co.tz')           # rudufu
        Client.objects.create(name='Neema', email='neema@biz.co.tz')
        NewsletterSubscriber.objects.create(email='reader@gmail.com')
        NewsletterSubscriber.objects.create(email='gone@gmail.com', is_active=False)
        User.objects.create_user('staff', email='staff@gmail.com', is_staff=True, password='x')
        User.objects.create_user('off', email='off@gmail.com', is_active=False, password='x')
        NewsletterSubscriber.objects.create(email='bounce@gmail.com')
        EmailLog.objects.create(to_email='bounce@gmail.com', subject='x', status='bounced')
        NewsletterSubscriber.objects.create(email='out@gmail.com')
        GreetingOptOut.objects.create(email='out@gmail.com')
        NewsletterSubscriber.objects.create(email='x@example.com')

    def test_dedupe_and_exclusions(self):
        people = {p['email']: p for p in greetings.recipients()}
        self.assertEqual(set(people), {'asha@mail.co.tz', 'neema@biz.co.tz', 'reader@gmail.com'})
        self.assertEqual(people['asha@mail.co.tz']['name'], 'Asha')
        self.assertEqual(greetings.counts_by_source(), {'Clients': 2, 'Newsletter': 1})


class SendTest(TestCase):
    def setUp(self):
        for i in range(5):
            NewsletterSubscriber.objects.create(email=f'p{i}@gmail.com')

    def _at(self, hour):
        return mock.patch('apps.greetings.timezone.localtime',
                          return_value=timezone.make_aware(datetime(2026, 12, 25, hour, 0)))

    @mock.patch('apps.greetings.PAUSE_BETWEEN', 0)
    def test_batches_respect_cap_and_never_repeat(self):
        g = _greeting()
        cfg = GreetingSettings.load()
        cfg.batch_size, cfg.daily_cap = 2, 3
        cfg.save()
        self.assertEqual(greetings.send_batch(force_hours=True), 2)
        self.assertEqual(greetings.send_batch(force_hours=True), 1)       # kikomo cha siku = 3
        self.assertEqual(greetings.send_batch(force_hours=True), 0)
        self.assertEqual(len(mail.outbox), 3)
        self.assertEqual(len({m.to[0] for m in mail.outbox}), 3)
        msg = mail.outbox[0]
        self.assertIn('List-Unsubscribe', msg.extra_headers)
        self.assertEqual(msg.extra_headers['X-JT-Owner-Notice'], '1')
        html = msg.alternatives[0][0]
        self.assertIn('Merry Christmas', html)
        self.assertIn('/greetings/unsubscribe/', html)
        g.refresh_from_db()
        self.assertEqual(g.status, 'sending')
        cfg.daily_cap = 50
        cfg.save()
        self.assertEqual(greetings.send_batch(force_hours=True), 2)
        g.refresh_from_db()
        self.assertEqual((g.status, g.sent_count), ('done', 5))
        self.assertEqual(GreetingDelivery.objects.count(), 5)

    @mock.patch('apps.greetings.PAUSE_BETWEEN', 0)
    def test_draft_not_sent_in_review_mode_and_auto_mode_sends(self):
        _greeting(status='draft')
        self.assertEqual(greetings.send_batch(force_hours=True), 0)
        cfg = GreetingSettings.load()
        cfg.mode = 'auto'
        cfg.save()
        self.assertEqual(greetings.send_batch(force_hours=True), 5)

    @mock.patch('apps.greetings.PAUSE_BETWEEN', 0)
    def test_future_paused_and_night_not_sent(self):
        _greeting(day=timezone.localdate() + timedelta(days=2))
        self.assertEqual(greetings.send_batch(force_hours=True), 0)
        HolidayGreeting.objects.all().delete()
        _greeting()
        cfg = GreetingSettings.load()
        cfg.paused = True
        cfg.save()
        self.assertEqual(greetings.send_batch(force_hours=True), 0)
        cfg.paused = False
        cfg.save()
        with self._at(3):
            self.assertEqual(greetings.send_batch(), 0)

    def test_prepare_creates_upcoming_and_skips_unsendable(self):
        made = greetings.prepare(today=date(2026, 12, 24), use_ai=False)
        self.assertEqual([g.code for g in made], ['christmas-2026'])      # Boxing Day haitumwi kwa default
        self.assertEqual(made[0].status, 'draft')
        self.assertEqual(greetings.prepare(today=date(2026, 12, 24), use_ai=False), [])

    def test_report_counts_from_brevo_status(self):
        g = _greeting()
        log = EmailLog.objects.create(to_email='p0@gmail.com', subject=g.subject, status='opened')
        GreetingDelivery.objects.create(greeting=g, email='p0@gmail.com', status='sent', email_log=log)
        GreetingDelivery.objects.create(greeting=g, email='p1@gmail.com', status='failed', error='x')
        stats, rows = greetings.report(g)
        self.assertEqual((stats['sent'], stats['delivered'], stats['opened'], stats['failed']), (1, 1, 1, 1))


class UnsubscribeTest(TestCase):
    def test_get_confirms_post_unsubscribes(self):
        url = reverse('greeting_unsubscribe', args=[greetings.unsubscribe_token('Me@Gmail.com')])
        r = self.client.get(url)
        self.assertContains(r, 'Unsubscribe')
        self.assertFalse(GreetingOptOut.objects.exists())
        r = self.client.post(url, {'List-Unsubscribe': 'One-Click'})
        self.assertContains(r, 'unsubscribed')
        self.assertTrue(GreetingOptOut.objects.filter(email='me@gmail.com').exists())

    def test_bad_token(self):
        r = self.client.get(reverse('greeting_unsubscribe', args=['bad-token']))
        self.assertEqual(r.status_code, 400)


class BrevoHeadersTest(TestCase):
    @override_settings(BREVO_API_KEY='k')
    def test_list_unsubscribe_forwarded(self):
        from django.core.mail import EmailMessage
        from apps.email_backend import BrevoEmailBackend
        msg = EmailMessage('Hi', 'Body', 'info@jamiitek.com', ['a@gmail.com'],
                           headers={'List-Unsubscribe': '<https://x/u/>', 'X-JT-Category': 'greeting'})
        with mock.patch('apps.email_backend.requests.post') as post:
            post.return_value.status_code = 201
            post.return_value.json.return_value = {'messageId': 'm1'}
            BrevoEmailBackend().send_messages([msg])
        payload = post.call_args.kwargs['json']
        self.assertEqual(payload['headers'], {'List-Unsubscribe': '<https://x/u/>'})


class ManagePagesTest(TestCase):
    def setUp(self):
        self.boss = User.objects.create_user('boss', email='boss@jamiitek.com', password='x',
                                             is_staff=True, is_superuser=True)
        self.client.force_login(self.boss)
        NewsletterSubscriber.objects.create(email='reader@gmail.com')

    def test_home_detail_preview(self):
        r = self.client.get(reverse('greetings_home'))
        self.assertContains(r, 'Salamu za sikukuu')
        code = f'christmas-{timezone.localdate().year}'
        r = self.client.get(reverse('greeting_detail', args=[code]))
        self.assertContains(r, 'Kubali')
        r = self.client.get(reverse('greeting_preview', args=[code]))
        self.assertContains(r, 'Dear Asha')

    def test_test_send_and_approve(self):
        g = _greeting(status='draft')
        url = reverse('greeting_detail', args=[g.code])
        self.client.post(url, {'action': 'test'})
        self.assertEqual(mail.outbox[-1].to, ['boss@jamiitek.com'])
        self.assertTrue(mail.outbox[-1].subject.startswith('[Test]'))
        test_html = mail.outbox[-1].alternatives[0][0]
        self.assertIn('utm_medium=greeting_test', test_html)
        self.assertIn(f'utm_campaign={g.code}', test_html)
        with mock.patch('apps.greetings.send_now_in_background') as bg:
            self.client.post(url, {'action': 'approve_now'})
        g.refresh_from_db()
        self.assertEqual(g.status, 'approved')
        bg.assert_called_once()

    def test_edit_copy(self):
        g = _greeting(status='draft')
        self.client.post(reverse('greeting_detail', args=[g.code]), {
            'action': 'save', 'subject': 'New subject', 'headline': 'Merry Christmas', 'body': 'One.\n\nTwo.',
            'date': g.date.isoformat()})
        g.refresh_from_db()
        self.assertEqual((g.subject, g.copy_source, len(g.paragraphs)), ('New subject', 'edited', 2))

    def test_needs_staff(self):
        self.client.logout()
        r = self.client.get(reverse('greetings_home'))
        self.assertEqual(r.status_code, 302)


class TaskEndpointTest(TestCase):
    @mock.patch.dict('os.environ', {'TASKS_TOKEN': 'secret'})
    def test_token_required(self):
        self.assertEqual(self.client.get('/tasks/greetings/?token=no').status_code, 403)
        with mock.patch('apps.greetings.run') as run, mock.patch('threading.Thread.start'):
            r = self.client.get('/tasks/greetings/?token=secret')
        self.assertEqual(r.status_code, 200)


class ContactsAndPromoTest(TestCase):
    def setUp(self):
        self.boss = User.objects.create_user('boss2', email='boss@jamiitek.com', password='x',
                                             is_staff=True, is_superuser=True)
        self.client.force_login(self.boss)

    def test_parse_and_add_contacts(self):
        from apps.greetings_views import parse_contacts
        self.assertEqual(parse_contacts('email,name\nJuma Ally, JUMA@biz.co.tz\nNeema <neema@yahoo.com>\njuma@biz.co.tz\nbad'),
                         [('juma@biz.co.tz', 'Juma Ally'), ('neema@yahoo.com', 'Neema')])
        from django.core.files.uploadedfile import SimpleUploadedFile
        self.client.post(reverse('greetings_home'), {
            'action': 'add_contacts', 'emails': 'asha@gmail.com',
            'file': SimpleUploadedFile('c.csv', b'name,email\nJuma,juma@biz.co.tz\n', content_type='text/csv')})
        from apps.models import GreetingContact
        self.assertEqual(set(GreetingContact.objects.values_list('email', flat=True)),
                         {'asha@gmail.com', 'juma@biz.co.tz'})
        people = {p['email']: p for p in greetings.recipients()}
        self.assertEqual(people['juma@biz.co.tz']['source'], 'Manual')
        self.assertEqual(people['juma@biz.co.tz']['name'], 'Juma')
        GreetingOptOut.objects.create(email='asha@gmail.com')
        self.assertNotIn('asha@gmail.com', {p['email'] for p in greetings.recipients()})
        c = GreetingContact.objects.get(email='juma@biz.co.tz')
        self.client.post(reverse('greetings_home'), {'action': 'remove_contact', 'id': c.pk})
        self.assertFalse(GreetingContact.objects.filter(pk=c.pk).exists())
        self.assertContains(self.client.get(reverse('greetings_home')), 'Wateja walioongezwa kwa mkono')

    def test_promo_both_jamiibot_first_and_switchable(self):
        g = _greeting()
        _, text, html = greetings.render(g, 'Asha')
        self.assertIn('From the JamiiTek family', html)
        self.assertLess(html.index('JamiiBot</p>'), html.index('JamiiLite</p>'))
        self.assertIn('30 days free', html)
        self.assertIn('utm_campaign=christmas-2026', text)
        self.assertIn('images/greetings/christmas', html)
        cfg = GreetingSettings.load()
        cfg.promo = 'jamiilite'
        cfg.save()
        _, _, html = greetings.render(g, 'Asha')
        self.assertNotIn('JamiiBot</p>', html)
        cfg.promo = 'off'
        cfg.save()
        _, _, html = greetings.render(g, 'Asha')
        self.assertNotIn('From the JamiiTek family', html)
        self.assertIn('Visit jamiitek.com', html)

    def test_no_promo_on_memorial_days(self):
        occ = holidays.find('nyerere-day-2027')
        g = HolidayGreeting(code=occ.code, occasion_key=occ.key, name=occ.name, kind=occ.kind, date=occ.when,
                            **greetings.written_copy(occ))
        self.assertEqual(greetings.promos_for(g, 'both'), [])
