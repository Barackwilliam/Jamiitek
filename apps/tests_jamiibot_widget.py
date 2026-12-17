"""
Hatua 3 ya JamiiBot kama tawk.to: mipangilio ya kidirisha cha tovuti
(rangi, upande, lugha, saa za kazi, kuficha nje ya saa, ukadiriaji,
dakika za uokoaji, branding ya kulipia) na kiungo cha moja kwa moja.
"""
import json
from datetime import datetime, timedelta
from unittest import mock

from django.test import TestCase, SimpleTestCase
from django.utils import timezone

from apps.tests_jamiibot_brain import _BotMixin

RAW = 'abc123def456'
KEY = 'w' + RAW


def _dar(y, m, d, hh, mm):
    return timezone.make_aware(datetime(y, m, d, hh, mm))   # TIME_ZONE = Dar es Salaam


class _WidgetMixin(_BotMixin):
    def setUp(self):
        from apps.chatbot.models import Conversation
        self.make_bot(owner_whatsapp='+255750000001', notify_handoff=True)
        self.web = Conversation.objects.create(bot=self.bot, customer_phone=KEY,
                                               metadata={'state': 'chat'})

    def set_hours(self, **kw):
        h = {'on': True, 'days': [0, 1, 2, 3, 4], 'start': '08:00', 'end': '17:00'}
        h.update(kw)
        self.bot.widget_hours = h
        self.bot.save(update_fields=['widget_hours'])

    def widget_js(self, qs=''):
        return self.client.get(f'/chatbot/widget/{self.bot.id}.js{qs}').content.decode()

    def widget_cfg(self, qs=''):
        js = self.widget_js(qs)
        start = js.index('var CFG = ') + len('var CFG = ')
        end = js.index(';\n', start)
        return json.loads(js[start:end])


class OfficeHoursTests(_WidgetMixin, TestCase):
    def test_always_open_when_hours_are_off(self):
        from apps.chatbot import widget_settings as ws
        self.assertTrue(ws.is_open(self.bot, _dar(2026, 12, 20, 3, 0)))   # Jumapili usiku

    def test_open_inside_hours_closed_outside(self):
        from apps.chatbot import widget_settings as ws
        self.set_hours()
        self.assertTrue(ws.is_open(self.bot, _dar(2026, 12, 16, 9, 30)))    # Jumatano
        self.assertFalse(ws.is_open(self.bot, _dar(2026, 12, 16, 17, 0)))   # saa ya kufunga
        self.assertFalse(ws.is_open(self.bot, _dar(2026, 12, 16, 7, 59)))
        self.assertFalse(ws.is_open(self.bot, _dar(2026, 12, 19, 10, 0)))   # Jumamosi

    def test_label_groups_days(self):
        from apps.chatbot import widget_settings as ws
        self.set_hours(days=[0, 1, 2, 3, 4, 6])
        self.assertEqual(ws.hours_label(self.bot, 'sw'), 'Jumatatu–Ijumaa, Jumapili 08:00–17:00')
        self.assertEqual(ws.hours_label(self.bot, 'en'), 'Monday–Friday, Sunday 08:00–17:00')


class SaveSettingsTests(_WidgetMixin, TestCase):
    def setUp(self):
        super().setUp()
        from django.contrib.auth.models import User
        self.client.force_login(User.objects.get(username='duka'))

    def save(self, **kw):
        data = {'color': '#2563eb', 'position': 'left', 'lang': 'en', 'rescue_minutes': '5',
                'rating': '1', 'hours_on': '1', 'days': ['0', '1', '2'], 'start': '09:00', 'end': '18:00'}
        data.update(kw)
        return self.client.post('/chatbot/website/settings/', data)

    def test_saves_everything(self):
        r = self.save(hide_offline='1')
        self.assertEqual(r.status_code, 200, r.content)
        self.bot.refresh_from_db()
        self.assertEqual(self.bot.widget_color, '#2563EB')
        self.assertEqual(self.bot.widget_position, 'left')
        self.assertEqual(self.bot.widget_lang, 'en')
        self.assertEqual(self.bot.rescue_minutes, 5)
        self.assertTrue(self.bot.widget_rating)
        self.assertTrue(self.bot.widget_hide_offline)
        self.assertEqual(self.bot.widget_hours,
                         {'on': True, 'days': [0, 1, 2], 'start': '09:00', 'end': '18:00'})

    def test_unchecked_boxes_turn_off(self):
        self.save(rating='', hours_on='')
        self.bot.refresh_from_db()
        self.assertFalse(self.bot.widget_rating)
        self.assertFalse(self.bot.widget_hours['on'])
        self.assertFalse(self.bot.widget_hide_offline)

    def test_bad_values_are_refused(self):
        for bad in ({'color': 'red'}, {'position': 'top'}, {'lang': 'fr'}, {'rescue_minutes': '99'},
                    {'start': '18:00', 'end': '09:00'}, {'days': []}, {'start': '9am'}):
            r = self.save(**bad)
            self.assertEqual(r.status_code, 400, bad)
        self.bot.refresh_from_db()
        self.assertEqual(self.bot.widget_color, '#00A884')

    def test_branding_stays_on_during_trial(self):
        from apps.chatbot.models import BotSubscription, SubscriptionPlan
        # Kifurushi cha kulipia (1,000 na kuendelea) kinaruhusu kuondoa "Powered by"
        sub = BotSubscription.objects.get(bot=self.bot)
        sub.plan = SubscriptionPlan.objects.get(slug='mwanzo')
        sub.status = 'trial'
        sub.save()
        self.save(hide_branding='1')
        self.bot.refresh_from_db()
        self.assertFalse(self.bot.widget_hide_branding)

        sub.status = 'active'
        sub.save()
        self.save(hide_branding='1')
        self.bot.refresh_from_db()
        self.assertTrue(self.bot.widget_hide_branding)

    def test_needs_login_and_own_bot(self):
        self.client.logout()
        r = self.client.post('/chatbot/website/settings/', {'color': '#000000'})
        self.assertNotEqual(r.status_code, 200)

    def test_website_page_shows_settings_and_direct_link(self):
        r = self.client.get('/chatbot/website/')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Chat window settings')
        self.assertContains(r, f'/chatbot/c/{self.bot.id}/')


