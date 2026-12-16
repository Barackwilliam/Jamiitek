"""Vionjo vya makala za blog (Grace) — maneno ya William, 16 Des 2026."""
import io
from datetime import timedelta
from unittest import mock

from django.utils import timezone

from apps.models import BlogPost

from . import actions, grace
from .models import Kazi
from .tests import FB_ENV, Base, _at, _fb_response

BODY = ('<p>Ijumaa jioni, daladala ya Posta kwenda Mbezi. Neema anafika Kimara, simu haipo.</p>'
        '<h2>Hatua ya kwanza</h2><p>Fungua iCloud&nbsp;Find.</p>')


class VionjoTests(Base):
    def setUp(self):
        super().setUp()
        BlogPost.objects.all().delete()   # makala za migrations zisiingilie

    def post(self, days_ago=0, **kw):
        fields = dict(title='Jinsi Ilivyokuwa Baada ya Kupoteza iPhone Yangu', slug='iphone-yangu',
                      excerpt='Kisa cha Neema na hatua za kuchukua.', body=BODY, status='published',
                      is_news=False, cover_image='https://www.jamiitek.com/static/images/blog/x.webp',
                      published_at=timezone.now() - timedelta(days=days_ago))
        fields.update(kw)
        return BlogPost.objects.create(**fields)

    def run_on(self, day):
        now = timezone.make_aware(timezone.datetime(day.year, day.month, day.day, 9, 0))
        with mock.patch.object(grace, 'VIONJO_FROM', day - timedelta(days=1)):
            return grace._vionjo(now)

    def test_each_new_article_gets_one_teaser_waiting_for_approval(self):
        post = self.post()
        ai_text = ('😰 Ijumaa jioni, daladala ya Posta kwenda Mbezi.\nNeema hana simu.\n'
                   'Ungejua cha kufanya? https://evil.example\n#iPhone #JamiiTek')
        with mock.patch('apps.wafanyakazi.ai.write', return_value=ai_text) as w:
            self.assertEqual(self.run_on(timezone.localdate()), 1)
            self.assertEqual(self.run_on(timezone.localdate()), 0)   # mara moja tu
        prompt = w.call_args_list[0].args[1]
        self.assertIn('Neema anafika Kimara', prompt)       # AI inasoma kisa chenyewe
        self.assertIn('usitoe hatua', prompt)
        self.assertNotIn('<p>', prompt)
        kazi = Kazi.objects.get(key=f'grace:kionjo:{post.pk}')
        self.assertEqual(kazi.channel, 'social')
        self.assertEqual(kazi.ref, f'blog:{post.pk}')
        self.assertEqual(kazi.status, Kazi.AWAITING)
        self.assertIn('👇 Soma makala kamili', kazi.draft)
        self.assertNotIn('evil.example', kazi.draft)
        self.assertNotIn('WhatsApp', kazi.draft)
        self.assertTrue(kazi.draft.endswith('🔗 https://www.jamiitek.com/blog/iphone-yangu/'))

    def test_news_and_old_articles_get_no_teaser(self):
        self.post(slug='habari', is_news=True)
        self.post(slug='zamani', days_ago=10)
        with mock.patch('apps.wafanyakazi.ai.write', return_value='x'):
            self.assertEqual(self.run_on(timezone.localdate()), 0)

    def test_articles_before_start_date_get_no_teaser(self):
        self.post()
        now = _at(9)
        with mock.patch.object(grace, 'VIONJO_FROM', timezone.localdate() + timedelta(days=1)):
            self.assertEqual(grace._vionjo(now), 0)

    def test_teaser_without_ai_uses_the_excerpt(self):
        post = self.post()
        with mock.patch('apps.wafanyakazi.ai.write', return_value=''):
            text = grace._teaser(post, 'https://www.jamiitek.com/blog/iphone-yangu/')
        self.assertIn('Kisa cha Neema', text)
        self.assertIn('Soma makala kamili', text)

    def test_daily_post_skips_articles_that_have_their_own_teaser(self):
        post = self.post()
        with mock.patch.object(grace, 'VIONJO_FROM', timezone.localdate() - timedelta(days=1)):
            self.assertIsNone(grace._blog(_at(9)))
        with mock.patch.object(grace, 'VIONJO_FROM', timezone.localdate() + timedelta(days=1)):
            self.assertEqual(grace._blog(_at(9))[0], f'blog:{post.pk}')

    def test_articles_shared_by_hand_get_nothing_more(self):
        self.post(slug='whatsapp-imedukuliwa-jinsi-ya-kuirudisha')
        with mock.patch('apps.wafanyakazi.ai.write', return_value='x'):
            self.assertEqual(self.run_on(timezone.localdate()), 0)
            self.assertIsNone(grace._blog(_at(9)))

    def test_plain_text_drops_html(self):
        text = grace._plain(BODY)
        self.assertIn('Fungua iCloud Find.', text)
        self.assertNotIn('<', text)


