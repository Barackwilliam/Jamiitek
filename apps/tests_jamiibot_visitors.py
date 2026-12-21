"""
Hatua 5 ya JamiiBot kama tawk.to: salamu za kiotomatiki (triggers) na
wageni walio mtandaoni (Visitors), pamoja na "Say hi" ya mmiliki.
"""
import json
from datetime import timedelta
from unittest import mock

from django.test import TestCase, SimpleTestCase
from django.utils import timezone

from apps.tests_jamiibot_widget import _WidgetMixin, RAW, KEY


class _VisitorMixin(_WidgetMixin):
    def seen(self, url='https://duka.co.tz/bei?token=siri#juu', visitor=RAW, **kw):
        body = {'visitor': visitor, 'url': url, 'title': 'Bei zetu'}
        body.update(kw)
        return self.client.post(f'/chatbot/web/{self.bot.id}/seen/', json.dumps(body),
                                content_type='application/json')

    def login(self):
        from django.contrib.auth.models import User
        self.client.force_login(User.objects.get(username='duka'))


class SeenTests(_VisitorMixin, TestCase):
    def test_records_page_without_query(self):
        from apps.chatbot.models import WebVisitor
        r = self.seen(ref='https://www.google.com/search?q=viatu', m=1)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {'visitor': RAW, 'wake': False})
        self.assertEqual(r['Cache-Control'], 'no-store')
        v = WebVisitor.objects.get(bot=self.bot, key=KEY)
        self.assertEqual(v.page_url, 'https://duka.co.tz/bei')
        self.assertEqual(v.page_title, 'Bei zetu')
        self.assertEqual(v.referrer, 'google.com')
        self.assertEqual(v.device, 'mobile')
        self.assertEqual((v.visits, v.pages), (1, 1))

    def test_new_visitor_gets_a_key(self):
        from apps.chatbot.models import WebVisitor
        r = self.seen(visitor='')
        raw = r.json()['visitor']
        self.assertTrue(len(raw) >= 6)
        self.assertTrue(WebVisitor.objects.filter(bot=self.bot, key='w' + raw[:20]).exists())

    def test_pages_and_new_visit(self):
        from apps.chatbot import visitors
        from apps.chatbot.models import WebVisitor
        now = timezone.now()
        visitors.record(self.bot, KEY, 'https://duka.co.tz/', now=now)
        visitors.record(self.bot, KEY, 'https://duka.co.tz/bei', now=now + timedelta(minutes=1))
        visitors.record(self.bot, KEY, 'https://duka.co.tz/bei', now=now + timedelta(minutes=2))
        v = WebVisitor.objects.get(key=KEY)
        self.assertEqual((v.visits, v.pages), (1, 2))
        visitors.record(self.bot, KEY, 'https://duka.co.tz/', ref='https://facebook.com/x',
                        now=now + timedelta(hours=2))
        v.refresh_from_db()
        self.assertEqual((v.visits, v.pages), (2, 1))
        self.assertEqual(v.referrer, 'facebook.com')

    def test_own_site_is_not_a_referrer_and_bad_urls_are_dropped(self):
        from apps.chatbot import visitors
        self.assertEqual(visitors.ref_host('https://www.duka.co.tz/x', 'duka.co.tz'), '')
        self.assertEqual(visitors.clean_url('javascript:alert(1)'), '')
        self.assertEqual(visitors.clean_url('https://a.tz/p?x=1'), 'https://a.tz/p')

    def test_online_list_and_counts(self):
        from apps.chatbot import visitors
        now = timezone.now()
        visitors.record(self.bot, KEY, 'https://duka.co.tz/bei', now=now)
        visitors.record(self.bot, 'wold000000', 'https://duka.co.tz/', now=now - timedelta(minutes=10))
        rows = visitors.online(self.bot, now=now + timedelta(seconds=30))
        self.assertEqual([v.key for v in rows], [KEY])
        self.assertEqual(rows[0].conv, self.web)     # mazungumzo ya mgeni huyu
        self.assertEqual(rows[0].path, '/bei')
        self.assertEqual(visitors.counts(self.bot, now=now + timedelta(seconds=30)),
                         {'online': 1, 'today': 2} if timezone.localtime(now - timedelta(minutes=10)).date()
                         == timezone.localtime(now).date() else {'online': 1, 'today': 1})

    def test_wake_when_owner_has_written(self):
        self.seen()
        self.web.start_handoff(by='owner', reason='x')
        self.assertTrue(self.seen().json()['wake'])

    def test_bad_json_and_missing_bot(self):
        r = self.client.post(f'/chatbot/web/{self.bot.id}/seen/', '[1]', content_type='application/json')
        self.assertEqual(r.status_code, 400)
        r = self.client.post('/chatbot/web/00000000-0000-0000-0000-000000000000/seen/', '{}',
                             content_type='application/json')
        self.assertEqual(r.status_code, 404)