class WidgetScriptTests(_WidgetMixin, TestCase):
    def test_defaults_keep_old_behaviour(self):
        cfg = self.widget_cfg()
        self.assertEqual(cfg['color'], '#00A884')
        self.assertEqual(cfg['position'], 'right')
        self.assertEqual(cfg['lang'], 'sw')
        self.assertEqual(cfg['t']['placeholder'], 'Andika ujumbe...')
        self.assertFalse(cfg['offline'])
        self.assertTrue(cfg['branding'])
        self.assertTrue(cfg['rating'])

    def test_english_and_colour(self):
        self.bot.widget_lang = 'en'
        self.bot.widget_color = '#FDE047'   # njano: maandishi meusi
        self.bot.save()
        cfg = self.widget_cfg()
        self.assertEqual(cfg['t']['placeholder'], 'Type a message...')
        self.assertEqual(cfg['colorText'], '#0B141A')

    def test_offline_flag_and_hours(self):
        self.set_hours()
        with mock.patch('apps.chatbot.widget_settings.is_open', return_value=False):
            cfg = self.widget_cfg()
        self.assertTrue(cfg['offline'])
        self.assertIn('Jumatatu–Ijumaa', cfg['hours'])

    def test_hidden_outside_hours_but_direct_link_still_works(self):
        self.set_hours()
        self.bot.widget_hide_offline = True
        self.bot.save()
        with mock.patch('apps.chatbot.widget_settings.is_open', return_value=False):
            self.assertNotIn('var CFG', self.widget_js())
            self.assertIn('var CFG', self.widget_js('?direct=1'))
        with mock.patch('apps.chatbot.widget_settings.is_open', return_value=True):
            self.assertIn('var CFG', self.widget_js())

    def test_branding_only_hidden_on_paid_plan(self):
        from apps.chatbot.models import BotSubscription, SubscriptionPlan
        BotSubscription.objects.filter(bot=self.bot).delete()
        self.bot.widget_hide_branding = True
        self.bot.save()
        self.assertTrue(self.widget_cfg()['branding'])   # hakuna kifurushi
        plan = SubscriptionPlan.objects.get(slug='mwanzo')
        BotSubscription.objects.create(bot=self.bot, plan=plan, status='active')
        self.bot.refresh_from_db()
        self.assertFalse(self.widget_cfg()['branding'])

    def test_direct_page(self):
        r = self.client.get(f'/chatbot/c/{self.bot.id}/')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, f'/chatbot/widget/{self.bot.id}.js?direct=1')
        self.assertEqual(r['X-Robots-Tag'], 'noindex')
        self.assertTrue(self.widget_cfg('?direct=1')['direct'])

    def test_direct_page_for_missing_bot(self):
        r = self.client.get('/chatbot/c/00000000-0000-0000-0000-000000000000/')
        self.assertEqual(r.status_code, 404)