def _webp():
    from PIL import Image
    out = io.BytesIO()
    Image.new('RGB', (1200, 675), (10, 30, 80)).save(out, format='WEBP')
    return out.getvalue()


class TeaserInstagramTests(Base):
    """Kionjo bila picha yako: Facebook kadi ya link, Instagram jalada la makala (JPEG)."""

    def kazi(self):
        post = BlogPost.objects.create(title='WhatsApp Yangu Ilidukuliwa', slug='whatsapp', body='<p>x</p>',
                                       status='published', published_at=timezone.now(),
                                       cover_image='https://www.jamiitek.com/static/images/blog/w.webp')
        draft = ('📱 "Nimekutumia code yangu kimakosa."\n\n👇 Soma makala kamili kwenye link hapa chini'
                 '\n\n#WhatsApp #JamiiTek\n\n🔗 https://www.jamiitek.com/blog/whatsapp/')
        return Kazi.objects.create(worker='grace', key=f'grace:kionjo:{post.pk}', ref=f'blog:{post.pk}',
                                   title='Kionjo', channel='social', draft=draft,
                                   link='https://www.jamiitek.com/blog/whatsapp/', status=Kazi.AWAITING)

    def get(self, url, params=None, timeout=None):
        if url.endswith('.webp'):
            r = mock.Mock(status_code=200)
            r.content = _webp()
            return r
        if url.endswith('/503414790040106'):
            return _fb_response({'instagram_business_account': {'id': '1784'}})
        if url.endswith('/77'):
            return _fb_response({'images': [{'width': 1200, 'source': 'https://cdn.example/jalada.jpg'}]})
        return _fb_response({'status_code': 'FINISHED'})

    def post(self, url, data=None, files=None, timeout=None):
        if url.endswith('/feed'):
            return _fb_response({'id': '503414790040106_9'})
        if url.endswith('/photos'):
            return _fb_response({'id': '77'})
        if url.endswith('/1784/media'):
            return _fb_response({'id': 'c2'})
        return _fb_response({'id': 'ig2'})

    def test_teaser_goes_to_facebook_as_link_and_instagram_with_cover(self):
        kazi = self.kazi()
        with mock.patch.dict('os.environ', FB_ENV), \
                mock.patch('apps.wafanyakazi.facebook.requests.get', side_effect=self.get), \
                mock.patch('apps.wafanyakazi.facebook.requests.post', side_effect=self.post) as post:
            ok, message = actions.approve(kazi.pk)
        self.assertTrue(ok, message)
        self.assertIn('Na Instagram pia', message)
        calls = {c[0][0].rsplit('/', 1)[-1]: c[1] for c in post.call_args_list}
        self.assertEqual(calls['feed']['data']['link'], 'https://www.jamiitek.com/blog/whatsapp/')
        self.assertEqual(calls['photos']['data']['published'], 'false')    # jalada halionekani Facebook
        name, body, content_type = calls['photos']['files']['source']
        self.assertEqual(content_type, 'image/jpeg')
        self.assertTrue(body.startswith(b'\xff\xd8'))                      # JPEG kweli
        media = calls['media']['data']
        self.assertEqual(media['image_url'], 'https://cdn.example/jalada.jpg')
        self.assertIn('🌐 Soma makala kamili: www.jamiitek.com/blog', media['caption'])
        self.assertNotIn('http', media['caption'])

    def test_missing_cover_keeps_the_facebook_post(self):
        kazi = self.kazi()

        def get(url, params=None, timeout=None):
            if url.endswith('.webp'):
                return mock.Mock(status_code=404, content=b'')
            return self.get(url, params, timeout)

        with mock.patch.dict('os.environ', FB_ENV), \
                mock.patch('apps.wafanyakazi.facebook.requests.get', side_effect=get), \
                mock.patch('apps.wafanyakazi.facebook.requests.post', side_effect=self.post):
            ok, message = actions.approve(kazi.pk)
        self.assertTrue(ok, message)
        self.assertIn('Instagram haikufanikiwa', message)
        kazi.refresh_from_db()
        self.assertEqual(kazi.status, Kazi.SENT)