class InviteTests(_VisitorMixin, TestCase):
    def test_say_hi_reaches_a_visitor_who_never_wrote(self):
        from apps.chatbot.models import Conversation, Message
        from apps.chatbot import livechat
        new_raw = 'feed00beef11'
        self.seen(visitor=new_raw)
        self.login()
        r = self.client.post(f'/chatbot/visitors/w{new_raw}/invite/', {'text': 'Habari! Karibu.'})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertTrue(r.json()['ok'])
        conv = Conversation.objects.get(bot=self.bot, customer_phone='w' + new_raw)
        self.assertTrue(conv.is_human_handoff)
        self.assertTrue(Message.objects.filter(conversation=conv, ai_model=livechat.HUMAN,
                                               content='Habari! Karibu.').exists())
        # Kidirisha kinaamka na kuuliza: salamu inafika hata bila `after`
        self.assertTrue(self.seen(visitor=new_raw).json()['wake'])
        p = self.client.get(f'/chatbot/web/{self.bot.id}/poll/?visitor={new_raw}').json()
        self.assertEqual([m['text'] for m in p['messages']], ['Habari! Karibu.'])
        self.assertTrue(p['messages'][0]['human'])

    def test_visitor_opens_chat_after_say_hi(self):
        new_raw = 'feed00beef22'
        self.seen(visitor=new_raw)
        self.login()
        self.client.post(f'/chatbot/visitors/w{new_raw}/invite/', {'text': 'Karibu sana'})
        self.client.logout()
        d = self.client.post(f'/chatbot/web/{self.bot.id}/', json.dumps({'visitor': new_raw}),
                             content_type='application/json').json()
        p = self.client.get(f'/chatbot/web/{self.bot.id}/poll/?visitor={new_raw}&after={d["cursor"]}').json()
        self.assertEqual([m['text'] for m in p['messages']], ['Karibu sana'])

    def test_unknown_visitor_and_empty_text(self):
        self.login()
        r = self.client.post('/chatbot/visitors/wnobody00000/invite/', {'text': 'Habari'})
        self.assertEqual(r.status_code, 400)
        self.seen()
        r = self.client.post(f'/chatbot/visitors/{KEY}/invite/', {'text': '  '})
        self.assertEqual(r.status_code, 400)

    def test_whatsapp_numbers_cannot_be_invited(self):
        from apps.chatbot import visitors
        conv, err = visitors.invite(self.bot, '255711000111', 'Habari')
        self.assertIsNone(conv)
        self.assertTrue(err)

    def test_needs_login_and_own_bot(self):
        from django.contrib.auth.models import User
        self.seen()
        r = self.client.post(f'/chatbot/visitors/{KEY}/invite/', {'text': 'Habari'})
        self.assertNotEqual(r.status_code, 200)
        User.objects.create_user('mwingine', 'm@x.com', 'x')
        self.client.force_login(User.objects.get(username='mwingine'))
        r = self.client.post(f'/chatbot/visitors/{KEY}/invite/', {'text': 'Habari'})
        self.assertNotEqual(r.status_code, 200)


class VisitorsPageTests(_VisitorMixin, TestCase):
    def test_page_and_partial(self):
        self.seen()
        self.login()
        r = self.client.get('/chatbot/visitors/')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Bei zetu')
        self.assertContains(r, '/bei')
        self.assertNotContains(r, 'token=siri')
        p = self.client.get('/chatbot/visitors/?partial=1')
        self.assertEqual(p.status_code, 200)
        self.assertIn('no-store', p['Cache-Control'])
        self.assertContains(p, 'Bei zetu')
        self.assertNotContains(p, '<html')

    def test_needs_login(self):
        r = self.client.get('/chatbot/visitors/')
        self.assertEqual(r.status_code, 302)


