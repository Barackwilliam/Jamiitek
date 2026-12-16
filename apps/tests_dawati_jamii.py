"""Dawati la Jamii — timu ya blog inatafuta changamoto za jamii (bila mtandao wala AI halisi)."""
import json
import time
from types import SimpleNamespace
from unittest import mock

from django.utils import timezone

from apps import dawati_jamii as dj
from apps.models import EDITOR_MARKER, BlogPost
from apps.wafanyakazi.models import Kazi
from apps.wafanyakazi.tests import Base

TOPICS = {'topics': [
    {'mada': 'Utapeli wa "nimekutumia pesa kimakosa"', 'tatizo': 'Watu wanatumiwa SMS za uongo.',
     'kwa_nini_inagusa': 'Kila mtu amewahi kupokea.', 'aina': 'onyo', 'ishara': ['Google News: utapeli'],
     'huduma': 'hakuna — elimu kwa jamii tu', 'vyanzo_rasmi': ['TCRA', 'Vodacom M-Pesa'],
     'kichwa_pendekezo': 'Ukipokea SMS hii, usirudishe pesa'},
    {'mada': 'Bando kuisha haraka', 'tatizo': 'Data inaisha.', 'kwa_nini_inagusa': 'Gharama.',
     'aina': 'jinsi-ya'},
    {'mada': 'Ajira za mtandaoni za uongo', 'tatizo': 'Vijana wanatapeliwa.',
     'kwa_nini_inagusa': 'Matumaini ya kazi.', 'aina': 'kisa'},
]}
ARTICLE = {'title': 'Ukipokea SMS ya "Nimekutumia Pesa Kimakosa", Fanya Hivi',
           'excerpt': 'Kisa cha mfano na hatua za kujikinga.', 'body': '<p>Kisa cha mfano.</p><ol><li>Usirudishe.</li></ol>',
           'meta_title': 'SMS ya pesa kimakosa', 'meta_description': 'Jinsi ya kujikinga.',
           'focus_keyword': 'utapeli M-Pesa', 'tags': ['utapeli']}


def _feed(*titles, source='Habari'):
    now = time.gmtime()
    return SimpleNamespace(feed={'title': source},
                           entries=[{'title': t, 'published_parsed': now} for t in titles])


class DawatiTests(Base):
    def test_signals_skip_broken_feeds_and_hide_numbers(self):
        def parse(url):
            if 'mbaya' in url:
                raise OSError('403')
            return _feed('Tapeli alipiga 0712 345 678 akijifanya Vodacom', 'Tapeli alipiga 0712 345 678 akijifanya Vodacom')
        signals = dj.feed_signals(['https://mbaya.example/rss', 'https://nzuri.example/rss'], parse=parse)
        self.assertEqual(len(signals), 1)                         # nakala zinaondolewa
        self.assertNotIn('0712', signals[0]['text'])
        self.assertIn('[namba]', signals[0]['text'])

    def test_only_jamiitek_bot_questions_are_read(self):
        from apps.chatbot.models import KnowledgeGap
        bot = self.bot()
        KnowledgeGap.objects.create(bot=bot, question='Nimepoteza simu, nifanyeje? 0755123456',
                                    normalized='simu', times_asked=3)
        signals = dj.bot_signals()
        self.assertEqual(len(signals), 1)
        self.assertIn('Nimepoteza simu', signals[0]['text'])
        self.assertNotIn('0755123456', signals[0]['text'])

    def ai(self, *answers):
        replies = iter(json.dumps(a) for a in answers)
        return mock.patch('apps.news_blog._chat', side_effect=lambda *a, **k: next(replies))

    def test_run_makes_three_topics_a_locked_draft_and_a_task(self):
        with self.ai(TOPICS, ARTICLE):
            result = dj.run(force=True, feeds=['https://x.example/rss'],
                            parse=lambda u: _feed('Watu wanalalamika SMS za pesa kimakosa'), client=object())
        self.assertEqual(len(result['topics']), 3)
        post = result['post']
        self.assertEqual(post.status, 'draft')
        self.assertFalse(post.is_news)
        self.assertIn(EDITOR_MARKER, post.body)                  # haichapishiki bila kukaguliwa
        self.assertIn('TCRA', post.body)
        kazi = Kazi.objects.get(key__startswith='grace:jamii:')
        self.assertEqual(kazi.worker, 'grace')
        self.assertIn('Bando kuisha haraka', kazi.detail)
        self.assertIn(f'/admin/apps/blogpost/{post.pk}/change/', kazi.link)
        # mara moja kwa siku
        self.assertTrue(dj.already_ran_today())

    def test_locked_draft_cannot_be_published(self):
        from django.core.exceptions import ValidationError
        post = BlogPost(title='t', slug='t', body='<p>x</p>' + dj.editor_block(TOPICS['topics'][0]),
                        status='published')
        with self.assertRaises(ValidationError):
            post.full_clean()

    def test_no_signals_means_no_ai_call(self):
        with mock.patch('apps.news_blog._chat') as chat:
            result = dj.run(force=True, feeds=[], parse=lambda u: _feed(), client=object())
        self.assertEqual(result['skipped'], 'hakuna ishara (feeds zote zimeshindikana)')
        chat.assert_not_called()

    def test_runs_only_on_tuesday_and_friday(self):
        tuesday = timezone.make_aware(timezone.datetime(2026, 12, 22, 9, 0))
        wednesday = timezone.make_aware(timezone.datetime(2026, 12, 23, 9, 0))
        self.assertTrue(dj.is_desk_day(tuesday))
        self.assertFalse(dj.is_desk_day(wednesday))