class OfflineChatTests(_WidgetMixin, TestCase):
    def post(self, message):
        return self.client.post(f'/chatbot/web/{self.bot.id}/', json.dumps(
            {'visitor': RAW, 'message': message}), content_type='application/json').json()

    def test_visitor_asking_for_team_outside_hours_is_told_right_away(self):
        from apps.chatbot.models import Message
        self.set_hours()
        Message.objects.create(conversation=self.web, role='user', content='Nataka mtu')
        self.web.start_handoff(by='customer', reason='Ameomba')
        with mock.patch('apps.chatbot.widget_settings.is_open', return_value=False), \
                mock.patch('apps.chatbot.bridge.is_configured', return_value=False):
            d = self.post('Bado nasubiri')
            # Poll haiurudii ujumbe uliokwisha kurudi hapa
            poll = self.client.get(f'/chatbot/web/{self.bot.id}/poll/?visitor={RAW}&after='
                                   + d['cursor'].replace('+', '%2B')).json()
        self.assertTrue(any('nje ya saa za kazi' in x for x in d['replies']), d['replies'])
        self.assertTrue(any('Jumatatu–Ijumaa 08:00–17:00' in x for x in d['replies']))
        self.assertFalse(any('foleni' in x for x in d['replies']))
        self.assertFalse(d['handoff'])
        self.assertEqual(d['call_number'], '')
        self.assertTrue(d['cursor'])
        self.assertEqual(poll['messages'], [])

    def test_inside_hours_visitor_still_waits(self):
        self.set_hours()
        self.web.start_handoff(by='customer', reason='Ameomba')
        with mock.patch('apps.chatbot.widget_settings.is_open', return_value=True):
            d = self.post('Bado nasubiri')
        self.assertTrue(d['handoff'])
        self.assertTrue(any('foleni' in x for x in d['replies']))

    def test_english_system_messages(self):
        self.bot.widget_lang = 'en'
        self.bot.save()
        self.web.start_handoff(by='customer', reason='Ameomba')
        d = self.post('Still waiting')
        self.assertTrue(any('queue' in x for x in d['replies']), d['replies'])

    def test_rescue_uses_owner_minutes(self):
        from apps.chatbot import livechat
        self.bot.rescue_minutes = 10
        self.bot.save()
        self.web.start_handoff(by='customer', reason='Ameomba')
        self.web.handoff_at = timezone.now() - timedelta(minutes=5)
        self.web.save(update_fields=['handoff_at'])
        with mock.patch('apps.chatbot.bridge.is_configured', return_value=False):
            self.assertIsNone(livechat.maybe_rescue(self.web))
            self.web.handoff_at = timezone.now() - timedelta(minutes=11)
            self.web.save(update_fields=['handoff_at'])
            self.assertIsNotNone(livechat.maybe_rescue(self.web))

    def test_owner_alert_mentions_the_minutes(self):
        from apps.chatbot import handoff
        self.bot.rescue_minutes = 5
        self.bot.save()
        self.assertIn('dakika 5', handoff._rescue_line(self.web))
        self.set_hours()
        with mock.patch('apps.chatbot.widget_settings.is_open', return_value=False):
            self.assertIn('nje ya saa za kazi', handoff._rescue_line(self.web))


class RatingTests(_WidgetMixin, TestCase):
    def rate(self, rating, visitor=RAW):
        return self.client.post(f'/chatbot/web/{self.bot.id}/rate/',
                                json.dumps({'visitor': visitor, 'rating': rating}),
                                content_type='application/json')

    def test_visitor_rates_the_chat(self):
        from apps.chatbot.models import Message
        Message.objects.create(conversation=self.web, role='user', content='Bei?')
        self.assertEqual(self.rate('up').status_code, 200)
        self.web.refresh_from_db()
        self.assertEqual(self.web.rating, 'up')
        self.assertIsNotNone(self.web.rated_at)
        self.rate('down')
        self.web.refresh_from_db()
        self.assertEqual(self.web.rating, 'down')

    def test_rating_needs_a_real_chat(self):
        self.assertEqual(self.rate('up').status_code, 404)          # hajatuma ujumbe
        self.assertEqual(self.rate('love').status_code, 400)
        self.assertEqual(self.rate('up', visitor='x').status_code, 400)

    def test_rating_shows_in_inbox(self):
        from django.contrib.auth.models import User
        from apps.chatbot.models import Message
        Message.objects.create(conversation=self.web, role='user', content='Bei?')
        self.rate('up')
        self.client.force_login(User.objects.get(username='duka'))
        r = self.client.get(f'/chatbot/conversations/{self.web.id}/')
        self.assertContains(r, 'RATED GOOD')


class ColourTests(SimpleTestCase):
    def test_readable_text(self):
        from apps.chatbot.widget_settings import text_on
        self.assertEqual(text_on('#0F172A'), '#FFFFFF')
        self.assertEqual(text_on('#FFFFFF'), '#0B141A')
        self.assertEqual(text_on('#2563EB'), '#FFFFFF')

    def test_server_rescue_text_matches_old_constant(self):
        from apps.chatbot import livechat, widget_settings as ws
        self.assertEqual(ws.TEXT['sw']['server']['rescue'], livechat.RESCUE_TEXT)