class TriggerSaveTests(_VisitorMixin, TestCase):
    def save(self, items):
        self.login()
        return self.client.post('/chatbot/website/triggers/', {'triggers': json.dumps(items)})

    def test_saves_clean_list(self):
        r = self.save([{'on': True, 'text': '  Habari!\n  Una swali? ', 'delay': 10, 'url': '/bei', 'who': 'new'},
                       {'on': False, 'text': 'Ya pili', 'delay': 0, 'who': 'all'}])
        self.assertEqual(r.status_code, 200, r.content)
        self.bot.refresh_from_db()
        self.assertEqual(self.bot.widget_triggers[0],
                         {'on': True, 'text': 'Habari! Una swali?', 'delay': 10, 'url': '/bei', 'who': 'new'})
        from apps.chatbot import triggers
        self.assertEqual(len(triggers.active(self.bot)), 1)

    def test_refuses_bad_values(self):
        for bad in ([{'text': '', 'delay': 10}], [{'text': 'x', 'delay': 7}],
                    [{'text': 'x', 'delay': 10, 'who': 'kila mtu'}],
                    [{'text': 'x', 'delay': 0}] * 6, {'text': 'x'}):
            r = self.save(bad)
            self.assertEqual(r.status_code, 400, bad)
            self.assertFalse(r.json()['ok'])
        r = self.client.post('/chatbot/website/triggers/', {'triggers': 'si json'})
        self.assertEqual(r.status_code, 400)

    def test_needs_login(self):
        r = self.client.post('/chatbot/website/triggers/', {'triggers': '[]'})
        self.assertNotEqual(r.status_code, 200)

    def test_website_page_shows_the_card(self):
        self.save([{'on': True, 'text': 'Karibu dukani', 'delay': 5, 'who': 'all'}])
        r = self.client.get('/chatbot/website/')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Welcome messages')
        self.assertContains(r, 'Karibu dukani')
        self.assertContains(r, 'DELAYS = [0, 5, 10, 20, 30, 60, 120]')


class TriggerWidgetTests(_VisitorMixin, TestCase):
    def set_triggers(self, *items):
        self.bot.widget_triggers = list(items)
        self.bot.save(update_fields=['widget_triggers'])

    def open_chat(self, visitor='cafe0000babe', trigger=None):
        body = {'visitor': visitor}
        if trigger is not None:
            body['trigger'] = trigger
        return self.client.post(f'/chatbot/web/{self.bot.id}/', json.dumps(body),
                                content_type='application/json').json()

    def test_widget_gets_active_triggers_and_seen_url(self):
        self.set_triggers({'on': True, 'text': 'Karibu', 'delay': 10, 'url': '', 'who': 'all'},
                          {'on': False, 'text': 'Imezimwa', 'delay': 0, 'url': '', 'who': 'all'})
        cfg = self.widget_cfg()
        self.assertEqual(cfg['triggers'], [{'text': 'Karibu', 'delay': 10, 'url': '', 'who': 'all'}])
        self.assertIn(f'/chatbot/web/{self.bot.id}/seen/', cfg['seenUrl'])
        self.assertEqual(self.widget_cfg('?direct=1')['triggers'], [])

    def test_trigger_becomes_first_bot_message(self):
        from apps.chatbot import triggers
        from apps.chatbot.models import Conversation
        self.set_triggers({'on': True, 'text': 'Unatafuta viatu?', 'delay': 10, 'url': '', 'who': 'all'})
        d = self.open_chat(trigger='Unatafuta viatu?')
        self.assertEqual(d['replies'][0], 'Unatafuta viatu?')
        conv = Conversation.objects.get(bot=self.bot, customer_phone='wcafe0000babe')
        first = conv.messages.order_by('created_at').first()
        self.assertEqual((first.content, first.ai_model), ('Unatafuta viatu?', triggers.AI_MODEL))

    def test_made_up_trigger_text_is_ignored(self):
        self.set_triggers({'on': True, 'text': 'Karibu', 'delay': 10, 'url': '', 'who': 'all'},
                          {'on': False, 'text': 'Imezimwa', 'delay': 0, 'url': '', 'who': 'all'})
        for fake in ('Lipa sasa kwa namba 0700', 'Imezimwa'):
            d = self.open_chat(visitor='cafe0000' + str(len(fake)).zfill(4), trigger=fake)
            self.assertNotEqual(d['replies'][0], fake)

    def test_existing_chat_keeps_trigger_in_history(self):
        from apps.chatbot import triggers
        self.set_triggers({'on': True, 'text': 'Karibu tena', 'delay': 0, 'url': '', 'who': 'returning'})
        d = self.open_chat(visitor=RAW, trigger='Karibu tena')
        self.assertEqual(d['replies'][0], 'Karibu tena')
        self.assertTrue(self.web.messages.filter(content='Karibu tena', ai_model=triggers.AI_MODEL).exists())


