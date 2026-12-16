"""apps/blog_seo.py: lugha ya makala na FAQ schema (hazihitaji DB)."""
from django.test import SimpleTestCase

from apps.blog_seo import faq_pairs, post_language

SW = ('<p>Hii ni makala ya Kiswahili kwa ajili ya watu wa Tanzania. Kama simu yako imepotea, '
      'fuata hatua hizi na usikate tamaa, kwa sababu kuna njia ya kujua ilipo na kujilinda.</p>' * 3)
EN = ('<p>This article explains how to build a website for your small business in Tanzania, '
      'what it costs and which mistakes to avoid when you hire a developer.</p>' * 3)


class BlogSeoTests(SimpleTestCase):
    def test_language(self):
        self.assertEqual(post_language(SW), 'sw')
        self.assertEqual(post_language(EN), 'en')
        self.assertEqual(post_language('<p>fupi</p>'), 'en')

    def test_faq_pairs(self):
        body = ('<h2>Utangulizi</h2><h3>Si swali</h3><p>Hii haiingii.</p>'
                '<h2>Maswali yanayoulizwa mara kwa mara</h2>'
                '<h3>Swali la kwanza?</h3><p>Jibu <strong>la kwanza</strong>.</p>'
                '<h3>Swali bila jibu?</h3>'
                '<h3>Swali la pili?</h3><p>Sehemu 1.</p><ul><li>Sehemu 2</li></ul>'
                '<h2>Mwisho</h2><h3>Haiingii?</h3><p>Hapana.</p>')
        self.assertEqual(faq_pairs(body), [
            ('Swali la kwanza?', 'Jibu la kwanza.'),
            ('Swali la pili?', 'Sehemu 1. Sehemu 2'),
        ])

    def test_no_faq(self):
        self.assertEqual(faq_pairs(EN), [])


class WhatsappPostTests(SimpleTestCase):
    def test_whatsapp_post_is_sw_with_faq(self):
        import importlib
        m = importlib.import_module('apps.migrations.0078_blog_whatsapp_imedukuliwa')
        self.assertEqual(post_language(m.BODY), 'sw')
        self.assertEqual(len(faq_pairs(m.BODY)), 10)
        self.assertLessEqual(len(m.POST['meta_title']), 70)
        self.assertLessEqual(len(m.POST['meta_description']), 170)