class WidgetScriptTextTests(_VisitorMixin, TestCase):
    def test_script_has_teaser_and_heartbeat(self):
        js = self.widget_js()
        for bit in ('jt-teaser', 'function beat(', 'pendingTrigger', 'visibilitychange'):
            self.assertIn(bit, js)


class ChatLayoutTests(_VisitorMixin, TestCase):
    """Des 21: ujumbe ulikaa vibaya na salamu ya "Say hi" ilijirudia."""

    def test_same_greeting_twice_is_refused(self):
        new_raw = 'feed00beef33'
        self.seen(visitor=new_raw)
        self.login()
        url = f'/chatbot/visitors/w{new_raw}/invite/'
        self.assertEqual(self.client.post(url, {'text': 'Habari! Karibu.'}).status_code, 200)
        r = self.client.post(url, {'text': 'Habari! Karibu.'})
        self.assertEqual(r.status_code, 400)
        self.assertIn('already', r.json()['error'])
        # Ujumbe mwingine unapita
        self.assertEqual(self.client.post(url, {'text': 'Niambie tatizo lako'}).status_code, 200)

    def test_widget_groups_messages_and_marks_join(self):
        js = self.widget_js()
        for bit in ('lastKind', 'jt-note', "' first' : ' next'", 'float:right', "'joined'"):
            self.assertIn(bit, js)
        self.assertNotIn('padding:7px 10px 18px', js)

    def test_dashboard_puts_customer_left_and_you_right(self):
        from apps.chatbot.models import Conversation, Message
        from apps.chatbot import livechat
        conv = Conversation.objects.create(bot=self.bot, customer_phone='w' + 'feed00beef44')
        Message.objects.create(conversation=conv, role='user', content='Bei gani?\nNa hosting?')
        Message.objects.create(conversation=conv, role='assistant', content='Inaanzia 180,000')
        Message.objects.create(conversation=conv, role='assistant', content='Karibu', ai_model=livechat.HUMAN)
        self.login()
        html = self.client.get(f'/chatbot/conversations/{conv.id}/').content.decode()
        self.assertIn('.msg-row.bot{align-self:flex-end;flex-direction:row-reverse}', html)
        self.assertIn('class="bubble bot human"', html)
        self.assertIn('Bei gani?\nNa hosting?', html)


class ChatStyleTests(_VisitorMixin, TestCase):
    """William (Des 21): "Weka zote 3 mteja achague yeye mwenyewe"."""

    def save(self, **kw):
        data = {'color': '#00A884', 'position': 'right', 'lang': 'sw', 'rescue_minutes': '3', 'rating': '1'}
        data.update(kw)
        return self.client.post('/chatbot/website/settings/', data)

    def test_default_is_classic(self):
        self.assertEqual(self.widget_cfg()['style'], 'classic')

    def test_owner_picks_each_style(self):
        self.login()
        for k in ('clean', 'royal', 'classic'):
            r = self.save(style=k)
            self.assertEqual(r.status_code, 200, r.content)
            self.bot.refresh_from_db()
            self.assertEqual(self.bot.widget_style, k)
            self.assertEqual(self.widget_cfg()['style'], k)

    def test_unknown_style_refused(self):
        self.login()
        r = self.save(style='pink')
        self.assertNotEqual(r.status_code, 200)
        self.bot.refresh_from_db()
        self.assertEqual(self.bot.widget_style, 'classic')

    def test_saving_without_style_keeps_it(self):
        self.login()
        self.save(style='royal')
        self.save()
        self.bot.refresh_from_db()
        self.assertEqual(self.bot.widget_style, 'royal')

    def test_picker_on_add_to_website(self):
        self.login()
        html = self.client.get('/chatbot/website/').content.decode()
        for k in ('classic', 'clean', 'royal'):
            self.assertIn(f'name="style" value="{k}"', html)
        js = self.widget_js()
        self.assertIn("CFG.style === 'clean'", js)
        self.assertIn("CFG.style === 'royal'", js)


class DeleteChatsTests(_VisitorMixin, TestCase):
    """William (Des 21): kufuta chat upande wa mgeni na kwenye dashboard, moja au nyingi."""

    def mkconv(self, phone, n=2):
        from apps.chatbot.models import Conversation, Message
        c = Conversation.objects.create(bot=self.bot, customer_phone=phone)
        for i in range(n):
            Message.objects.create(conversation=c, role='user', content=f'ujumbe {i}')
        return c

    def test_owner_deletes_many_chats(self):
        from apps.chatbot.models import Conversation, Message
        a, b, keep = self.mkconv('w1111aaaa'), self.mkconv('w2222bbbb'), self.mkconv('w3333cccc')
        self.login()
        r = self.client.post('/chatbot/conversations/delete/', {'ids': [str(a.id), str(b.id)]})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()['deleted'], 2)
        self.assertEqual(list(Conversation.objects.filter(pk__in=[a.id, b.id, keep.id]).values_list('pk', flat=True)), [keep.id])
        self.assertFalse(Message.objects.filter(conversation_id__in=[a.id, b.id]).exists())

    def test_cannot_delete_other_accounts_chats(self):
        from django.contrib.auth.models import User
        from apps.chatbot.models import BotConfig, ChatbotClient, Conversation
        u = User.objects.create_user('mwingine2', 'm2@x.com', 'x')
        cl = ChatbotClient.objects.create(user=u, full_name='W', business_name='Wengine', email='m2@x.com')
        other = BotConfig.objects.create(client=cl, bot_name='Wao', business_name='W', status='active', is_active=True)
        theirs = Conversation.objects.create(bot=other, customer_phone='w9999zzzz')
        self.login()
        r = self.client.post('/chatbot/conversations/delete/', {'ids': [str(theirs.id)]})
        self.assertEqual(r.json()['deleted'], 0)
        self.assertTrue(Conversation.objects.filter(pk=theirs.id).exists())

    def test_agent_cannot_delete(self):
        from django.contrib.auth.models import User
        from apps.chatbot.models import TeamMember, Conversation
        c = self.mkconv('w4444dddd')
        u = User.objects.create_user('mhudumu2', 'h2@x.com', 'x')
        TeamMember.objects.create(client=self.bot.client, user=u, name='Mhudumu', is_active=True)
        self.client.force_login(u)
        r = self.client.post('/chatbot/conversations/delete/', {'ids': [str(c.id)]})
        self.assertEqual(r.status_code, 403)
        self.assertTrue(Conversation.objects.filter(pk=c.id).exists())

    def test_select_and_delete_buttons_for_owner(self):
        self.mkconv('w5555eeee')
        self.login()
        html = self.client.get('/chatbot/conversations/').content.decode()
        self.assertIn('id="selBtn"', html)
        self.assertIn('/chatbot/conversations/delete/', html)
        c = self.mkconv('w6666ffff')
        html = self.client.get(f'/chatbot/conversations/{c.id}/').content.decode()
        self.assertIn('id="cvDel"', html)

    def test_owner_removes_visitors_and_optionally_chats(self):
        from apps.chatbot.models import WebVisitor, Conversation
        self.seen(visitor='abcabc111111')
        self.seen(visitor='abcabc222222')
        c2 = self.mkconv('wabcabc222222')
        self.login()
        r = self.client.post('/chatbot/visitors/delete/', {'items': [f'{self.bot.id}:wabcabc111111']})
        self.assertEqual(r.json()['deleted'], 1)
        self.assertFalse(WebVisitor.objects.filter(key='wabcabc111111').exists())
        r = self.client.post('/chatbot/visitors/delete/', {'items': [f'{self.bot.id}:wabcabc222222'], 'chats': '1'})
        self.assertEqual((r.json()['deleted'], r.json()['chats']), (1, 1))
        self.assertFalse(Conversation.objects.filter(pk=c2.id).exists())
        html = self.client.get('/chatbot/visitors/').content.decode()
        self.assertIn('id="selBar"', html)

    def test_visitor_clears_chat_on_website(self):
        from apps.chatbot.models import Conversation, WebVisitor
        self.seen(visitor='feedfeed0001')
        c = self.mkconv('wfeedfeed0001')
        c.is_human_handoff = True
        c.save(update_fields=['is_human_handoff'])
        r = self.client.post(f'/chatbot/web/{self.bot.id}/clear/', json.dumps({'visitor': 'feedfeed0001'}),
                             content_type='application/json')
        self.assertTrue(r.json()['ok'])
        c.refresh_from_db()
        self.assertFalse(c.is_human_handoff)                      # bot inarudi
        self.assertTrue(c.messages.filter(role='system', content__contains='cleared').exists())
        self.assertFalse(WebVisitor.objects.filter(key='wfeedfeed0001').exists())
        self.assertTrue(Conversation.objects.filter(pk=c.id).exists())   # mmiliki anabaki na nakala
        js = self.widget_js()
        for bit in ('jt-clear', 'jt-c-yes', 'clearUrl', 'setVisitor(newVisitor())'):
            self.assertIn(bit, js)


class TeaserLookTests(_VisitorMixin, TestCase):
    """Des 21: salamu juu ya kitufe ilikuwa nyeupe na ilipotea juu ya tovuti nyeupe."""

    def test_teaser_has_ring_avatar_and_reply_pill(self):
        js = self.widget_js()
        for bit in ('jt-teaser-av', 'jt-teaser-go', "box-shadow:0 0 0 2px ' + c", "tx('reply', 'Jibu')"):
            self.assertIn(bit, js)
        self.assertNotIn("border-top:3px solid ' + c", js)


class WidgetVersionTests(_VisitorMixin, TestCase):
    """Des 21: simu ilibaki na kidirisha cha zamani baada ya toleo jipya kuwekwa hewani."""

    def test_etag_and_short_cache(self):
        r = self.client.get(f'/chatbot/widget/{self.bot.id}.js')
        self.assertEqual(r['Cache-Control'], 'public, max-age=60')
        etag = r['ETag']
        r2 = self.client.get(f'/chatbot/widget/{self.bot.id}.js', HTTP_IF_NONE_MATCH=etag)
        self.assertEqual(r2.status_code, 304)
        # Mpangilio wa mmiliki ukibadilika, ETag inabadilika
        self.bot.widget_style = 'clean'
        self.bot.save(update_fields=['widget_style'])
        r3 = self.client.get(f'/chatbot/widget/{self.bot.id}.js', HTTP_IF_NONE_MATCH=etag)
        self.assertEqual(r3.status_code, 200)

    def test_jamiitek_pages_load_versioned_widget(self):
        from apps.chatbot.webchat import WIDGET_VERSION
        html = self.client.get('/').content.decode()
        self.assertIn(f'dfcbfb100dbf.js?v={WIDGET_VERSION}', html)
        direct = self.client.get(f'/chatbot/c/{self.bot.id}/').content.decode()
        self.assertIn(f'&amp;v={WIDGET_VERSION}', direct)


class ChatNotFlashTests(_VisitorMixin, TestCase):
    """Des 22: kila ujumbe wa chat ulionekana kama kibao cha njano juu ya dashboard."""

    def test_chat_messages_are_not_shown_as_notices(self):
        from apps.chatbot.models import Conversation, Message
        c = Conversation.objects.create(bot=self.bot, customer_phone='w7777gggg')
        Message.objects.create(conversation=c, role='user', content='Nisaidie kujua huduma')
        self.login()
        html = self.client.get(f'/chatbot/conversations/{c.id}/').content.decode()
        self.assertNotIn('class="jt-msgs"', html)
        self.assertNotIn('[user] Nisaidie', html)
        self.assertIn('Nisaidie kujua huduma', html)   # bado iko ndani ya chat


class IconUploadButtonTests(_VisitorMixin, TestCase):
    """Des 22: kitufe cha kupakia icon ya chat hakikuonekana."""

    def test_upload_button_is_a_coloured_button(self):
        from unittest import mock
        self.login()
        with mock.patch('apps.chatbot.widget_settings.can_icon', return_value=True):
            html = self.client.get('/chatbot/website/').content.decode()
        self.assertIn('id="iconUp"', html)
        self.assertIn('class="jt-btn btn-primary btn-sm" id="iconUp"', html)
        self.assertIn('Choose image', html)


class PayToUnlockTests(_VisitorMixin, TestCase):
    """William (Des 22): kugusa kitu cha kulipia kunafungua malipo moja kwa moja, kwa vitu vyote."""

    def test_free_owner_sees_pay_links_on_add_to_website(self):
        from unittest import mock
        self.login()
        with mock.patch('apps.chatbot.widget_settings.can_color', return_value=False), \
             mock.patch('apps.chatbot.widget_settings.can_icon', return_value=False), \
             mock.patch('apps.chatbot.widget_settings.can_hide_branding', return_value=False):
            html = self.client.get('/chatbot/website/').content.decode()
        for need in ('hide_branding', 'colors', 'custom_icon'):
            self.assertIn(f'/chatbot/billing/?need={need}', html)
        self.assertNotIn('name="hide_branding"', html)   # hakuna kisanduku kilichozimwa tena

    def test_billing_opens_payment_for_the_needed_plan(self):
        from apps.chatbot.models import SubscriptionPlan
        from apps.chatbot import plans
        self.login()
        html = self.client.get('/chatbot/billing/?need=hide_branding').content.decode()
        self.assertIn('id="needNote"', html)
        need = plans.required_plan('hide_branding')
        if need:
            self.assertIn(f"selectPlan('{need.id}'", html)
        # Kipengele kisichojulikana hakivunji ukurasa
        html = self.client.get('/chatbot/billing/?need=nothing').content.decode()
        self.assertNotIn('id="needNote"', html)

    def test_locked_page_button_goes_to_payment(self):
        from unittest import mock
        self.login()
        with mock.patch('apps.chatbot.plans.has', return_value=False):
            html = self.client.get('/chatbot/visitors/').content.decode()
        self.assertIn('/chatbot/billing/?need=visitors', html)

    def test_locked_json_gives_pay_url(self):
        from unittest import mock
        self.login()
        with mock.patch('apps.chatbot.plans.has', return_value=False):
            r = self.client.post('/chatbot/visitors/delete/', {'items': ['x']})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r.json()['pay_url'], '/chatbot/billing/?need=visitors')


class TestChatRefreshTests(_VisitorMixin, TestCase):
    """William (Des 22): logo au muundo mpya haukuonekana kwenye chat ya majaribio ya dashibodi."""

    def test_widget_can_be_removed_and_loaded_again(self):
        from apps.chatbot.webchat import _WIDGET_JS
        self.assertIn('window.__jamiiBotStop = function', _WIDGET_JS)
        self.assertIn('window.__jamiiBotLoaded = false', _WIDGET_JS)
        self.assertIn('beatTimer = setInterval(beat, 60000)', _WIDGET_JS)

    def test_dashboard_reloads_the_test_chat_after_a_change(self):
        self.login()
        html = self.client.get('/chatbot/website/').content.decode()
        self.assertIn('window.loadWidget = function', html)
        self.assertIn('window.__jamiiBotStop()', html)
        # Baada ya kuhifadhi, na baada ya kupakia logo, kidirisha kilicho wazi kinapakiwa upya
        self.assertEqual(html.count("document.getElementById('jamiibot-widget')"), 3)
        self.assertNotIn("It\\'s at the bottom-right", html)
