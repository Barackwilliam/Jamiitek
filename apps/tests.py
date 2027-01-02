import json
import re
from unittest import mock

from django.core import mail
from django.test import TestCase, override_settings

from .models import WebsiteTemplate, WebsiteType, ProjectProposal


class NoPingMixin:
    """IndexNow isijaribu mtandao wakati wa tests (setUp pia inahifadhi templates)."""
    def setUp(self):
        p = mock.patch('apps.indexnow.ping')
        p.start()
        self.addCleanup(p.stop)
        super().setUp()


def _tpl(**kw):
    data = dict(name='Savanna Luxe', category='Tourism', description='A luxury safari website with tours and booking.',
                preview_html='<!doctype html><html><body><h1>Wild Tanzania</h1></body></html>')
    data.update(kw)
    return WebsiteTemplate.objects.create(**data)


class TemplateSeoTest(NoPingMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.tpl = _tpl()

    def test_slug_is_generated_unique_and_avoids_reserved_paths(self):
        self.assertEqual(self.tpl.slug, 'savanna-luxe')
        self.assertEqual(_tpl().slug, 'savanna-luxe-2')
        self.assertEqual(_tpl(name='Preview').slug, 'preview-template')
        self.assertEqual(self.tpl.get_absolute_url(), '/templates/savanna-luxe/')

    def test_detail_page_has_unique_meta_real_text_and_json_ld(self):
        r = self.client.get('/templates/savanna-luxe/')
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        self.assertIn('<title>Savanna Luxe — Safari &amp; Travel Website Template | JamiiTek</title>', html)
        self.assertIn('<link rel="canonical" href="https://www.jamiitek.com/templates/savanna-luxe/">', html)
        self.assertIn('<h1>Savanna Luxe', html)
        self.assertIn('Kwa Kiswahili', html)                 # maandishi ya Kiswahili pia
        self.assertIn('/builder/templates/%d/use/' % self.tpl.pk, html)
        self.assertIn('/proposals/?template=%d' % self.tpl.pk, html)
        blocks = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)]
        types = [b.get('@type') for b in blocks]
        for t in ('Product', 'BreadcrumbList', 'FAQPage'):
            self.assertIn(t, types)
        product = next(b for b in blocks if b.get('@type') == 'Product')
        self.assertEqual(product['offers'][0]['price'], '0')
        self.assertNotIn('aggregateRating', product)       # hakuna rating za kubuni

    def test_detail_page_shows_the_templates_own_sections_colours_and_fonts(self):
        html = ('<html><head><link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@700&display=swap">'
                '<style>body{color:#2b2118;background:#F3E9D6;font-family:"Jost",sans-serif}h1{color:#2b2118}'
                '@media(max-width:900px){a{b:1}}@media(max-width:600px){a{b:1}}</style></head><body>'
                '<section class="hero"><h1>Where the <em>Ancestors</em> Speak</h1></section>'
                '<section id="our-tours"><div>no heading</div></section><section><p>nothing</p></section>'
                '<section><h2>Plan Your Trip</h2><img src="a.jpg"></section></body></html>')
        tpl = _tpl(name='Heritage', preview_html=html)
        r = self.client.get(tpl.get_absolute_url())
        page = r.content.decode()
        # Sehemu: jina la kichwa, au id, na nafasi yake halisi (ya 3 haina jina, inarukwa)
        self.assertIn('data-i="0">Where the Ancestors Speak</button>', page)
        self.assertIn('data-i="1">Our Tours</button>', page)
        self.assertIn('data-i="3">Plan Your Trip</button>', page)
        self.assertNotIn('data-i="2"', page)
        self.assertIn('<b>4</b><span>designed sections</span>', page)
        a = r.context['anatomy']
        self.assertEqual(a['palette'][:2], ['#2b2118', '#f3e9d6'])
        self.assertEqual(a['fonts'], ['Playfair Display', 'Jost'])
        self.assertEqual(a['font_url'], 'https://fonts.googleapis.com/css2?family=Playfair+Display&display=swap')
        self.assertEqual((a['images'], a['breakpoints']), (1, 2))
        self.assertIn('id="studio"', page)
        # Maelezo kamili bado yapo kwenye maandishi ya ukurasa kwa Google
        self.assertIn(tpl.description, page)

    def test_detail_page_without_sections_still_has_the_studio(self):
        r = self.client.get('/templates/savanna-luxe/')
        page = r.content.decode()
        self.assertIn('st-wrap solo', page)
        self.assertNotIn('Design DNA', page)

    def test_raw_demo_is_cached_lazy_and_light(self):
        from django.core.cache import caches
        from django.test.utils import CaptureQueriesContext
        from django.db import connection
        caches['local'].clear()
        tpl = _tpl(name='Fast', preview_html='<html><body><img src="a.jpg"><img loading="eager" src="b.jpg"></body></html>')
        url = '/templates/preview/%d/raw/' % tpl.pk
        r = self.client.get(url)
        self.assertEqual(r['Cache-Control'], 'public, max-age=300')
        body = r.content.decode()
        self.assertIn('<img loading="lazy" decoding="async" src="a.jpg">', body)
        self.assertIn('<img loading="eager" src="b.jpg">', body)   # chaguo la mwandishi linaheshimiwa
        with CaptureQueriesContext(connection) as q:
            self.client.get(url)
        self.assertEqual(len(q), 0)                                  # mara ya pili: RAM, si Supabase
        # Template ikihifadhiwa demo mpya inaonekana mara moja
        tpl.preview_html = '<html><body>New</body></html>'
        tpl.save()
        self.assertIn('New', self.client.get(url).content.decode())
        # Ukurasa wa template hausafirishi HTML nzima ya demo (ziara ya kwanza tu inasoma
        # anatomia yake; baada ya hapo iko kwenye RAM)
        self.client.get(tpl.get_absolute_url())
        with CaptureQueriesContext(connection) as q:
            self.client.get(tpl.get_absolute_url())
        self.assertFalse(any('preview_html' in x['sql'] for x in q.captured_queries))
        tpl.is_active = False
        tpl.save()
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_preview_studio_shows_sections_prices_and_actions(self):
        from django.test.utils import CaptureQueriesContext
        from django.db import connection
        tpl = _tpl(name='Studio', preview_html='<html><body><section><h2>Our Rooms</h2></section></body></html>')
        url = '/templates/preview/%d/' % tpl.pk
        self.client.get(url)                                   # anatomia inaingia kwenye RAM
        with CaptureQueriesContext(connection) as q:
            r = self.client.get(url)
        page = r.content.decode()
        self.assertEqual(r.status_code, 200)
        self.assertIn('data-i="0">Our Rooms</button>', page)
        self.assertIn('/builder/templates/%d/use/' % tpl.pk, page)
        self.assertIn('/proposals/?template=%d' % tpl.pk, page)
        self.assertIn('<link rel="canonical" href="https://www.jamiitek.com%s">' % tpl.get_absolute_url(), page)
        self.assertFalse(any('preview_html' in x['sql'] for x in q.captured_queries))

    def test_promo_json_for_other_sites_and_drift_demo(self):
        from apps.public_cache import bump
        bump()
        r = self.client.get('/templates/promo.json')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r['Access-Control-Allow-Origin'], '*')
        rows = r.json()['templates']
        me = next(t for t in rows if t['name'] == self.tpl.name)
        self.assertEqual(me['raw'], 'http://testserver/templates/preview/%d/raw/' % self.tpl.pk)
        self.assertTrue(me['url'].startswith('http://testserver/templates/'))
        self.assertEqual(set(me), {'name', 'url', 'raw', 'a', 'b'})          # data ya umma tu
        raw = '/templates/preview/%d/raw/' % self.tpl.pk
        self.assertNotIn('requestAnimationFrame', self.client.get(raw).content.decode())
        drift = self.client.get(raw + '?drift=1')
        self.assertIn('requestAnimationFrame(step)', drift.content.decode())
        self.assertNotIn('X-Frame-Options', drift)                            # wILife inaweza kuiweka kwenye iframe

    def test_promo_phone_on_scroll_every_two_hours(self):
        from django.template import Context, Template
        html = Template('{% load template_promo %}{% template_promo %}').render(Context())
        self.assertIn('id="jtp" hidden', html)                       # haionekani hadi JS iamue
        self.assertIn('data-raw="/templates/preview/%d/raw/"' % self.tpl.pk, html)
        self.assertIn("localStorage.getItem(KEY)", html)            # mara moja kila saa 2 kwa browser
        self.assertIn('TTL = 2 * 60 * 60 * 1000', html)
        self.assertIn('href="/templates/%s/?utm_source=jamiitek' % self.tpl.slug, html)   # "Gusa kuitazama"
        self.assertIn('Website hii inauzwa', html)
        self.assertIn('Gusa kuitazama', html)
        self.assertIn("addEventListener('scroll', onScroll", html)   # inasubiri mtu aanze ku-scroll
        self.assertNotIn('setTimeout(show, 500)', html)
        self.assertIn("POS = 'jt_promo_pos'", html)                  # inaburutwa, upande unakumbukwa
        self.assertIn('.jtp.tuck .jtp-txt', html)                     # ikivutwa ukingoni inajificha nusu
        self.assertIn("window.addEventListener('click'", html)        # kuburuta hakufungui link wala loader
        self.assertIn('class="jtp-x"', html)
        # Bila template yenye demo hakuna tangazo kabisa
        WebsiteTemplate.objects.update(preview_html='')
        from apps.public_cache import bump
        bump()
        self.assertNotIn('jtp', Template('{% load template_promo %}{% template_promo %}').render(Context()))

    def test_buyer_sees_every_price_before_paying_in_one_language(self):
        from builder.models import BuilderPricing
        paid = _tpl(name='Paid Two', price=80000)
        urls = (paid.get_absolute_url(), '/templates/preview/%d/' % paid.pk, '/templates/')
        for url in urls:
            page = self.client.get(url).content.decode()
            for sw in ('Inauzwa', '>Bure<', '>Unahitaji tukutengenezee', 'Try it free'):   # lugha moja, kitufe kimoja
                self.assertNotIn(sw, page, f'{url}: {sw}')
            self.assertIn('Customize free', page, url)
        detail = self.client.get(paid.get_absolute_url()).content.decode()
        self.assertIn('Free to try — pay TSh 80,000 only when you publish.', detail)   # bei iko chini ya kitufe
        self.assertIn('Have us build it', detail)
        self.assertIn('Hosting included — no yearly fee', detail)     # ada ya mwaka = 0: hosting haiishi
        self.assertNotIn('From year 2', detail)

        # Ada ya mwaka ikiwekwa, inaonekana kila mahali KABLA ya kulipa — si mshangao mwaka ujao
        p = BuilderPricing.get(); p.yearly_hosting_price = 180000; p.remove_logo_price = 20000; p.save()
        detail = self.client.get(paid.get_absolute_url()).content.decode()
        self.assertIn('Pay once. First year of hosting included.', detail)
        self.assertIn('From year 2: TSh 15,000 a month (TSh 180,000 paid yearly) to stay online', detail)
        self.assertNotIn('No monthly fee', detail)
        faq = dict(self.client.get(paid.get_absolute_url()).context['faq'])
        self.assertIn('From the second year, hosting with JamiiTek is TSh 15,000 a month (TSh 180,000 paid yearly).', faq['How much does it cost?'])
        self.assertIn('host it somewhere else, you pay no hosting fee', faq['How much does it cost?'])
        self.assertIn('from year 2: TSh 15,000/month hosting', self.client.get(urls[1]).content.decode())
        self.assertIn('<b>1st year</b>hosting free', self.client.get('/templates/').content.decode())
        free = _tpl(name='Free Two', is_free=True)
        self.assertIn('Remove the logo later: TSh 20,000 once, then TSh 15,000 a month',
                      self.client.get(free.get_absolute_url()).content.decode())

    def test_two_ways_to_buy_side_by_side(self):
        from builder.models import BuilderPricing
        paid = _tpl(name='Two Ways', price=80000)
        page = self.client.get(paid.get_absolute_url()).content.decode()
        self.assertIn('Two ways to get Two Ways online', page)
        self.assertNotIn('mnunuzi analinganisha', page)                      # maoni ya template hayavuji kwenye ukurasa
        self.assertIn('<b>Do it yourself</b>', page)
        self.assertIn('<b>We build it for you</b>', page)
        self.assertIn('Free quote', page)                                    # ada ya kazi = 0: bei inakubaliwa
        self.assertIn('href="/proposals/?template=%d">Have us build it' % paid.pk, page)
        p = BuilderPricing.get(); p.build_fee = 100000; p.save()
        page = self.client.get(paid.get_absolute_url()).content.decode()
        self.assertIn('TSh 180,000<small>one time</small>', page)            # design + kazi, jumla moja
        self.assertIn('Design TSh 80,000 + our work TSh 100,000', page)
        self.assertIn('href="/templates/two-ways/build-for-me/">Have us build it', page)
        self.assertNotIn('Free quote', page)

    def test_sales_funnel_counts_people_not_bots_or_staff(self):
        from django.contrib.auth.models import User
        from apps.models import TemplateFunnel
        tpl = _tpl(name='Funnel One', price=80000)
        browser = 'Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/126 Mobile Safari/537.36'
        self.client.get(tpl.get_absolute_url(), HTTP_USER_AGENT=browser)
        self.client.get(tpl.get_absolute_url(), HTTP_USER_AGENT=browser)
        self.client.get(tpl.get_absolute_url(), HTTP_USER_AGENT='Mozilla/5.0 (compatible; Googlebot/2.1)')
        self.client.get(tpl.get_absolute_url())                               # hakuna user agent
        staff = User.objects.create_user('mhariri', password='x', is_staff=True)
        self.client.force_login(staff)
        self.client.get(tpl.get_absolute_url(), HTTP_USER_AGENT=browser)
        self.assertEqual(TemplateFunnel.objects.get(template=tpl).views, 2)

    def test_funnel_shows_in_templates_admin(self):
        from django.contrib.auth.models import User
        from django.utils import timezone
        from apps.models import TemplateFunnel
        tpl = _tpl(name='Admin Funnel', price=80000)
        TemplateFunnel.objects.create(template=tpl, day=timezone.localdate(), views=50, tries=10, checkouts=4, paid=1)
        TemplateFunnel.objects.create(template=tpl, day=timezone.localdate() - timezone.timedelta(days=40), views=999)
        admin_user = User.objects.create_superuser('mmiliki', 'm@example.com', 'x')
        self.client.force_login(admin_user)
        with mock.patch.dict('os.environ', {'STAFF_2FA_REQUIRED': 'false'}):
            page = self.client.get('/admin/apps/websitetemplate/').content.decode()
        self.assertIn('50 views → 10 tried (20%) → 4 at checkout (40%) → 1 paid (25%)', page)   # siku 40 hazihesabiwi

    def test_market_card_leads_to_the_template_page(self):
        tpl = _tpl(name='Card One', price=80000)
        market = self.client.get('/templates/').content.decode()
        self.assertIn(f'<a class="mk-btn p" href="{tpl.get_absolute_url()}">View template</a>', market)
        self.assertIn('Have us build it', market)

    def test_price_badge_free_or_one_time_and_no_old_plans(self):
        paid = _tpl(name='Paid One', price=80000)
        free = _tpl(name='Free One', is_free=True, price=50000)
        self.assertEqual(paid.price_label, 'TSh 80,000 · one-time')
        self.assertEqual(free.price_label, 'Free')               # tiki ya Free inashinda bei
        self.assertEqual(_tpl(name='No Price').price_label, 'Free')
        market = self.client.get('/templates/').content.decode()
        self.assertIn('TSh 80,000 · one-time', market)
        self.assertIn('>Free<', market)
        for url in (paid.get_absolute_url(), '/templates/preview/%d/' % paid.pk, '/templates/'):
            page = self.client.get(url).content.decode()
            self.assertNotIn('Source code', page)
            self.assertNotIn('Hosted plan', page)
            self.assertNotIn('Hosted —', page)
            for old in ('Get it on WhatsApp', 'Buy on WhatsApp', 'Choose Hosted', 'orderNow'):   # hakuna kununua kupitia WhatsApp
                self.assertNotIn(old, page)
            self.assertIn('Customize free', page)
        detail = self.client.get(paid.get_absolute_url()).content.decode()
        self.assertIn('Have us build it', detail)
        self.assertIn('TSh 80,000<small>one time</small>', detail)
        blocks = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', detail, re.S)]
        product = next(b for b in blocks if b.get('@type') == 'Product')
        self.assertEqual([o['price'] for o in product['offers']], ['80000'])

    def test_inactive_or_unknown_template_is_404(self):
        _tpl(name='Hidden', is_active=False)
        self.assertEqual(self.client.get('/templates/hidden/').status_code, 404)
        self.assertEqual(self.client.get('/templates/nope/').status_code, 404)

    def test_old_urls_still_work_and_point_google_to_the_new_page(self):
        r = self.client.get(f'/templates/preview/{self.tpl.pk}/')
        self.assertContains(r, '<link rel="canonical" href="https://www.jamiitek.com/templates/savanna-luxe/">', html=False)
        raw = self.client.get(f'/templates/preview/{self.tpl.pk}/raw/')
        self.assertEqual(raw['X-Robots-Tag'], 'noindex, follow')

    def test_category_page_and_crawlable_chips(self):
        _tpl(name='Mama Lishe', category='restaurant')
        r = self.client.get('/templates/c/tourism/')
        self.assertContains(r, 'Safari &amp; Travel Website Templates')
        self.assertContains(r, 'Savanna Luxe')
        self.assertNotContains(r, 'Mama Lishe</a></h3>')
        self.assertContains(r, '"@type": "ItemList"')
        self.assertEqual(self.client.get('/templates/c/unknown/').status_code, 404)
        m = self.client.get('/templates/')
        self.assertContains(m, 'href="/templates/c/restaurant/"')
        self.assertContains(m, 'href="/templates/savanna-luxe/"')

    def test_sitemap_llms_and_robots(self):
        sm = self.client.get('/sitemap.xml').content.decode()
        self.assertIn('/templates/savanna-luxe/', sm)
        self.assertIn('/templates/c/tourism/', sm)
        self.assertIn('/templates/</loc>', sm)
        llms = self.client.get('/llms.txt').content.decode()
        self.assertIn('# JamiiTek', llms)
        self.assertIn('[Savanna Luxe — safari & travel website template](https://www.jamiitek.com/templates/savanna-luxe/)', llms)
        robots = self.client.get('/robots.txt').content.decode()
        self.assertIn('User-agent: GPTBot', robots)
        self.assertIn('llms.txt', robots)
        # Kurasa zenye noindex zisizuiwe, la sivyo Google haioni noindex
        self.assertNotIn('Disallow: /portal/', robots)
        self.assertNotIn('/raw/', robots)
        self.assertIn('Disallow: /manage/', robots)
        self.assertEqual(self.client.get('/portal/register/')['X-Robots-Tag'], 'noindex, follow')

    def test_saving_a_template_pings_indexnow(self):
        with mock.patch('apps.indexnow.ping') as ping:
            self.tpl.save()
        self.assertIn('/templates/savanna-luxe/', ping.call_args[0][0])


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class ProposalFlowTest(NoPingMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.tpl = _tpl()
        self.wt = WebsiteType.objects.create(name='Company Profile', description='For companies', icon='fas fa-briefcase')

    def test_step_one_links_templates_and_proposal(self):
        r = self.client.get('/proposals/')
        self.assertContains(r, 'We’ll design it for you')
        self.assertContains(r, f'/proposals/form/{self.wt.pk}/')
        self.assertContains(r, f'/proposals/?template={self.tpl.pk}')
        r = self.client.get(f'/proposals/?template={self.tpl.pk}')
        self.assertContains(r, 'Your starting design')
        self.assertContains(r, f'/proposals/form/{self.wt.pk}/?template={self.tpl.pk}')

    def test_submitting_a_proposal_emails_jamiitek_and_confirms(self):
        from .forms import DynamicProposalForm
        form = DynamicProposalForm(self.wt.name)
        data = {'reference_template': self.tpl.pk}
        for name, field in form.fields.items():
            if name == 'turnstile':
                continue
            if name == 'client_email':
                data[name] = 'asha@example.com'
            elif getattr(field, 'choices', None):
                data[name] = [str(field.choices[0][0])] if field.widget.allow_multiple_selected else str(field.choices[0][0])
            else:
                data[name] = 'Asha' if name.startswith('client_') else 'Some text'
        with mock.patch('threading.Thread') as T:
            T.side_effect = lambda target, daemon: mock.Mock(start=target)
            r = self.client.post(f'/proposals/form/{self.wt.pk}/', data)
        p = ProjectProposal.objects.get()
        self.assertRedirects(r, f'/proposals/preview/{p.pk}/?sent=1')
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(f'JT-{p.pk}', mail.outbox[0].subject)
        self.assertIn('Savanna Luxe', mail.outbox[0].alternatives[0][0])
        self.assertEqual(p.requirements['reference_template']['preview_url'], '/templates/savanna-luxe/')
        self.assertContains(self.client.get(r['Location']), 'Sent to JamiiTek')


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class NewsletterTest(TestCase):
    """Fomu ya footer ilituma email peke yake kwenda /contact/ na kupata
    "Please fill in all fields". Sasa ina njia yake."""
    url = '/newsletter/subscribe/'

    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def post(self, email, **extra):
        data = {'email': email, 'nt': '3500'}
        data.update(extra.pop('data', {}))
        return self.client.post(self.url, data, HTTP_X_REQUESTED_WITH='XMLHttpRequest', **extra)

    def test_subscriber_is_saved_and_gets_the_welcome_email_not_the_owner(self):
        from .models import NewsletterSubscriber
        r = self.post('Neema@Biashara.co.tz')
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()['ok'])
        self.assertTrue(NewsletterSubscriber.objects.filter(email='neema@biashara.co.tz').exists())
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['neema@biashara.co.tz'])         # kwa aliyejiandikisha, si info@
        self.assertIn('subscribed', mail.outbox[0].subject)
        self.post('neema@biashara.co.tz')
        self.assertEqual(len(mail.outbox), 1)                                  # mara ya pili: hakuna barua nyingine
        self.assertEqual(NewsletterSubscriber.objects.count(), 1)

    def test_invalid_email_rejected(self):
        r = self.client.post(self.url, {'email': 'si-email'}, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(r.status_code, 400)
        self.assertFalse(r.json()['ok'])
        self.assertEqual(len(mail.outbox), 0)

    def test_without_js_redirects_back_with_status(self):
        r = self.client.post(self.url, {'email': 'juma@example.com', 'nt': '3000'}, HTTP_REFERER='http://testserver/About/?x=1')
        self.assertRedirects(r, '/About/?subscribed=ok#site-footer', fetch_redirect_response=False)

    def test_foreign_referer_is_not_followed(self):
        r = self.client.post(self.url, {'email': 'juma@example.com'}, HTTP_REFERER='https://evil.example/')
        self.assertEqual(r['Location'], '/?subscribed=ok#site-footer')

    def test_honeypot_drops_silently(self):
        r = self.client.post(self.url, {'email': 'bot@spam.com', 'company_website': 'x'}, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertTrue(r.json()['ok'])
        self.assertEqual(len(mail.outbox), 0)

    def test_get_redirects_home(self):
        self.assertRedirects(self.client.get(self.url), '/', fetch_redirect_response=False)

    # ── Kinga ya bot (Des 2026: bot ilijaza mamia ya email) ──
    def _saved(self):
        from .models import NewsletterSubscriber
        return NewsletterSubscriber.objects.count()

    def test_bila_js_haihifadhi(self):
        r = self.client.post(self.url, {'email': 'bot1@example.com', 'nt': '5000'})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self._saved(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_haraka_mno_au_bila_muda_haihifadhi(self):
        self.assertTrue(self.post('bot2@example.com', data={'nt': '300'}).json()['ok'])
        self.client.post(self.url, {'email': 'bot3@example.com'}, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(self._saved(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_ip_moja_inazuiwa_baada_ya_3(self):
        for i in range(5):
            self.assertTrue(self.post(f'mtu{i}@example.com').json()['ok'])
        self.assertEqual(self._saved(), 3)

    def test_kikomo_cha_jumla_kwa_saa(self):
        for i in range(25):
            self.post(f'p{i}@example.com', REMOTE_ADDR=f'10.0.0.{i}')
        self.assertEqual(self._saved(), 20)


class SpotlightTest(TestCase):
    """JamiiTek Spotlight: makala 1 kuhusu JamiiTek Jumatatu/Jumatano/Jumamosi."""

    def setUp(self):
        from datetime import datetime
        from django.utils import timezone as tz
        self.monday = tz.make_aware(datetime(2026, 10, 5, 6, 0))     # Jumatatu
        self.tuesday = tz.make_aware(datetime(2026, 10, 6, 6, 0))    # Jumanne
        self.n = 0

    def _fake_write(self, titles):
        it = iter(titles)
        def write(topic_name, facts, angle_text, previous, avoid):
            self.n += 1
            t = next(it)
            return True, {'title': t, 'slug': t.lower().replace(' ', '-'), 'excerpt': 'x', 'body': '<p>Body</p>',
                          'meta_title': t[:60], 'meta_description': 'd', 'focus_keyword': 'k', 'tags': 'a'}
        return write

    def _run(self, when, titles, **kw):
        from apps import spotlight_blog as sb
        with mock.patch.object(sb.timezone, 'localtime', return_value=when), \
             mock.patch('django.utils.timezone.now', return_value=when), \
             mock.patch.object(sb, 'write', side_effect=self._fake_write(titles)), \
             mock.patch('apps.news_blog.unsplash_cover', return_value=''):
            return sb.run(**kw)

    def test_only_on_spotlight_days(self):
        r = self._run(self.tuesday, ['Should not be written'])
        self.assertEqual(r['created'], [])
        self.assertIn('not a spotlight day', r['skipped'])
        self.assertEqual(self.n, 0)

    def test_writes_one_draft_on_monday_then_stops(self):
        r = self._run(self.monday, ['How JamiiBot Answers Customers at 2am'])
        self.assertEqual(len(r['created']), 1)
        post = r['created'][0]
        self.assertEqual(post.status, 'draft')
        self.assertEqual(post.category.slug, 'jamiitek-spotlight')
        self.assertTrue(post.source_name.startswith('spotlight:'))
        again = self._run(self.monday, ['Another One'])
        self.assertEqual(again['created'], [])
        self.assertEqual(again['skipped'], 'already wrote today')

    def test_topic_and_angle_never_repeat(self):
        from apps.models import BlogPost
        keys = set()
        heads = ['How JamiiBot Answers Customers at 2am', 'Choosing Between .co.tz and .com',
                 'Five Mistakes Shops Make With Their First Website', 'Inside Our Daily Backup Routine',
                 'What Safari Companies Need From a Booking Page', 'Mobile Money Checkout Explained Simply']
        for i in range(6):
            r = self._run(self.monday, [heads[i]], force=True)
            self.assertEqual(len(r['created']), 1, r)
            keys.add(r['created'][0].source_name)
        self.assertEqual(len(keys), 6)
        self.assertEqual(BlogPost.objects.filter(source_name__startswith='spotlight:').count(), 6)

    def test_similar_title_is_rejected_and_retried(self):
        from apps.models import BlogPost
        BlogPost.objects.create(title='Why Every Dar Shop Needs a WhatsApp Bot', slug='why-bot',
                                excerpt='x', body='<p>x</p>')
        r = self._run(self.monday, ['Why every Dar shop needs a WhatsApp bot!',
                                    'Five Questions Shop Owners Ask About Online Orders'])
        self.assertEqual(self.n, 2)
        self.assertEqual(r['created'][0].title, 'Five Questions Shop Owners Ask About Online Orders')

    def test_gives_up_without_unique_title(self):
        from apps.models import BlogPost
        BlogPost.objects.create(title='Same Title', slug='same', excerpt='x', body='<p>x</p>')
        r = self._run(self.monday, ['Same Title', 'same title', 'Same  Title.'])
        self.assertEqual(r['created'], [])
        self.assertEqual(self.n, 3)

    def test_autopublish_flag(self):
        with mock.patch.dict('os.environ', {'SPOTLIGHT_AUTOPUBLISH': '1'}):
            r = self._run(self.monday, ['A Practical Guide to .co.tz Domains'])
        self.assertEqual(r['created'][0].status, 'published')


class SiteSeoTest(NoPingMixin, TestCase):
    """SEO ya kurasa kuu: hakuna rating za kubuni, /bot/ ina canonical na schema."""

    def _ld(self, html):
        out = []
        for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
            j = json.loads(b)
            out.extend(j if isinstance(j, list) else [j])
        return out

    def test_no_fake_ratings_anywhere(self):
        for url in ('/', '/bot/', '/service/', '/About/', '/contact/', '/get-started/'):
            html = self.client.get(url).content.decode()
            self.assertNotIn('aggregateRating', html, url)

    def test_bot_landing_has_canonical_og_and_schema(self):
        html = self.client.get('/bot/').content.decode()
        self.assertIn('<link rel="canonical" href="https://www.jamiitek.com/bot/">', html)
        self.assertIn('property="og:image"', html)
        types = [b.get('@type') for b in self._ld(html)]
        self.assertIn('SoftwareApplication', types)
        self.assertIn('BreadcrumbList', types)

    def test_key_pages_have_schema_and_tanzania_titles(self):
        for url, kind in (('/About/', 'AboutPage'), ('/contact/', 'ContactPage'), ('/get-started/', 'FAQPage')):
            html = self.client.get(url).content.decode()
            self.assertIn(kind, [b.get('@type') for b in self._ld(html)], url)
            title = re.search(r'<title>(.*?)</title>', html, re.S).group(1)
            self.assertIn('Tanzania', title, url)

    def test_sitemap_lists_get_started_once_and_service_once(self):
        xml = self.client.get('/sitemap.xml').content.decode()
        locs = [re.sub(r'^https?://[^/]+', '', u) for u in re.findall(r'<loc>([^<]*)</loc>', xml)]
        self.assertIn('/get-started/', locs)
        self.assertEqual(locs.count('/service/'), 1)


class SeoAuditFixesTest(NoPingMixin, TestCase):
    """Marekebisho ya ukaguzi wa SEO: domain rasmi, canonical, noindex, alt, viungo."""

    def setUp(self):
        super().setUp()
        from django.core.cache import cache
        cache.clear()
        self.addCleanup(cache.clear)

    def test_sitemaps_and_robots_use_the_canonical_domain_only(self):
        # onrender.com sasa inaelekezwa www (CanonicalHostMiddleware); sitemap ya www ndiyo rasmi
        self.assertEqual(self.client.get('/sitemap.xml', HTTP_HOST='jamiitek.onrender.com').status_code, 301)
        xml = self.client.get('/sitemap.xml', HTTP_HOST='www.jamiitek.com').content.decode()
        locs = re.findall(r'<loc>([^<]*)</loc>', xml)
        self.assertTrue(locs)
        self.assertTrue(all(u.startswith('https://www.jamiitek.com/') for u in locs), locs)
        self.assertIn('https://www.jamiitek.com/builder/ai/', locs)
        self.assertIn('https://www.jamiitek.com/chatbot/privacy-policy/', locs)
        self.assertNotIn('https://www.jamiitek.com/company-profile/', locs)   # hakuna profile hai
        # Kurasa za kudumu hazina lastmod ya "leo" ya kubuni
        home = re.search(r'<url><loc>https://www.jamiitek.com/</loc>(.*?)</url>', xml, re.S).group(1)
        self.assertNotIn('<lastmod>', home)
        robots = self.client.get('/robots.txt', HTTP_HOST='www.jamiitek.com').content.decode()
        self.assertIn('Sitemap: https://www.jamiitek.com/sitemap.xml', robots)

    def test_company_profile_link_only_when_profile_exists(self):
        from apps.models import CompanyProfile
        self.assertNotContains(self.client.get('/'), '/company-profile/')
        CompanyProfile.objects.create(is_active=True)
        from django.core.cache import cache
        cache.clear()
        self.assertContains(self.client.get('/'), '/company-profile/')
        self.assertEqual(self.client.get('/company-profile/').status_code, 200)

    def test_standalone_pages_have_canonical_and_social_tags(self):
        for url in ('/chatbot/register/?plan=pro', '/chatbot/privacy-policy/', '/builder/ai/'):
            html = self.client.get(url).content.decode()
            path = url.split('?')[0]
            self.assertIn(f'<link rel="canonical" href="https://www.jamiitek.com{path}">', html, url)
            self.assertIn('property="og:title"', html, url)
            self.assertIn('name="twitter:card"', html, url)
            self.assertIn('name="description"', html, url)
        login = self.client.get('/chatbot/login/').content.decode()
        self.assertIn('<meta name="robots" content="noindex, follow">', login)

    def test_old_base_twitter_image_and_non_blocking_fonts(self):
        html = self.client.get('/templates/').content.decode()
        self.assertIn('name="twitter:image"       content="https://www.jamiitek.com/static/images/og-image.jpg"', html)
        self.assertNotIn('/static/images.jpg', html)
        self.assertNotIn('family=Orbitron:wght@700;800&family=Exo+2:wght@400;500;600;700&family=Space+Mono:wght@400;700&display=swap" rel="stylesheet"', html)

    def test_article_images_get_alt_and_lazy_loading(self):
        from apps.templatetags.blog_extras import img_seo
        out = img_seo('<p><img src="/a.jpg"><img src="/b.jpg" alt="Ramani" loading="eager"></p>', 'Bei ya "website"')
        self.assertIn('<img src="/a.jpg" alt="Bei ya &quot;website&quot;" loading="lazy" decoding="async">', out)
        self.assertIn('alt="Ramani" loading="eager" decoding="async"', out)

    def test_titles_and_descriptions_stay_within_search_limits(self):
        WebsiteType.objects.create(name='E-commerce')
        for url in ('/service/', '/proposals/', '/templates/'):
            html = self.client.get(url).content.decode()
            title = re.search(r'<title>(.*?)</title>', html, re.S).group(1).strip()
            desc = re.search(r'<meta name="description" content="([^"]*)"', html).group(1)
            self.assertLessEqual(len(title), 65, (url, title))
            self.assertLessEqual(len(desc), 165, (url, desc))


class OneAccountTest(NoPingMixin, TestCase):
    """Akaunti moja: Web Builder ↔ Client Portal ↔ JamiiBot (apps/accounts_link.py)."""

    def setUp(self):
        super().setUp()
        from django.contrib.auth.models import User
        self.user = User.objects.create_user('neema', 'neema@example.com', 'Kilimo2026!')

    def test_builder_account_signs_in_to_client_portal(self):
        from apps.models import Client
        r = self.client.post('/portal/login/', {'username': 'neema', 'password': 'Kilimo2026!'})
        self.assertRedirects(r, '/portal/', fetch_redirect_response=False)
        c = Client.objects.get(user=self.user)
        self.assertEqual(c.email, 'neema@example.com')
        self.assertEqual(self.client.get('/portal/').status_code, 200)

    def test_portal_bot_promo_shows_the_real_plan_prices(self):
        # Bei za JamiiBot kwenye dashboard ya portal zinatoka database, si namba zilizoandikwa kwenye template
        from apps.chatbot.models import SubscriptionPlan
        SubscriptionPlan.objects.all().delete()
        for i, (name, price) in enumerate((('Starter', 5000), ('Business', 10000), ('Enterprise', 15000))):
            SubscriptionPlan.objects.create(name=name, slug=name.lower(), price_tzs=price, msg_limit=0, sort_order=i)
        self.client.force_login(self.user)
        html = self.client.get('/portal/').content.decode()
        for price in ('5,000', '10,000', '15,000'):
            self.assertIn(f'<div class="pplan-price">{price}</div>', html)
        for old in ('15K', '30K', '60K'):
            self.assertNotIn(f'>{old}<', html)

    def test_portal_login_accepts_email_and_blocks_external_next(self):
        r = self.client.post('/portal/login/', {'username': 'NEEMA@example.com', 'password': 'Kilimo2026!',
                                                'next': '//evil.example/x'})
        self.assertRedirects(r, '/portal/', fetch_redirect_response=False)

    def test_builder_account_signs_in_to_jamiibot(self):
        from apps.chatbot.models import ChatbotClient
        r = self.client.post('/chatbot/login/', {'username': 'neema@example.com', 'password': 'Kilimo2026!'})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(ChatbotClient.objects.filter(user=self.user).exists())

    def test_already_signed_in_goes_straight_to_bot(self):
        self.client.force_login(self.user)
        r = self.client.get('/chatbot/login/')
        self.assertRedirects(r, '/chatbot/dashboard/', fetch_redirect_response=False)

    def test_switcher_on_all_three_apps(self):
        self.client.force_login(self.user)
        for url in ('/portal/', '/builder/'):
            html = self.client.get(url).content.decode()
            self.assertIn('Switch app', html, url)
            for href in ('href="/portal/"', 'href="/chatbot/dashboard/"', 'href="/builder/"'):
                self.assertIn(href, html, url)
            # Ni mstari mmoja unaofunguka (details), si orodha ndefu iliyo wazi
            self.assertIn('<details class="apsw" data-apsw', html, url)
            self.assertNotIn('<details class="apsw" data-apsw open', html, url)

    def test_switcher_is_flat_inside_phone_popup(self):
        """Ndani ya popup ya "⇄ Apps" ya simu, orodha inaonekana moja kwa moja (bila kubonyeza mara mbili)."""
        from django.template.loader import render_to_string
        html = render_to_string('includes/app_switcher.html', {'current': 'builder', 'flat': 1})
        self.assertIn('apsw--flat', html)
        self.assertNotIn('<details', html)
        self.assertIn('aria-current="page"', html)
        compact = render_to_string('includes/app_switcher.html', {'current': 'bot'})
        self.assertIn('Current: JamiiBot', compact)
        self.assertEqual(compact.count('<a class="apsw__i'), 3)


class SecurityHardeningTest(TestCase):
    """Kufunga login baada ya makosa mengi, headers, na `next` salama."""

    def setUp(self):
        from django.contrib.auth.models import User
        from django.core.cache import cache
        cache.clear()
        self.user = User.objects.create_user('mlinzi', 'mlinzi@example.com', 'Sahihi-Kabisa-2026')

    def _portal(self, password, **extra):
        return self.client.post('/portal/login/', {'username': 'mlinzi', 'password': password, **extra})

    def test_account_locks_after_five_failures_even_with_right_password(self):
        for _ in range(5):
            self._portal('kosa')
        r = self._portal('Sahihi-Kabisa-2026')
        self.assertContains(r, 'Too many failed sign-in attempts')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_lock_applies_to_every_login_page(self):
        for _ in range(5):
            self._portal('kosa')
        r = self.client.post('/builder/login/', {'username': 'mlinzi', 'password': 'Sahihi-Kabisa-2026'})
        self.assertContains(r, 'Too many failed sign-in attempts')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_success_resets_counter(self):
        for _ in range(4):
            self._portal('kosa')
        self._portal('Sahihi-Kabisa-2026')
        self.client.logout()
        for _ in range(4):
            self._portal('kosa')
        self._portal('Sahihi-Kabisa-2026')
        self.assertIn('_auth_user_id', self.client.session)

    def test_portal_next_rejects_external_redirect(self):
        for bad in ('//evil.com', '/\\evil.com', 'https://evil.com/'):
            self.client.logout()
            r = self._portal('Sahihi-Kabisa-2026', next=bad)
            self.assertEqual(r.status_code, 302)
            self.assertEqual(r['Location'], '/portal/', bad)

    def test_security_headers_present(self):
        r = self.client.get('/')
        self.assertIn('camera=()', r['Permissions-Policy'])
        self.assertIn("object-src 'none'", r['Content-Security-Policy'])

    def test_private_pages_not_cached_for_signed_in_users(self):
        self._portal('Sahihi-Kabisa-2026')
        r = self.client.get('/portal/')
        self.assertIn('no-store', r.get('Cache-Control', ''))


class StaffDeviceLockoutTest(TestCase):
    """Staff: makosa 3 kwenye kifaa kimoja → login kwenye kifaa hicho imefungwa dakika 30."""

    def setUp(self):
        import secrets
        from django.contrib.auth.models import User
        from django.core.cache import cache
        cache.clear()
        self.pw = secrets.token_urlsafe(16)
        self.wrong = secrets.token_urlsafe(10)              # nywila mbaya, si thabiti
        self.staff = User.objects.create_user('mkuu', 'mkuu@example.com', self.pw, is_staff=True)
        self.client.get('/manage/login/')                     # kifaa kinapata cookie yake

    def _staff(self, password, client=None):
        return (client or self.client).post('/manage/login/', {'username': 'mkuu', 'password': password})

    def test_login_page_gives_the_device_a_cookie(self):
        from .security import DEVICE_COOKIE
        self.assertTrue(self.client.cookies.get(DEVICE_COOKIE).value)

    def test_third_wrong_attempt_locks_this_device_even_for_the_right_password(self):
        self._staff(self.wrong); self._staff(self.wrong)
        self.assertContains(self._staff(self.wrong), 'Too many failed sign-in attempts')
        r = self._staff(self.pw)
        self.assertContains(r, 'Too many failed sign-in attempts')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_messages_do_not_explain_the_lock(self):
        # Mshambulizi asijue kwamba ni kifaa tu kilichofungwa, wala amebaki na majaribio mangapi
        import re
        pages = [self._staff(self.wrong), self._staff(self.wrong), self._staff(self.wrong), self._staff(self.pw)]
        for r in pages:
            msg = re.search(r'class="msg"[^>]*>(.*?)</div>', r.content.decode(), re.S).group(1).lower()
            for leak in ('device', 'attempt left', 'attempts left', 'minute'):
                self.assertNotIn(leak, msg)

    def test_other_device_of_the_same_staff_still_signs_in(self):
        from django.test import Client
        from .security import DEVICE_COOKIE
        for _ in range(3):
            self._staff(self.wrong)
        other = Client()
        other.cookies[DEVICE_COOKIE] = 'kifaa-kingine'
        r = self._staff(self.pw, client=other)
        self.assertEqual(r.status_code, 302)
        self.assertIn('_auth_user_id', other.session)

    def test_device_unlocks_after_30_minutes(self):
        import time
        for _ in range(3):
            self._staff(self.wrong)
        later = time.time() + 31 * 60
        with mock.patch('apps.security.time.time', return_value=later):
            r = self._staff(self.pw)
        self.assertEqual(r.status_code, 302)
        self.assertIn('_auth_user_id', self.client.session)

    def test_success_resets_the_device_counter(self):
        self._staff(self.wrong); self._staff(self.wrong)
        self._staff(self.pw)
        self.client.logout()
        self._staff(self.wrong); self._staff(self.wrong)
        self.assertEqual(self._staff(self.pw).status_code, 302)

    def test_staff_account_is_device_locked_on_the_client_portal_too(self):
        for _ in range(3):
            self.client.post('/portal/login/', {'username': 'mkuu', 'password': self.wrong})
        r = self.client.post('/portal/login/', {'username': 'mkuu', 'password': self.pw})
        self.assertContains(r, 'Too many failed sign-in attempts')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_password_reset_clears_the_lock_on_this_device(self):
        from .security import clear_staff_device_lock, staff_device_locked_until
        for _ in range(3):
            r = self._staff(self.wrong)
        req = r.wsgi_request
        self.assertTrue(staff_device_locked_until(req, 'mkuu'))
        clear_staff_device_lock(req, 'mkuu')
        self.assertEqual(self._staff(self.pw).status_code, 302)


class SecurityFixesTest(NoPingMixin, TestCase):
    """Matundu yaliyogunduliwa kwenye ukaguzi wa usalama — yasirudi."""

    def setUp(self):
        super().setUp()
        from django.core.cache import cache
        from django.contrib.auth.models import User
        from apps.chatbot.models import BotConfig, BotSubscription, ChatbotClient, SubscriptionPlan
        cache.clear()
        plans = list(SubscriptionPlan.objects.filter(is_active=True).order_by('price_tzs'))
        self.cheap, self.dear = plans[0], plans[-1]
        self.user = User.objects.create_user('duka', 'd@x.com', 'Sahihi-Kabisa-2026')
        cl = ChatbotClient.objects.create(user=self.user, full_name='Mama Duka',
                                          business_name='Duka', email='d@x.com')
        self.bot = BotConfig.objects.create(client=cl, bot_name='DukaBot', business_name='Duka',
                                            status='active', is_active=True,
                                            owner_whatsapp='255754111225')
        self.sub = BotSubscription.objects.create(bot=self.bot, plan=self.cheap, status='active')

    # ── JamiiBot ──
    def test_is_owner_needs_nine_digits(self):
        self.assertFalse(self.bot.is_owner('5'))
        self.assertFalse(self.bot.is_owner('w5'))
        self.assertTrue(self.bot.is_owner('255754111225'))

    def test_web_chat_visitor_cannot_run_owner_commands(self):
        from apps.chatbot import handoff
        with mock.patch.object(handoff, 'handle_owner_command', return_value=True) as cmd, \
                mock.patch('apps.chatbot.views.ai_engine', create=True):
            self.client.post(f'/chatbot/web/{self.bot.id}/', json.dumps(
                {'visitor': '255754111225', 'message': 'orodha'}), content_type='application/json')
        cmd.assert_not_called()

    def test_meta_webhook_rejects_unsigned_post(self):
        body = json.dumps({'entry': [{'changes': [{'value': {'messages': [
            {'from': '255700000000', 'id': 'x', 'type': 'text', 'text': {'body': 'hi'}}]}}]}]})
        with mock.patch('apps.chatbot.views._process_message') as pm:
            r = self.client.post(f'/chatbot/webhook/{self.bot.id}/', body, content_type='application/json')
            r2 = self.client.post('/chatbot/webhook/', body, content_type='application/json')
        self.assertEqual((r.status_code, r2.status_code), (403, 403))
        pm.assert_not_called()

    def test_meta_webhook_accepts_valid_signature(self):
        import hashlib, hmac
        body = b'{"entry": []}'
        sig = 'sha256=' + hmac.new(b'app-secret', body, hashlib.sha256).hexdigest()
        with override_settings(WHATSAPP_APP_SECRET='app-secret'):
            r = self.client.post('/chatbot/webhook/', body, content_type='application/json',
                                 HTTP_X_HUB_SIGNATURE_256=sig)
        self.assertEqual(r.status_code, 200)

    def test_letters_only_visitor_is_rate_limited(self):
        from apps.chatbot import ratelimit
        results = [ratelimit.check(self.bot, 'wabcdefgh')[0] for _ in range(ratelimit.PER_CUSTOMER_MINUTE + 1)]
        self.assertFalse(results[-1])

    def test_paid_subscription_cannot_switch_plan_via_deploy(self):
        self.client.force_login(self.user)
        self.client.post('/chatbot/setup/', {'action': 'deploy', 'plan_id': self.dear.id})
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.plan_id, self.cheap.id)

    def test_suspended_bot_cannot_redeploy_itself(self):
        self.bot.status, self.bot.is_active, self.bot.admin_suspended_reason = 'suspended', False, 'abuse'
        self.bot.save()
        self.client.force_login(self.user)
        self.client.post('/chatbot/setup/', {'action': 'deploy', 'plan_id': self.cheap.id})
        self.bot.refresh_from_db()
        self.assertEqual(self.bot.status, 'suspended')

    def test_unparseable_amount_rejected(self):
        from apps.chatbot.models import SubscriptionPayment
        self.client.force_login(self.user)
        self.client.post('/chatbot/billing/', {'transaction_ref': 'ABC1', 'months': 12,
                                               'plan_id': self.dear.id, 'amount': 'x'})
        self.assertFalse(SubscriptionPayment.objects.exists())

    def test_bulk_verify_holds_underpaid(self):
        from django.contrib.auth.models import User
        from apps.chatbot.models import SubscriptionPayment
        pay = SubscriptionPayment.objects.create(subscription=self.sub, plan=self.dear, amount=1000,
                                                 months_covered=12, transaction_ref='LOW1')
        staff = User.objects.create_user('boss', 'b@x.com', 'Sahihi-Kabisa-2026', is_staff=True)
        self.client.force_login(staff)
        self.client.post('/manage/chatbot/payments/bulk-action/',
                         {'bulk_action': 'verify_all', 'payment_ids': [pay.id]})
        pay.refresh_from_db()
        self.assertEqual(pay.status, 'pending')

    def test_weak_password_rejected_on_bot_register(self):
        from django.contrib.auth.models import User
        self.client.post('/chatbot/register/', {
            'username': 'dhaifu', 'email': 'dh@x.com', 'full_name': 'Dhaifu Mtu',
            'business_name': 'Biz', 'password': '12345678', 'password2': '12345678'})
        self.assertFalse(User.objects.filter(username='dhaifu').exists())

    # ── Mengine ──
    def test_sanitizer_strips_script_vectors(self):
        from apps.html_sanitize import clean_html
        dirty = ('<p>Habari</p><img src=x onerror=alert(1)><a href="javascript:alert(1)">x</a>'
                 "<svg onload='alert(1)'><circle/></svg><script>alert(1)</script>"
                 '<a href="https://jamiitek.com" target="_blank">ok</a>')
        out = clean_html(dirty)
        for bad in ('onerror', 'javascript:', 'onload', '<svg', '<script', 'alert(1)</'):
            self.assertNotIn(bad, out)
        self.assertIn('<p>Habari</p>', out)
        self.assertIn('href="https://jamiitek.com"', out)
        self.assertIn('rel="noopener noreferrer"', out)

    def test_upload_rejects_html_disguised_as_png(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from apps import storage
        f = SimpleUploadedFile('a.png', b'<html><script>x</script>', content_type='text/html')
        with mock.patch.object(storage, 'is_configured', return_value=True), \
                mock.patch.object(storage, '_put') as put:
            r = storage.upload(f)
        self.assertFalse(r['success'])
        put.assert_not_called()
        png = SimpleUploadedFile('a.png', b'\x89PNG\r\n\x1a\n' + b'0' * 20, content_type='text/html')
        with mock.patch.object(storage, 'is_configured', return_value=True), \
                mock.patch.object(storage, '_put', return_value={'success': True}) as put:
            storage.upload(png)
        self.assertEqual(put.call_args[0][2], 'image/png')

    def test_brevo_webhook_fails_closed_without_token(self):
        r = self.client.post('/webhooks/brevo/', '[]', content_type='application/json')
        self.assertEqual(r.status_code, 403)


@mock.patch.dict('os.environ', {'STAFF_2FA_REQUIRED': 'True'})
class StaffTwoFactorTest(TestCase):
    def setUp(self):
        from django.contrib.auth.models import User
        from django.core.cache import cache
        cache.clear()
        self.staff = User.objects.create_user('boss', 'boss@x.com', 'Sahihi-Kabisa-2026', is_staff=True)

    def _login(self):
        self.client.post('/manage/login/', {'username': 'boss', 'password': 'Sahihi-Kabisa-2026'})

    def _enroll(self):
        from apps import two_factor as tf
        self._login()
        self.client.get('/account/2fa/setup/')
        secret = self.client.session['staff_2fa_pending']
        r = self.client.post('/account/2fa/setup/', {'code': tf.totp_at(secret, int(__import__('time').time() // 30))})
        return secret, r

    def test_totp_matches_rfc6238_vector(self):
        from apps import two_factor as tf
        secret = __import__('base64').b32encode(b'12345678901234567890').decode()
        # RFC 6238 SHA1, T=59 → 94287082 (tarakimu 8); 6 za mwisho
        self.assertEqual(tf.totp_at(secret, 59 // 30), '287082')

    def test_staff_forced_to_set_up_2fa(self):
        self._login()
        r = self.client.get('/manage/')
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r['Location'].startswith('/account/2fa/setup/'))

    def test_enroll_shows_recovery_codes_and_unlocks(self):
        secret, r = self._enroll()
        self.assertContains(r, 'Two-step verification is on')
        self.assertEqual(len(r.context['codes']), 8)
        self.assertNotEqual(self.client.get('/manage/').get('Location', ''), '/account/2fa/setup/')
        from apps.security_models import StaffTwoFactor
        rec = StaffTwoFactor.objects.get(user=self.staff)
        self.assertNotIn(secret, rec.secret_encrypted)        # imesimbwa

    def test_new_login_needs_code_and_code_cannot_be_replayed(self):
        import time
        from apps import two_factor as tf
        secret, _ = self._enroll()
        self.client.logout()
        self._login()
        r = self.client.get('/manage/clients/')
        self.assertEqual(r['Location'], '/account/2fa/')     # hakuna ?next= kwenye URL
        page = self.client.get('/account/2fa/').content.decode()
        for leak in ('Staff', 'staff', '/manage/', 'payments'):
            self.assertNotIn(leak, page)
        # Code ile ile iliyotumika kwenye setup haikubaliwi tena (replay)
        used = tf.totp_at(secret, int(time.time() // 30))
        r = self.client.post('/account/2fa/', {'code': used})
        self.assertContains(r, 'not valid')
        # Code ya hatua inayofuata inakubaliwa
        nxt = tf.totp_at(secret, int(time.time() // 30) + 1)
        r = self.client.post('/account/2fa/', {'code': nxt})
        self.assertEqual(r['Location'], '/manage/clients/')   # inarudi ulikokuwa

    def test_recovery_code_works_once(self):
        _, r = self._enroll()
        code = r.context['codes'][0]
        for expect_ok in (True, False):
            self.client.logout()
            self._login()
            r = self.client.post('/account/2fa/', {'mode': 'recovery', 'code': code, 'next': '/manage/'})
            if expect_ok:
                self.assertEqual(r['Location'], '/manage/')
            else:
                self.assertContains(r, 'not valid')

    def test_five_wrong_codes_sign_out(self):
        self._enroll()
        self.client.logout()
        self._login()
        for _ in range(5):
            r = self.client.post('/account/2fa/', {'code': '000000'})
        self.assertEqual(r['Location'], '/manage/login/')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_help_and_privacy_open_during_2fa(self):
        self._enroll()
        self.client.logout()
        self._login()
        self.assertEqual(self.client.get('/manage/').status_code, 302)      # bado inahitaji code
        for url in ('/account/help/', '/chatbot/privacy-policy/'):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
        self.assertContains(self.client.get('/account/2fa/'), '/account/help/')

    def test_clients_are_not_asked_for_2fa(self):
        from django.contrib.auth.models import User
        from apps.models import Client
        u = User.objects.create_user('mteja', 'm@x.com', 'Sahihi-Kabisa-2026')
        Client.objects.create(user=u, name='Mteja', email='m@x.com')
        self.client.force_login(u)
        self.assertEqual(self.client.get('/portal/').status_code, 200)

    def test_reset_command_removes_2fa(self):
        from django.core.management import call_command
        from apps.security_models import StaffTwoFactor
        self._enroll()
        call_command('reset_staff_2fa', 'boss', stdout=__import__('io').StringIO())
        self.assertFalse(StaffTwoFactor.objects.exists())


class PasswordResetTest(TestCase):
    def setUp(self):
        from django.contrib.auth.models import User
        from django.core.cache import cache
        cache.clear()
        self.user = User.objects.create_user('asha', 'asha@example.com', 'Zamani-Sana-2026')

    def _link(self):
        self.client.post('/account/password-reset/', {'email': 'ASHA@example.com'})
        self.assertEqual(len(mail.outbox), 1)
        body = mail.outbox[0].body
        return re.search(r'https?://[^/\s]+(/account/password-reset/[^\s]+/)', body).group(1), body

    def test_same_response_for_unknown_email(self):
        r = self.client.post('/account/password-reset/', {'email': 'nobody@example.com'})
        self.assertRedirects(r, '/account/password-reset/sent/')
        self.assertEqual(len(mail.outbox), 0)

    def test_link_uses_configured_domain_not_host_header(self):
        with override_settings(SITE_BASE_URL='https://www.jamiitek.com'):
            self.client.post('/account/password-reset/', {'email': 'asha@example.com'},
                             HTTP_HOST='localhost')
        self.assertIn('https://www.jamiitek.com/account/password-reset/', mail.outbox[0].body)

    def test_full_reset_flow_unlocks_and_link_dies(self):
        from apps.security import _key
        from django.core.cache import cache
        cache.set(_key('user', 'asha'), 99, 900)       # imefungwa kwa makosa
        path, _ = self._link()
        r = self.client.get(path, follow=True)
        set_url = r.redirect_chain[-1][0]
        weak = self.client.post(set_url, {'new_password1': '12345678', 'new_password2': '12345678'})
        self.assertContains(weak, 'too common')
        r = self.client.post(set_url, {'new_password1': 'Mpya-Kabisa-2026!', 'new_password2': 'Mpya-Kabisa-2026!'})
        self.assertRedirects(r, '/account/password-reset/complete/')
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('Mpya-Kabisa-2026!'))
        self.assertIsNone(cache.get(_key('user', 'asha')))
        self.assertIn('password was changed', mail.outbox[-1].subject)
        # Link haitumiki mara ya pili
        self.assertContains(self.client.get(path, follow=True), 'This link has expired')

    def test_requests_are_rate_limited(self):
        for _ in range(8):
            self.client.post('/account/password-reset/', {'email': 'asha@example.com'})
        self.assertEqual(len(mail.outbox), 5)

    def test_login_pages_link_to_reset(self):
        for url in ('/portal/login/', '/chatbot/login/', '/builder/login/', '/manage/login/'):
            self.assertContains(self.client.get(url), '/account/password-reset/', msg_prefix=url)


class AdminPagesRenderTest(TestCase):
    """Kurasa za admin/manage zenye data zifunguke (zilikuwa zinaanguka au nzito)."""

    def test_subscription_payment_admin_list_renders(self):
        from django.contrib.auth.models import User
        from apps.chatbot.models import (BotConfig, BotSubscription, ChatbotClient,
                                         SubscriptionPayment, SubscriptionPlan)
        boss = User.objects.create_superuser('boss2', 'b2@x.com', 'Sahihi-Kabisa-2026')
        cl = ChatbotClient.objects.create(user=boss, full_name='B', business_name='Biz', email='b2@x.com')
        bot = BotConfig.objects.create(client=cl, bot_name='B', business_name='Biz')
        plan = SubscriptionPlan.objects.filter(is_active=True).first()
        sub = BotSubscription.objects.create(bot=bot, plan=plan, status='active')
        SubscriptionPayment.objects.create(subscription=sub, plan=plan, amount=15000,
                                           months_covered=1, transaction_ref='Z1')
        self.client.force_login(boss)
        r = self.client.get('/admin/chatbot/subscriptionpayment/')
        self.assertContains(r, 'TZS 15,000')
        for url in ('/manage/chatbot/', '/manage/chatbot/clients/', '/manage/infra/',
                    '/manage/websites/', '/manage/clients/', '/admin/chatbot/botconfig/'):
            self.assertEqual(self.client.get(url).status_code, 200, url)


@mock.patch.dict('os.environ', {'STAFF_2FA_REQUIRED': 'True'})
class StaffTwoFactorDoubleSubmitTest(TestCase):
    """Code ikitumwa mara mbili (auto-submit + Enter) mtumiaji asitolewe nje."""

    def test_same_code_twice_keeps_user_signed_in(self):
        import time
        from django.contrib.auth.models import User
        from django.core.cache import cache
        from apps import two_factor as tf
        cache.clear()
        User.objects.create_user('boss3', 'b3@x.com', 'Sahihi-Kabisa-2026', is_staff=True)
        self.client.post('/manage/login/', {'username': 'boss3', 'password': 'Sahihi-Kabisa-2026'})
        self.client.get('/account/2fa/setup/')
        secret = self.client.session['staff_2fa_pending']
        now = int(time.time() // 30)
        self.client.post('/account/2fa/setup/', {'code': tf.totp_at(secret, now)})
        self.client.logout()
        self.client.post('/manage/login/', {'username': 'boss3', 'password': 'Sahihi-Kabisa-2026'})
        self.client.get('/manage/')
        code = tf.totp_at(secret, now + 1)
        from django.conf import settings as dj
        old_cookie = self.client.cookies[dj.SESSION_COOKIE_NAME].value
        r1 = self.client.post('/account/2fa/', {'code': code})
        # Ombi la pili lilitumwa KABLA jibu la kwanza halijafika: lina cookie ya zamani
        self.client.cookies[dj.SESSION_COOKIE_NAME] = old_cookie
        r2 = self.client.post('/account/2fa/', {'code': code})
        self.assertEqual(r1['Location'], '/manage/')
        self.assertEqual(r2['Location'], '/manage/')
        self.assertIn('_auth_user_id', self.client.session)
        self.assertEqual(self.client.get('/manage/').status_code, 200)


class RobotsCrawlBudgetTest(TestCase):
    """Kurasa za kazi zimezuiwa, lakini hakuna URL ya sitemap iliyozuiwa kimakosa."""

    @staticmethod
    def _allowed(robots, path, agent='*'):
        # Kanuni za Google: kundi la user-agent, '*' na '$', sheria ndefu zaidi inashinda,
        # Allow inashinda ikilingana kwa urefu.
        import re as _re
        groups, current, rules = {}, [], []
        for line in robots.splitlines():
            line = line.split('#', 1)[0].strip()
            if not line or ':' not in line:
                continue
            key, value = [x.strip() for x in line.split(':', 1)]
            if key.lower() == 'user-agent':
                if rules:
                    current, rules = [], []
                current.append(value)
                rules = groups.setdefault(tuple(current), rules)
                for a in current:
                    groups[a] = rules
            elif key.lower() in ('allow', 'disallow') and value:
                rules.append((key.lower() == 'allow', value))
        best = None
        for allow, pattern in groups.get(agent, []):
            rx = '^' + _re.escape(pattern).replace(r'\*', '.*').replace(r'\$', '$')
            if _re.match(rx, path) and (best is None or len(pattern) > best[1]
                                        or (len(pattern) == best[1] and allow)):
                best = (allow, len(pattern))
        return True if best is None else best[0]

    def test_work_pages_blocked_but_sitemap_urls_allowed(self):
        import re as _re
        from apps.models import BlogPost, WebsiteTemplate
        WebsiteTemplate.objects.create(name='Wild Heritage', category='Tourism', description='x', preview_html='<p>x</p>')
        BlogPost.objects.create(title='Bei ya website', slug='bei-ya-website', excerpt='x', body='<p>x</p>',
                                status='published')
        robots = self.client.get('/robots.txt').content.decode()
        for path in ('/proposals/form/10/?template=22', '/proposals/?template=21', '/proposals/form/9/',
                     '/builder/', '/builder/templates/21/use/', '/builder/signup/?next=/builder/templates/21/use/',
                     '/sw.js?ping=123'):
            self.assertFalse(self._allowed(robots, path), path)
            self.assertFalse(self._allowed(robots, path, 'GPTBot'), path)
        for path in ('/proposals/', '/builder/ai/', '/templates/wild-heritage/', '/blog/bei-ya-website/'):
            self.assertTrue(self._allowed(robots, path), path)

        xml = self.client.get('/sitemap.xml').content.decode()
        urls = _re.findall(r'<loc>(.*?)</loc>', xml)
        self.assertTrue(urls)
        for url in urls:
            path = _re.sub(r'^https?://[^/]+', '', url)
            self.assertTrue(self._allowed(robots, path), f'sitemap inaorodhesha URL iliyozuiwa: {url}')


class NewsSitemapNeverEmptyTest(TestCase):
    """Search Console: <urlset> tupu ni kosa ("Missing XML tag: url")."""

    def setUp(self):
        from django.core.cache import caches
        for c in caches.all():
            c.clear()

    def _post(self, slug, days_ago):
        from datetime import timedelta
        from django.utils import timezone
        from apps.models import BlogPost
        p = BlogPost.objects.create(title=slug.title(), slug=slug, excerpt='x', body='<p>x</p>', status='published')
        BlogPost.objects.filter(pk=p.pk).update(published_at=timezone.now() - timedelta(days=days_ago))

    def test_quiet_days_keep_the_newest_post(self):
        self._post('old-one', 10)
        self._post('older-one', 20)
        xml = self.client.get('/news-sitemap.xml').content.decode()
        self.assertEqual(xml.count('<url>'), 1)
        self.assertIn('/blog/old-one/', xml)

    def test_recent_posts_only_when_there_are_some(self):
        self._post('fresh-one', 0)
        self._post('old-one', 10)
        xml = self.client.get('/news-sitemap.xml').content.decode()
        self.assertIn('/blog/fresh-one/', xml)
        self.assertNotIn('/blog/old-one/', xml)


class BotPauseResumeTest(NoPingMixin, TestCase):
    """Mteja anasimamisha (Pause) na kuwasha (Resume) bot yake mwenyewe kwenye dashboard."""

    def setUp(self):
        super().setUp()
        from django.core.cache import cache
        from django.contrib.auth.models import User
        from apps.chatbot.models import BotConfig, BotSubscription, ChatbotClient, SubscriptionPlan
        cache.clear()
        # WhatsApp ni ya kifurushi cha 5,000/= na kuendelea (Bure ni ya chat ya tovuti tu)
        plan = SubscriptionPlan.objects.get(slug='basic')
        self.user = User.objects.create_user('duka2', 'd2@x.com', 'Sahihi-Kabisa-2026')
        cl = ChatbotClient.objects.create(user=self.user, full_name='Mama Duka',
                                          business_name='Duka', email='d2@x.com')
        self.bot = BotConfig.objects.create(client=cl, bot_name='DukaBot', business_name='Duka',
                                            description='Duka', status='active', is_active=True,
                                            owner_whatsapp='255754111226', collect_name=False)
        BotSubscription.objects.create(bot=self.bot, plan=plan, status='active')
        self.client.force_login(self.user)

    def _incoming(self, text='Habari', msg_id='m1'):
        from apps.chatbot.views import _process_message
        wa = mock.MagicMock()
        wa.paused = False
        _process_message(self.bot, {'from': '255700000001', 'text': text, 'message_id': msg_id,
                                    'jid': '255700000001@s.whatsapp.net'}, handler=wa)
        return wa

    def test_pause_and_resume_from_dashboard(self):
        page = self.client.get('/chatbot/dashboard/').content.decode()
        self.assertIn('value="pause"', page)
        self.assertNotIn('Your bot is paused', page)

        self.assertEqual(self.client.get('/chatbot/pause/').status_code, 302)    # GET haibadilishi kitu
        self.bot.refresh_from_db()
        self.assertIsNone(self.bot.paused_at)

        self.client.post('/chatbot/pause/', {'action': 'pause'})
        self.bot.refresh_from_db()
        self.assertIsNotNone(self.bot.paused_at)
        page = self.client.get('/chatbot/dashboard/').content.decode()
        self.assertIn('Paused by you', page)
        self.assertIn('<span class="dot warn"></span>Paused', page)              # menyu ya pembeni pia
        self.assertIn('Your bot is paused', page)
        self.assertIn('value="resume"', page)

        self.client.post('/chatbot/pause/', {'action': 'resume'})
        self.bot.refresh_from_db()
        self.assertIsNone(self.bot.paused_at)
        self.assertIn('value="pause"', self.client.get('/chatbot/dashboard/').content.decode())

    def test_paused_bot_is_silent_but_keeps_the_message(self):
        from apps.chatbot.models import Message
        self.client.post('/chatbot/pause/', {'action': 'pause'})
        self.bot.refresh_from_db()
        wa = self._incoming('Bei ya mkate?')
        wa.send_text.assert_not_called()
        self.assertTrue(wa.paused)
        self.assertTrue(Message.objects.filter(conversation__bot=self.bot, content='Bei ya mkate?').exists())

        self.client.post('/chatbot/pause/', {'action': 'resume'})
        self.bot.refresh_from_db()
        with mock.patch('apps.chatbot.views.ai_engine', create=True):
            wa = self._incoming('Habari tena', msg_id='m2')
        self.assertFalse(wa.paused)
        sent = [c for c in wa.method_calls if c[0].startswith('send_')]
        self.assertTrue(sent, wa.method_calls)                                  # imerudi: inajibu tena

    def test_web_chat_visitor_gets_a_polite_reply_while_paused(self):
        from django.utils import timezone
        self.bot.paused_at = timezone.now()
        self.bot.save()
        r = self.client.post(f'/chatbot/web/{self.bot.id}/', json.dumps(
            {'visitor': 'wvisitor123', 'message': 'Habari'}), content_type='application/json')
        self.assertIn('Asante kwa ujumbe wako', r.content.decode())

    def test_resume_cannot_undo_an_admin_suspension(self):
        self.bot.status, self.bot.admin_suspended_reason = 'suspended', 'abuse'
        self.bot.save()
        self.client.post('/chatbot/pause/', {'action': 'pause'})
        self.client.post('/chatbot/pause/', {'action': 'resume'})
        self.bot.refresh_from_db()
        self.assertEqual(self.bot.status, 'suspended')


class StaticSiteGuardTest(TestCase):
    """Status Guard ya server kwa static sites (apps/site_guard.py): Worker + PHP."""

    def setUp(self):
        import datetime
        from django.contrib.auth.models import User
        from django.utils import timezone
        from apps.models import Client, ManagedWebsite
        today = timezone.now().date()
        owner = User.objects.create_user('mteja-static', 's@x.com', 'p')
        cl = Client.objects.create(user=owner, name='Duka', email='s@x.com')
        self.site = ManagedWebsite.objects.create(
            client=cl, name='Duka la Juma', url='https://www.dukalajuma.co.tz/', site_type='static',
            status='active', monthly_cost=20000, hosting_start_date=today - datetime.timedelta(days=30),
            hosting_end_date=today + datetime.timedelta(days=30))

    def _set(self, status, message=''):
        from apps.models import ManagedWebsite
        ManagedWebsite.objects.filter(pk=self.site.pk).update(status=status, suspension_message=message)

    def test_active_site_passes(self):
        r = self.client.get(f'/api/site-guard/{self.site.api_key}/')
        self.assertEqual(r.json(), {'active': True, 'status': 'active'})
        self.assertEqual(r['Cache-Control'], 'no-store')

    def test_suspended_site_gets_a_ready_block_page(self):
        self._set('suspended', 'Hosting imeisha <b>leo</b>.')
        data = self.client.get(f'/api/site-guard/{self.site.api_key}/').json()
        self.assertFalse(data['active'])
        self.assertIn('Service Suspended', data['html'])
        self.assertIn('Hosting imeisha &lt;b&gt;leo&lt;/b&gt;.', data['html'])        # ujumbe umesafishwa
        self.assertIn('<meta name="robots" content="noindex">', data['html'])
        self._set('maintenance', 'Tunarekebisha.')
        self.assertIn('Under Maintenance', self.client.get(f'/api/site-guard/{self.site.api_key}/').json()['html'])

    def test_worker_finds_the_site_by_domain_with_or_without_www(self):
        self._set('suspended')
        for host in ('dukalajuma.co.tz', 'www.dukalajuma.co.tz', 'DukaLaJuma.co.tz'):
            self.assertFalse(self.client.get(f'/api/site-guard/host/{host}/').json()['active'], host)
        for host in ('dukalajuma.co.tz.evil.com', 'juma.co.tz', 'haipo.com'):                # fail-open
            self.assertTrue(self.client.get(f'/api/site-guard/host/{host}/').json()['active'], host)
        self.assertTrue(self.client.get('/api/site-guard/key-isiyokuwepo/').json()['active'])

    def test_php_guard_download_is_staff_only_and_carries_this_sites_api(self):
        from django.contrib.auth.models import User
        url = f'/manage/websites/{self.site.pk}/guard.php'
        self.assertNotEqual(self.client.get(url).status_code, 200)
        staff = User.objects.create_user('admin-static', 'a@x.com', 'p', is_staff=True)
        self.client.force_login(staff)
        with mock.patch.dict('os.environ', {'STAFF_2FA_REQUIRED': 'false'}):
            r = self.client.get(url)
            page = self.client.get(f'/manage/websites/{self.site.pk}/').content.decode()
        self.assertEqual(r.status_code, 200)
        self.assertIn('attachment; filename="jamiitek-guard.php"', r['Content-Disposition'])
        php = r.content.decode()
        self.assertIn(f"$JT_API = 'http://testserver/api/site-guard/{self.site.api_key}/';", php)
        self.assertIn('Duka la Juma', php)
        self.assertIn('SERVER GUARD', page)
        self.assertIn('dukalajuma.co.tz/*', page)
        self.assertIn('RewriteRule ^ jamiitek-guard.php [L,QSA]', page)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend', EMAIL_HOST_USER='info@jamiitek.com')
class CustomerNotificationsGoToCustomersTest(TestCase):
    """Taarifa za mteja zimfikie mteja — si JamiiTek (info@jamiitek.com)."""

    def setUp(self):
        from django.contrib.auth.models import User
        from apps.chatbot.models import BotConfig, ChatbotClient
        self.user = User.objects.create_user('mwenyebot', 'mwenye@biashara.co.tz')
        self.cl = ChatbotClient.objects.create(user=self.user, full_name='Asha Mussa',
                                               business_name='Asha Fashion', email='asha@biashara.co.tz')
        self.bot = BotConfig.objects.create(client=self.cl, bot_name='AshaBot', business_name='Asha Fashion',
                                            description='Nguo', status='active', is_active=True)

    def test_web_chat_handoff_email_goes_to_the_bot_owner_never_to_jamiitek(self):
        from apps.chatbot.webchat import WebHandler
        self.assertTrue(WebHandler(self.bot, 'web_1')._email_owner('Mteja anahitaji binadamu'))
        self.assertEqual(mail.outbox[-1].to, ['asha@biashara.co.tz'])
        type(self.cl).objects.filter(pk=self.cl.pk).update(email='')
        self.bot.refresh_from_db()
        WebHandler(self.bot, 'web_2')._email_owner('Mteja anahitaji binadamu')
        self.assertEqual(mail.outbox[-1].to, ['mwenye@biashara.co.tz'])        # email ya akaunti yake
        type(self.user).objects.filter(pk=self.user.pk).update(email='')
        self.bot.refresh_from_db()
        n = len(mail.outbox)
        self.assertFalse(WebHandler(self.bot, 'web_3')._email_owner('Mteja anahitaji binadamu'))
        self.assertEqual(len(mail.outbox), n)                                   # hakuna email kwa info@

    def test_bot_owner_is_told_when_the_bot_disconnects(self):
        from apps.management.commands.check_bot_sessions import _email_client_down
        self.assertTrue(_email_client_down(self.bot))
        self.assertEqual(mail.outbox[-1].to, ['asha@biashara.co.tz'])
        self.assertIn('/chatbot/connect/', mail.outbox[-1].body)

    def test_website_owner_is_told_when_the_domain_goes_live(self):
        from builder.models import ClientWebsite
        from apps.management.commands.check_custom_domains import _notify_live
        site = ClientWebsite.objects.create(owner=self.user, subdomain='ashafashion', site_name='Asha Fashion',
                                            custom_domain='ashafashion.co.tz')
        with mock.patch('apps.notify.notify') as owner_note:
            _notify_live(site)
        customer = [m for m in mail.outbox if m.to == ['mwenye@biashara.co.tz']]
        self.assertEqual(len(customer), 1)
        self.assertIn('https://ashafashion.co.tz', customer[0].body)
        self.assertIn('mteja amejulishwa', owner_note.call_args.args[0])


@override_settings(EMAIL_BACKEND='apps.email_backend.OwnerNoticeBackend',
                   EMAIL_REAL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
                   OWNER_NOTICE_EMAIL='info@jamiitek.com', EMAIL_HOST_USER='info@jamiitek.com')
class OwnerNoticeTest(TestCase):
    """Kila email ya mteja: mmiliki anapata NAKALA kamili; za usalama (password) ni taarifa fupi tu."""

    def test_customer_email_is_followed_by_a_short_notice_to_the_owner(self):
        from .models import Client
        from apps.utils.customer_email import send_customer_email
        Client.objects.create(name='Asha Mussa', email='asha@biashara.co.tz')
        send_customer_email('asha@biashara.co.tz', 'Reset your password',
                            'Hello,\n\nUse this link: https://www.jamiitek.com/reset/SECRET-TOKEN/', category='security')
        self.assertEqual([m.to for m in mail.outbox], [['asha@biashara.co.tz'], ['info@jamiitek.com']])
        notice = mail.outbox[1]
        self.assertIn('Asha Mussa was sent: Reset your password', notice.subject)
        self.assertIn('Account security', notice.body)
        self.assertIn('asha@biashara.co.tz', notice.body)
        self.assertNotIn('SECRET-TOKEN', notice.body + notice.alternatives[0][0])   # maudhui hayaonyeshwi

    def test_no_notice_for_internal_mail_or_when_the_owner_already_has_a_copy(self):
        from django.core.mail import EmailMessage, send_mail
        send_mail('[JamiiTek] Bot down', 'x', None, ['info@jamiitek.com'])
        EmailMessage('Receipt', 'x', None, ['juma@example.com'], bcc=['info@jamiitek.com']).send()
        self.assertEqual(len(mail.outbox), 2)                 # hakuna taarifa za ziada

    def test_owner_gets_a_full_copy_of_customer_emails_with_attachments(self):
        from .models import Client
        from django.core.mail import EmailMultiAlternatives
        from apps.utils.customer_email import send_customer_email
        Client.objects.create(name='Asha Mussa', email='asha@biashara.co.tz')
        send_customer_email('asha@biashara.co.tz', 'Invoice INV-2026-0001 — TZS 55,000',
                            'Dear Asha,\n\nYour invoice is ready.', rows=[('Amount to pay', 'TZS 55,000')],
                            category='renewal_invoice')
        copy = mail.outbox[1]
        self.assertEqual(copy.to, ['info@jamiitek.com'])
        self.assertEqual(copy.subject, '📋 Copy · Invoice INV-2026-0001 — TZS 55,000')
        html = copy.alternatives[0][0]
        self.assertIn('Copy for you', html)
        self.assertIn('Asha Mussa &lt;asha@biashara.co.tz&gt;', html)
        self.assertIn('TZS 55,000', html)                                   # maudhui kamili
        msg = EmailMultiAlternatives('Payment Receipt — RCP-1', 'x', None, ['asha@biashara.co.tz'])
        msg.attach('RCP-1.pdf', b'%PDF-1.4', 'application/pdf')
        msg.send()
        self.assertEqual(mail.outbox[-1].attachments[0][0], 'RCP-1.pdf')   # kiambatisho kimo

    @override_settings(OWNER_COPY_FULL=False)
    def test_full_copy_can_be_turned_off(self):
        from apps.utils.customer_email import send_customer_email
        send_customer_email('juma@example.com', 'Hosting reminder', 'Hello,\n\nHi.', category='renewal')
        self.assertIn('was sent: Hosting reminder', mail.outbox[1].subject)

    @override_settings(OWNER_NOTICE_EMAIL='')
    def test_notices_can_be_turned_off(self):
        from django.core.mail import send_mail
        send_mail('Hello', 'x', None, ['juma@example.com'])
        self.assertEqual(len(mail.outbox), 1)


@override_settings(EMAIL_BACKEND='apps.email_backend.OwnerNoticeBackend',
                   EMAIL_REAL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
                   OWNER_NOTICE_EMAIL='info@jamiitek.com', EMAIL_HOST_USER='info@jamiitek.com',
                   OWNER_NOTICE_DAILY_LIMIT=4)
class OwnerNoticeDailyLimitTest(TestCase):
    """Email za siku zikifika kikomo: taarifa za moja moja zinasimama, mmiliki anapata muhtasari mmoja."""

    def test_notices_pause_at_the_limit_and_a_summary_follows(self):
        from datetime import timedelta
        from django.core.management import call_command
        from django.utils import timezone
        from .models import OwnerNoticeDay
        from apps.utils.customer_email import send_customer_email
        for i in range(4):
            send_customer_email(f'mteja{i}@example.com', f'Reminder {i}', 'Hello,\n\nHi.', category='renewal')
        to_owner = [m for m in mail.outbox if m.to == ['info@jamiitek.com']]
        self.assertEqual(len([m for m in mail.outbox if m.to != ['info@jamiitek.com']]), 4)   # wateja wote
        self.assertEqual(sum('Copy ·' in m.subject for m in to_owner), 2)          # nakala kabla ya kikomo
        self.assertEqual(sum('paused for today' in m.subject for m in to_owner), 1)  # mara moja tu
        day = OwnerNoticeDay.objects.get()
        self.assertEqual([h['subject'] for h in day.held], ['Reminder 2', 'Reminder 3'])

        call_command('owner_notice_summary', quiet=True)                            # leo bado haijaisha
        self.assertFalse(any('Summary' in m.subject for m in mail.outbox))
        OwnerNoticeDay.objects.filter(pk=day.pk).update(date=timezone.localdate() - timedelta(days=1))
        call_command('owner_notice_summary', quiet=True)
        call_command('owner_notice_summary', quiet=True)                            # haurudiwi
        summaries = [m for m in mail.outbox if 'Summary: 2 customer emails' in m.subject]
        self.assertEqual(len(summaries), 1)
        self.assertEqual(summaries[0].to, ['info@jamiitek.com'])
        self.assertIn('mteja3@example.com', summaries[0].body)
        self.assertIn('Reminder 3', summaries[0].body)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend', ACTIVITY_EMAIL_SYNC=True,
                   OWNER_NOTICE_EMAIL='info@jamiitek.com', ACTIVITY_DIGEST_HOUR=20)
class ActivityLogTest(TestCase):
    """Kila tukio la msingi linarekodiwa (nani: mteja / staff / mfumo); muhimu yanatumwa papo hapo."""

    def test_new_account_is_logged_as_a_customer_and_emailed_right_away(self):
        from django.contrib.auth.models import User
        from .models import ActivityEvent
        with self.captureOnCommitCallbacks(execute=True):
            User.objects.create_user('neema', 'neema@biashara.co.tz')
        e = ActivityEvent.objects.get(action='account_created')
        self.assertEqual((e.actor_kind, e.mode), ('customer', 'instant'))
        self.assertIsNotNone(e.emailed_at)
        self.assertEqual(mail.outbox[-1].to, ['info@jamiitek.com'])
        self.assertIn('New account: neema', mail.outbox[-1].subject)
        self.assertIn('Customer', mail.outbox[-1].alternatives[0][0])

    def test_payment_states_and_staff_actions(self):
        from decimal import Decimal
        from django.contrib.admin.models import DELETION, LogEntry
        from django.contrib.auth.models import User
        from django.contrib.contenttypes.models import ContentType
        from .models import ActivityEvent, PesapalTransaction
        tx = PesapalTransaction.objects.create(purpose='invoice', target_id='T1', amount=Decimal('150000'),
                                               first_name='Asha', last_name='Mussa', email='asha@x.co.tz')
        with self.captureOnCommitCallbacks(execute=True):
            tx.status = 'completed'
            tx.save()
        paid = ActivityEvent.objects.get(action='payment_completed')
        self.assertEqual((paid.actor_kind, paid.amount), ('system', Decimal('150000')))
        self.assertIn('Asha Mussa paid TZS 150,000', mail.outbox[-1].subject)

        boss = User.objects.create_user('william', 'w@jamiitek.com', is_staff=True)
        with self.captureOnCommitCallbacks(execute=True):
            LogEntry.objects.create(user=boss, content_type=ContentType.objects.get_for_model(User),
                                    object_id='9', object_repr='old-user', action_flag=DELETION)
        e = ActivityEvent.objects.get(action='admin_delete')
        self.assertEqual((e.actor_kind, e.actor_name), ('staff', 'william'))
        self.assertIn('Deleted in Admin', mail.outbox[-1].subject)

    def test_rules_choose_instant_digest_or_off_and_the_digest_groups_by_actor(self):
        from django.core.management import call_command
        from django.contrib.auth.models import User
        from .activity import record
        from .models import ActivityRule
        ActivityRule.objects.create(action='account_created', mode='off')
        with self.captureOnCommitCallbacks(execute=True):
            User.objects.create_user('juma', 'juma@example.com')                 # off: hakuna email
            record('customer_login', 'Asha signed in', actor=('customer', 'Asha', 'a@x.co.tz'))   # digest
            record('bot_disconnected', 'AshaBot disconnected', actor='system', level='danger')    # instant
        self.assertEqual([m.subject for m in mail.outbox], ['AshaBot disconnected'])
        call_command('activity_digest', force=True, quiet=True)
        digest = mail.outbox[-1]
        self.assertIn('Today on JamiiTek — 2 actions', digest.subject)        # 'off' haimo
        html = digest.alternatives[0][0]
        for text in ('👤 Customers', 'Asha signed in', '🤖 System', 'AshaBot disconnected', 'Problems'):
            self.assertIn(text, html)
        self.assertNotIn('juma', html)
        call_command('activity_digest', quiet=True)                           # haurudiwi leo
        self.assertEqual(sum('Today on JamiiTek' in m.subject for m in mail.outbox), 1)


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class AlertEmailTest(TestCase):
    """Alerts za mfumo: email yenye template ya JamiiTek, na alerts za ukaguzi mmoja kwenye email moja."""

    @staticmethod
    def _sent(subject):
        # Kazi za nyuma (DailyTasksMiddleware) zinakimbia kwenye threads na zinaweza kuongeza email zao
        # kwenye mail.outbox wakati wa jaribio — chagua za jaribio hili kwa kichwa chake.
        return [m for m in mail.outbox if m.subject == subject]

    def _site(self, name):
        import datetime
        from .models import Client, ManagedWebsite
        c = Client.objects.create(name=name, email=f'{name.lower()}@x.co.tz')
        d = datetime.date.today()
        return ManagedWebsite.objects.create(client=c, name=name, hosting_start_date=d,
                                             hosting_end_date=d + datetime.timedelta(days=100), monthly_cost=1)

    def test_alerts_of_one_check_come_in_one_templated_email_and_are_not_repeated(self):
        from . import alerts
        a = alerts.Alert('domexp:1', 'critical', 'Domain IMEISHA', 'Ilipitwa siku 20 zilizopita.', self._site('Em'))
        b = alerts.Alert('ssl:2', 'warning', 'SSL inakaribia kuisha', 'Siku 5 zimebaki.', self._site('Tembo'))
        with mock.patch.dict('os.environ', {'ALERT_EMAIL': 'info@jamiitek.com'}):
            self.assertEqual(len(alerts.dispatch([b, a])), 2)
            self.assertEqual(alerts.dispatch([a, b]), [])                  # cooldown: hazirudiwi
        sent = self._sent('[JamiiTek] 🔴 2 alerts need attention')
        self.assertEqual(len(sent), 1)
        msg = sent[0]
        self.assertEqual(msg.to, ['info@jamiitek.com'])
        self.assertNotIn('*', msg.subject + msg.body)
        html = msg.alternatives[0][0]
        for text in ('System alerts', '2 things need your attention', 'Domain expired', 'SSL ending',
                     'Ilipitwa siku 20 zilizopita.', 'Renew domain', f'/manage/websites/{a.website.pk}/'):
            self.assertIn(text, html)
        self.assertLess(html.index('Domain expired'), html.index('SSL ending'))   # hatari kwanza
        self.assertLess(msg.body.index('Domain expired'), msg.body.index('SSL ending'))

    def test_single_alert_names_the_problem_and_the_site_in_the_subject(self):
        from . import alerts
        a = alerts.Alert('sync:9', 'warning', 'Sync imekufa — render', 'Saa 6+.\n<code>timeout</code>', self._site('Tembo'))
        with mock.patch.dict('os.environ', {'ALERT_EMAIL': 'info@jamiitek.com'}):
            alerts.dispatch([a])
        msg, = self._sent('[JamiiTek] 🟡 Sync stopped · render — Tembo')
        html = msg.alternatives[0][0]
        self.assertIn('1 thing needs your attention', html)
        self.assertNotIn('&lt;code&gt;', html)
        self.assertNotIn('Critical</div>', html)                                      # hakuna visanduku vya idadi

    def test_other_notices_use_the_same_card_template(self):
        from .notify import notify
        with mock.patch.dict('os.environ', {'ALERT_EMAIL': 'info@jamiitek.com', 'TELEGRAM_BOT_TOKEN': '',
                                            'GREEN_API_ID': ''}):
            notify('🔴 <b>JamiiBot imezimika</b>\nHaijajibu kwa dakika 10.')
        msg, = self._sent('[JamiiTek] 🔴 JamiiBot imezimika')
        html = msg.alternatives[0][0]
        for text in ('System notice', 'JamiiBot imezimika', 'Haijajibu kwa dakika 10.', 'Open JamiiTek admin'):
            self.assertIn(text, html)


class PortalDesignSwitchTest(TestCase):
    """Admin anachagua muonekano wa Client Portal (Classic / Neon Bento) kwa wateja wote."""

    def setUp(self):
        import datetime
        import secrets
        from decimal import Decimal
        from django.contrib.auth.models import User
        from django.core.cache import cache
        from .accounts_link import ensure_client_profile
        from .models import ManagedWebsite
        cache.clear()
        self.user = User.objects.create_user('mteja_design', 'md@example.com', secrets.token_urlsafe(16))
        self.client_profile = ensure_client_profile(self.user)
        d = datetime.date.today()
        ManagedWebsite.objects.create(client=self.client_profile, name='Duka Design', url='https://dukadesign.co.tz',
                                      hosting_start_date=d - datetime.timedelta(days=30),
                                      hosting_end_date=d + datetime.timedelta(days=20), monthly_cost=Decimal('25000'))
        self.staff = User.objects.create_user('mkuu_design', 'mk@example.com', secrets.token_urlsafe(16), is_staff=True)

    def _as_staff(self):
        self.client.force_login(self.staff)
        s = self.client.session
        s['staff_2fa_ok'] = self.staff.pk
        s.save()

    def _set(self, design):
        from .models import PortalSettings
        cfg = PortalSettings.load()
        cfg.design = design
        cfg.save()

    def test_classic_is_the_default(self):
        from .models import PortalSettings
        self.assertEqual(PortalSettings.current_design(), 'classic')
        self.client.force_login(self.user)
        r = self.client.get('/portal/')
        self.assertTemplateUsed(r, 'portal/dashboard.html')
        self.assertNotContains(r, 'class="bento"')

    def test_bento_dashboard_and_chrome(self):
        self._set('bento')
        self.client.force_login(self.user)
        r = self.client.get('/portal/')
        self.assertTemplateUsed(r, 'portal/dashboard_bento.html')
        for text in ('class="bento"', 'css/portal_bento', 'bt-rail', 'Next renewal', 'Duka Design', 'dukadesign.co.tz'):
            self.assertContains(r, text)
        r = self.client.get('/portal/billing/')                    # kurasa za ndani zinapata menyu ya bento pia
        self.assertContains(r, 'bt-rail')

    def test_bento_without_websites(self):
        from .models import ManagedWebsite
        ManagedWebsite.objects.all().delete()
        self._set('bento')
        self.client.force_login(self.user)
        self.assertContains(self.client.get('/portal/'), 'No website yet')

    def test_staff_switches_design_from_manage(self):
        from .models import PortalSettings
        self._as_staff()
        r = self.client.get('/manage/portal-design/')
        self.assertContains(r, 'Neon Bento')
        self.client.post('/manage/portal-design/', {'design': 'bento'})
        self.assertEqual(PortalSettings.current_design(), 'bento')      # cache inasasishwa mara moja
        self.assertEqual(PortalSettings.load().updated_by, self.staff)
        self.client.post('/manage/portal-design/', {'design': 'haipo'})
        self.assertEqual(PortalSettings.current_design(), 'bento')
        self.client.post('/manage/portal-design/', {'design': 'classic'})
        self.assertEqual(PortalSettings.current_design(), 'classic')

    def test_clients_cannot_change_the_design(self):
        from .models import PortalSettings
        self.client.force_login(self.user)
        r = self.client.post('/manage/portal-design/', {'design': 'bento'})
        self.assertNotEqual(r.status_code, 200)
        self.assertEqual(PortalSettings.current_design(), 'classic')


class BentoBillingTest(TestCase):
    """Billing ya Neon Bento: fomu za kulipa ni zilezile za Classic."""

    def setUp(self):
        import datetime
        import secrets
        from decimal import Decimal
        from django.contrib.auth.models import User
        from django.core.cache import cache
        from .accounts_link import ensure_client_profile
        from .models import ManagedWebsite
        cache.clear()
        self.user = User.objects.create_user('mteja_bill', 'mb@example.com', secrets.token_urlsafe(16))
        self.profile = ensure_client_profile(self.user)
        d = datetime.date.today()
        self.site = ManagedWebsite.objects.create(client=self.profile, name='Bill Shop', url='https://billshop.co.tz',
                                                  hosting_start_date=d - datetime.timedelta(days=50),
                                                  hosting_end_date=d + datetime.timedelta(days=10),
                                                  monthly_cost=Decimal('20000'))
        self.client.force_login(self.user)

    def _bento(self):
        from .models import PortalSettings
        cfg = PortalSettings.load()
        cfg.design = 'bento'
        cfg.save()

    def test_classic_billing_still_used_by_default(self):
        r = self.client.get('/portal/billing/')
        self.assertTemplateUsed(r, 'portal/billing.html')
        self.assertTemplateUsed(r, 'portal/_pay_form.html')

    def test_bento_billing_single_site(self):
        self._bento()
        r = self.client.get('/portal/billing/')
        self.assertTemplateUsed(r, 'portal/billing_bento.html')
        self.assertTemplateUsed(r, 'portal/_pay_form.html')
        self.assertTemplateUsed(r, 'portal/_pay_scripts.html')
        for text in ('Account balance', 'Bill Shop', 'Due in 10 days', 'name="transaction_ref"', 'id="invForm"', 'NMB Bank Tanzania'):
            self.assertContains(r, text)

    def test_bento_billing_multi_site_uses_multi_form(self):
        import datetime
        from decimal import Decimal
        from .models import ManagedWebsite
        d = datetime.date.today()
        ManagedWebsite.objects.create(client=self.profile, name='Bill Clinic', url='https://billclinic.co.tz',
                                      hosting_start_date=d - datetime.timedelta(days=10),
                                      hosting_end_date=d + datetime.timedelta(days=200), monthly_cost=Decimal('30000'))
        self._bento()
        r = self.client.get('/portal/billing/')
        self.assertContains(r, 'id="multiPayForm"')
        self.assertContains(r, 'Bill Clinic')

    def test_payment_proof_from_bento_page_is_recorded(self):
        from .models import ClientNotification
        self._bento()
        r = self.client.post('/portal/billing/submit/', {'website': self.site.pk, 'months_covered': 3,
                                                         'amount': 57000, 'transaction_ref': 'REF123',
                                                         'payment_method': 'NMB Bank Transfer'})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(ClientNotification.objects.filter(website=self.site).exists())


class CompanyProfileBrochureTest(TestCase):
    def setUp(self):
        from apps.models import CompanyProfile
        self.profile = CompanyProfile.objects.create(is_active=True, phone='0750910158')

    def test_brochure_shows_prices_and_qr(self):
        html = self.client.get('/company-profile/').content.decode()
        for text in ('180,000', '450,000', '500,000', '650,000', '+255 750 910 158',
                     'data:image/png;base64,', 'class="fab"', '/company-profile/pdf/'):
            self.assertIn(text, html, text)
        # Domain kutoka TLD_PRICES
        self.assertIn('22,000', html)
        self.assertIn('36,000', html)
        self.assertNotIn('150,000', html)

    def test_team_is_not_shown(self):
        # Des 22 2026, mmiliki: timu (majina na picha) iondolewe kwenye company profile.
        # Data iliyopo kwenye `team` haifutwi, haionyeshwi tu.
        self.profile.team = [{'name': 'Asha Juma', 'role': 'Marketing', 'photo': 'profile/team1.jpg'}]
        self.profile.save()
        for lang in ('en', 'sw'):
            html = self.client.get(f'/company-profile/?lang={lang}').content.decode()
            for text in ('Asha Juma', 'William Eliya Chipindi', 'Debora Osward', 'Beatha Matembo',
                         'Grace William', '/static/profile/team', 'Meet the', 'Kutana na', 'Our Team',
                         'Timu yetu', 'id="d6"'):
                self.assertNotIn(text, html, f'{lang}: {text}')

    def test_packages_editable_from_admin(self):
        self.profile.packages = [{'name': 'Starter', 'price': 99000, 'features': ['One page']}]
        self.profile.save()
        html = self.client.get('/company-profile/').content.decode()
        self.assertIn('99,000', html)

    def test_swahili_uses_the_new_brochure(self):
        r = self.client.get('/company-profile/?lang=sw')
        self.assertEqual(r.status_code, 200)
        self.assertTemplateUsed(r, 'docs/brochure_pages_sw.html')
        html = r.content.decode()
        for text in ('Wasifu wa', 'Huduma zetu', 'Website kamili', 'kurasa 11',
                     'Pakua PDF', '?lang=en', '/company-profile/pdf/?lang=sw', '450,000'):
            self.assertIn(text, html, text)
        self.assertNotIn('Service Offering', html)

    @mock.patch('apps.docs_views._bundled_brochure_url', return_value=None)   # njia ya akiba (bila static)
    def test_swahili_pdf_is_the_bundled_swahili_brochure(self, _url):
        r = self.client.get('/company-profile/pdf/?lang=sw')
        self.assertEqual(r['Content-Type'], 'application/pdf')
        self.assertIn('Kiswahili', r['Content-Disposition'])
        self.assertTrue(b''.join(r.streaming_content).startswith(b'%PDF'))

    @mock.patch('apps.docs_views._bundled_brochure_url', return_value=None)   # njia ya akiba (bila static)
    def test_pdf_download_is_the_bundled_brochure(self, _url):
        r = self.client.get('/company-profile/pdf/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r['Content-Type'], 'application/pdf')
        self.assertIn('attachment', r['Content-Disposition'])
        self.assertTrue(b''.join(r.streaming_content).startswith(b'%PDF'))

    def test_sidebar_links_to_company_profile(self):
        from django.core.cache import cache
        cache.clear()
        html = self.client.get('/').content.decode()
        side = html[html.find('<aside class="side'):html.find('</aside>')]
        self.assertIn('href="/company-profile/"', side)
        self.assertIn('Company Profile', side)

    def test_production_pdf_redirects_to_cached_static_file(self):
        # Des 31 2026: PDF (~3MB) ilikuwa inatoka Render kila mara crawler
        # ikiipakua. Sasa ni /static/... yenye hash ambayo Cloudflare inaihifadhi.
        from django.contrib.staticfiles.storage import staticfiles_storage
        with mock.patch.object(staticfiles_storage, 'exists', return_value=True), \
                mock.patch.object(staticfiles_storage, 'url',
                                  side_effect=lambda n: '/static/' + n.replace('.pdf', '.0123456789ab.pdf')):
            r = self.client.get('/company-profile/pdf/?lang=sw')
            self.assertEqual(r.status_code, 302)
            self.assertEqual(r['Location'], '/static/profile/JamiiTek-Company-Profile-SW.0123456789ab.pdf')
            r = self.client.get('/company-profile/pdf/')
            self.assertEqual(r['Location'], '/static/profile/JamiiTek-Company-Profile.0123456789ab.pdf')

    def test_static_pdf_downloads_with_clean_name(self):
        from jamiitek.settings import _static_headers
        h = {}
        _static_headers(h, '/x', '/static/profile/JamiiTek-Company-Profile-SW.0123456789ab.pdf')
        self.assertEqual(h['Content-Disposition'], 'attachment; filename="JamiiTek-Company-Profile-Kiswahili.pdf"')
        h = {}
        _static_headers(h, '/x', '/static/profile/JamiiTek-Company-Profile.0123456789ab.pdf')
        self.assertEqual(h['Content-Disposition'], 'attachment; filename="JamiiTek-Company-Profile.pdf"')
        h = {}
        _static_headers(h, '/x', '/static/css/jt-site.0123456789ab.css')
        self.assertEqual(h, {})

    def test_pdf_url_override_redirects(self):
        self.profile.brochure_pdf_url = 'https://cdn.example.com/profile.pdf'
        self.profile.save()
        r = self.client.get('/company-profile/pdf/')
        self.assertRedirects(r, 'https://cdn.example.com/profile.pdf', fetch_redirect_response=False)


class YouTubeChannelLinkTest(TestCase):
    def test_footer_and_schema_link_to_youtube(self):
        from django.core.cache import cache
        cache.clear()
        html = self.client.get('/').content.decode()
        self.assertIn('href="https://www.youtube.com/@jamiitek"', html)
        from apps.seo.schema import organization_schema
        self.assertIn('https://www.youtube.com/@jamiitek', organization_schema()['sameAs'])


class CompanyRegistrationTest(TestCase):
    def test_footer_shows_legal_name_and_brela_number(self):
        from django.core.cache import cache
        cache.clear()
        html = self.client.get('/').content.decode()
        self.assertIn('JamiiTek — a brand of Jamii Digital Solutions · BRELA Reg. No. 723586', html)
        self.assertNotIn('JamiiTek Ltd', html)

    def test_schema_has_legal_name(self):
        from apps.seo.schema import organization_schema
        org = organization_schema()
        self.assertEqual(org['legalName'], 'Jamii Digital Solutions')
        self.assertEqual(org['identifier']['value'], '723586')

    def test_brochure_shows_registration_in_both_languages(self):
        from apps.models import CompanyProfile
        CompanyProfile.objects.create(is_active=True)
        self.assertContains(self.client.get('/company-profile/'), 'BRELA Reg. No. 723586')
        self.assertContains(self.client.get('/company-profile/?lang=sw'), 'Usajili BRELA Na. 723586')

    def test_tin_appears_once_set(self):
        import os
        from unittest import mock
        from apps.contact import contact
        with mock.patch.dict(os.environ, {'JAMIITEK_TIN': '123-456-789'}):
            self.assertTrue(contact()['legal_line'].endswith('· TIN 123-456-789'))


NO_2FA_MW = [m for m in __import__('django.conf', fromlist=['settings']).settings.MIDDLEWARE
             if 'TwoFactor' not in m]


@override_settings(MIDDLEWARE=NO_2FA_MW)
class CompanyDocumentsTest(TestCase):
    PDF = b'%PDF-1.4\n% cheti\n%%EOF'

    def setUp(self):
        from django.contrib.auth.models import User
        self.staff = User.objects.create_user('mkuu', password='x', is_staff=True)

    def _upload(self, data, name='cheti.pdf'):
        from django.core.files.uploadedfile import SimpleUploadedFile
        return self.client.post('/manage/company-documents/', {
            'title': 'Cheti cha Usajili BRELA', 'category': 'registration', 'number': '723586',
            'issued_on': '2026-11-20', 'file': SimpleUploadedFile(name, data)})

    def test_staff_can_store_and_open_certificate(self):
        from apps.models import CompanyDocument
        self.client.force_login(self.staff)
        self.assertEqual(self._upload(self.PDF).status_code, 302)
        doc = CompanyDocument.objects.get()
        self.assertEqual((doc.number, doc.content_type, doc.category), ('723586', 'application/pdf', 'registration'))
        page = self.client.get('/manage/company-documents/')
        self.assertContains(page, 'Cheti cha Usajili BRELA')
        self.assertContains(page, '723586')
        r = self.client.get(f'/manage/company-documents/{doc.pk}/')
        self.assertEqual(r['Content-Type'], 'application/pdf')
        self.assertEqual(r.content, self.PDF)
        self.assertIn('no-store', r['Cache-Control'])
        r = self.client.get(f'/manage/company-documents/{doc.pk}/?download=1')
        self.assertTrue(r['Content-Disposition'].startswith('attachment'))

    def test_rejects_files_that_are_not_pdf_or_images(self):
        from apps.models import CompanyDocument
        self.client.force_login(self.staff)
        self._upload(b'<html><script>alert(1)</script>', name='cheti.pdf')
        self.assertFalse(CompanyDocument.objects.exists())

    def test_outsiders_cannot_open_documents(self):
        from django.contrib.auth.models import User
        from apps.models import CompanyDocument
        doc = CompanyDocument.objects.create(title='Cheti', file_name='c.pdf', content_type='application/pdf',
                                             size=len(self.PDF), data=self.PDF)
        r = self.client.get(f'/manage/company-documents/{doc.pk}/')
        self.assertEqual(r.status_code, 302)
        self.assertNotEqual(r.content, self.PDF)
        self.client.force_login(User.objects.create_user('mteja', password='x'))
        r = self.client.get(f'/manage/company-documents/{doc.pk}/')
        self.assertNotEqual(r.content, self.PDF)


class HomeDomainPricesTest(TestCase):
    def test_homepage_domain_prices_come_from_tld_prices(self):
        from django.core.cache import cache
        cache.clear()
        html = self.client.get('/').content.decode()
        self.assertIn('<b>.com</b><small>Tsh 36,000</small>', html)
        self.assertIn('<b>.tz</b><small>Tsh 22,000</small>', html)
        self.assertIn('images/hero-devices', html)


class HomeProductPricesTest(TestCase):
    def test_domain_and_template_cards_show_confirmed_prices(self):
        from django.core.cache import cache
        cache.clear()
        html = self.client.get('/').content.decode()
        self.assertIn('<small>Domains from</small><b>Tsh 22,000</b>', html)
        self.assertIn('<small>Templates from</small><b>Tsh 180,000</b> <i>· 1st year hosting free, then 15,000/mo</i>', html)


class OnePricePerThingTest(TestCase):
    """Kila bei inatajwa kwa thamani moja kila mahali (wateja na wakala wa ChatGPT waliona bei mbili)."""

    def test_domain_prices_agree_everywhere(self):
        from apps.domain_checker import TLD_PRICES
        from apps.spotlight_blog import CORE_FACTS
        self.assertEqual((TLD_PRICES['.tz'], TLD_PRICES['.co.tz'], TLD_PRICES['.com']), (22000, 22000, 36000))
        from django.template.loader import render_to_string
        art = render_to_string('site/_svc_art.html', {'svc': {'art': 'globe'}})   # orodha ya domain ya Services/About
        self.assertIn('<b>.tz</b><span class="ok">Available</span><em>Tsh 22,000</em>', art)
        self.assertIn('<b>.co.tz</b><span class="ok">Available</span><em>Tsh 22,000</em>', art)
        facts = ' '.join(CORE_FACTS['domains-hosting'][1])
        self.assertIn('.tz (TSh 22,000/yr)', facts)
        self.assertIn('.com (TSh 36,000/yr)', facts)

    def test_jamiibot_search_data_matches_plan_page(self):
        from apps.seo.schema import jamiibot_product_schema
        prices = [o['price'] for o in jamiibot_product_schema()['offers']]
        self.assertEqual(prices, ['0', '1000', '5000', '10000'])     # Bure, Starter, Business, Pro


class BotSelfHealTest(TestCase):
    """Bot iliyokatika muda mrefu inawashwa upya yenyewe (si zile zinazohitaji QR)."""

    def setUp(self):
        from django.contrib.auth.models import User
        from django.core.cache import cache
        from apps.chatbot.models import BotConfig, ChatbotClient
        cache.clear()
        user = User.objects.create_user('tembo', 'tembo@biashara.co.tz')
        cl = ChatbotClient.objects.create(user=user, full_name='Tembo', business_name='Tembo Shop',
                                          email='tembo@biashara.co.tz')
        self.bot = BotConfig.objects.create(client=cl, bot_name='TemboBot', business_name='Tembo Shop',
                                            description='Duka', status='active', is_active=True,
                                            autostart=True, session_name='tembo')

    def _run(self, status, down_minutes):
        from datetime import timedelta
        from django.core.management import call_command
        from django.utils import timezone
        type(self.bot).objects.filter(pk=self.bot.pk).update(
            down_since=timezone.now() - timedelta(minutes=down_minutes) if down_minutes else None)
        live = {'success': True, 'sessions': [{'session': 'tembo', 'status': status, 'last_error': 'close 408'}]}
        with mock.patch('apps.chatbot.bridge.is_configured', return_value=True), \
             mock.patch('apps.chatbot.bridge.list_sessions', return_value=live), \
             mock.patch('apps.chatbot.bridge.restart_session', return_value={'success': True}) as restart, \
             mock.patch('apps.notify.notify'):
            call_command('check_bot_sessions', quiet=True)
        return restart

    def test_long_disconnect_is_restarted_once(self):
        self.assertEqual(self._run('disconnected', 15).call_count, 1)
        self.assertEqual(self._run('disconnected', 16).call_count, 0)    # si kila dakika 10

    def test_short_disconnect_and_logged_out_are_left_alone(self):
        self.assertEqual(self._run('disconnected', 3).call_count, 0)
        self.assertEqual(self._run('logged_out', 60).call_count, 0)      # inahitaji QR, mtu aingilie
        self.assertEqual(self._run('waiting_qr', 60).call_count, 0)


class WebsiteFromPriceTest(TestCase):
    """Bei ya kuanzia ya website (450,000) inatoka WEBSITE_FROM kila mahali."""

    def test_migration_inabadilisha_maandishi_ya_db(self):
        import importlib
        mig = importlib.import_module('apps.migrations.0072_website_from_450k')
        self.assertEqual(mig._fix('Modern websites. From TZS 150,000.'), 'Modern websites. From TZS 450,000.')
        self.assertEqual(mig._fix('Live in 10 minutes, from TZS 15,000/month.'), 'Live in 10 minutes, from TZS 5,000/month.')
        self.assertEqual(mig._fix('Tsh 35,000 keki'), 'Tsh 35,000 keki')

    def test_get_started_na_schema(self):
        from apps.profile_brochure import WEBSITE_FROM
        from apps.seo import schema
        self.assertEqual(WEBSITE_FROM, 450000)
        self.assertEqual(schema.local_business_schema()['priceRange'], 'TZS 450,000 - TZS 5,000,000')
        self.assertContains(self.client.get('/get-started/'), 'From Tsh 450,000')


class EmailDiagnosticsTest(TestCase):
    """Ukurasa wa Email Delivery ulionyesha OwnerNoticeBackend (kifuniko) kama kosa jekundu."""

    def test_backend_halisi_ndani_ya_kifuniko_inaonekana(self):
        from apps.email_log_views import _diagnostics
        with override_settings(EMAIL_BACKEND='apps.email_backend.OwnerNoticeBackend',
                               EMAIL_REAL_BACKEND='apps.email_backend.BrevoEmailBackend'):
            d = _diagnostics()
        self.assertTrue(d['is_brevo'])
        self.assertEqual(d['backend'], 'BrevoEmailBackend')
        with override_settings(EMAIL_BACKEND='apps.email_backend.OwnerNoticeBackend',
                               EMAIL_REAL_BACKEND='django.core.mail.backends.console.EmailBackend'):
            self.assertFalse(_diagnostics()['is_brevo'])


class CanonicalHostRedirectTest(NoPingMixin, TestCase):
    """onrender.com na jamiitek.com (bila www) zinaelekezwa www — webhooks na API haziguswi."""

    def test_visitor_pages_redirect_to_www(self):
        for host in ('jamiitek.onrender.com', 'jamiitek.com'):
            r = self.client.get('/contact/?a=1', HTTP_HOST=host)
            self.assertEqual(r.status_code, 301, host)
            self.assertEqual(r['Location'], 'https://www.jamiitek.com/contact/?a=1')

    def test_www_is_not_redirected(self):
        r = self.client.get('/', HTTP_HOST='www.jamiitek.com')
        self.assertNotEqual(r.status_code, 301)

    def test_machine_paths_and_posts_are_not_redirected(self):
        for path in ('/chatbot/webhook/', '/pay/ipn/', '/webhooks/brevo/', '/api/site-status/x/',
                     '/cron/sync/', '/tasks/daily/', '/admin/', '/portal/'):
            r = self.client.get(path, HTTP_HOST='jamiitek.onrender.com')
            self.assertNotEqual(r.status_code, 301, path)
        r = self.client.post('/contact/', {}, HTTP_HOST='jamiitek.onrender.com')
        self.assertNotEqual(r.status_code, 301)


class PortfolioDisplayTest(TestCase):
    """Kazi zenye title ya "." zinaonyesha jina la mteja/domain; link za http zinakuwa https."""

    def test_display_name_falls_back(self):
        from apps.models import PortfolioItem
        self.assertEqual(PortfolioItem(title='Duka la Mama').display_name, 'Duka la Mama')
        self.assertEqual(PortfolioItem(title='.', client='Wemasa').display_name, 'Wemasa')
        self.assertEqual(PortfolioItem(title='.', live_url='http://www.hikerstore.co.tz/').display_name,
                         'hikerstore.co.tz')
        self.assertEqual(PortfolioItem(title=' . ').display_name, 'Client project')

    def test_secure_url(self):
        from apps.models import PortfolioItem
        self.assertEqual(PortfolioItem(live_url='http://a.co.tz/x').secure_url, 'https://a.co.tz/x')
        self.assertEqual(PortfolioItem(live_url='https://a.co.tz').secure_url, 'https://a.co.tz')
        self.assertEqual(PortfolioItem().secure_url, '')


class ServiceLandingPagesTest(NoPingMixin, TestCase):
    """Kurasa za huduma kwa Google (EN + SW): zipo, zina hreflang, schema na ziko kwenye sitemap."""

    def setUp(self):
        super().setUp()
        from django.core.cache import cache
        cache.clear()
        self.addCleanup(cache.clear)

    def test_every_page_renders_in_both_languages(self):
        from apps.seo.landing import PAGES, page_url
        for key in PAGES:
            en, sw = page_url(key, 'en'), page_url(key, 'sw')
            for lang, url in (('en', en), ('sw', sw)):
                r = self.client.get(url, HTTP_HOST='www.jamiitek.com')
                self.assertEqual(r.status_code, 200, url)
                html = r.content.decode()
                self.assertIn(f'<html lang="{lang}"', html)
                self.assertIn(f'<link rel="canonical" href="https://www.jamiitek.com{url}">', html)
                self.assertIn(f'hreflang="en" href="https://www.jamiitek.com{en}"', html)
                self.assertIn(f'hreflang="sw" href="https://www.jamiitek.com{sw}"', html)
                self.assertIn('"@type": "Service"', html)
                self.assertIn('"@type": "FAQPage"', html)
                self.assertEqual(html.count('<h1'), 1, url)

    def test_slug_only_works_under_its_own_language(self):
        r = self.client.get('/services/kutengeneza-website-tanzania/', HTTP_HOST='www.jamiitek.com')
        self.assertEqual(r.status_code, 404)
        r = self.client.get('/sw/huduma/website-design-tanzania/', HTTP_HOST='www.jamiitek.com')
        self.assertEqual(r.status_code, 404)

    def test_prices_come_from_their_sources(self):
        from apps.profile_brochure import WEBSITE_FROM
        r = self.client.get('/services/website-design-tanzania/', HTTP_HOST='www.jamiitek.com')
        self.assertContains(r, f'TZS {WEBSITE_FROM:,}')
        # hosting ya template: mwaka wa kwanza bure, kisha bei ya kila mwezi (PR #128)
        from apps.profile_brochure import TEMPLATE_HOSTING_PER_MONTH
        self.assertContains(r, f'first year of hosting free, then TZS {TEMPLATE_HOSTING_PER_MONTH:,} a month')
        from apps.chatbot.models import SubscriptionPlan
        # Bei ya "kuanzia" ni ya kifurushi cha kwanza cha kulipia (Bure kina mstari wake)
        cheapest = SubscriptionPlan.objects.filter(is_active=True, price_tzs__gt=0).order_by('price_tzs').first()
        r = self.client.get('/sw/huduma/chatbot-ya-whatsapp-tanzania/', HTTP_HOST='www.jamiitek.com')
        if cheapest:
            self.assertContains(r, f'TZS {cheapest.price_tzs:,}/mwezi')
        # Hakuna majaribio tena (Des 17 2026): ukurasa unasema 'wakati wowote' kuboresha
        self.assertContains(r, 'Wakati wowote')
        self.assertNotContains(r, 'siku 7')

    def test_pages_are_in_the_sitemap_and_footer(self):
        from apps.seo.landing import all_pages, page_url
        xml = self.client.get('/sitemap.xml', HTTP_HOST='www.jamiitek.com').content.decode()
        for key, lang in all_pages():
            self.assertIn(f'<loc>https://www.jamiitek.com{page_url(key, lang)}</loc>', xml)
        home = self.client.get('/', HTTP_HOST='www.jamiitek.com')
        self.assertContains(home, 'href="/services/wifi-hotspot-billing-system-tanzania/"')
        self.assertContains(home, 'href="/services/website-design-tanzania/"')

    def test_english_is_the_default_language(self):
        # Kiingereza ni lugha kuu: x-default ni EN, na ukurasa wa EN hauna maandishi ya Kiswahili zaidi ya jina la lugha
        r = self.client.get('/services/website-design-tanzania/', HTTP_HOST='www.jamiitek.com')
        self.assertContains(r, 'hreflang="x-default" href="https://www.jamiitek.com/services/website-design-tanzania/"')
        self.assertContains(r, 'also available in <a href="/sw/huduma/kutengeneza-website-tanzania/" hreflang="sw">Kiswahili</a>')
        self.assertNotContains(r, 'Soma kwa Kiswahili')
        self.assertNotContains(r, 'Huduma kwa Kiswahili')


class ManageOptimizeImagesTest(TestCase):
    """Kitufe cha kupunguza picha (Render free plan haina Shell) — superuser tu."""

    def setUp(self):
        from django.contrib.auth.models import User
        from django.core.cache import cache
        cache.clear()
        self.addCleanup(cache.clear)
        self.staff = User.objects.create_user('staff', password='x', is_staff=True)
        self.boss = User.objects.create_superuser('boss', password='x')

    def test_staff_asiye_superuser_hazuiwi_kuona(self):
        self.client.force_login(self.staff)
        r = self.client.get('/manage/optimize-images/')
        self.assertEqual(r.status_code, 302)

    def test_superuser_anaanzisha_kazi_na_kuona_matokeo(self):
        from apps import management_views as mv
        self.client.force_login(self.boss)
        self.assertEqual(self.client.get('/manage/optimize-images/').status_code, 200)

        class Mara:  # thread inayoendesha papo hapo, ili test ione matokeo
            def __init__(self, target, args, daemon):
                self.target, self.args = target, args
            def start(self):
                self.target(*self.args)

        with mock.patch('threading.Thread', Mara), \
                mock.patch('django.core.management.call_command') as cc, \
                mock.patch('django.db.connection.close'):
            cc.side_effect = lambda *a, **k: k['stdout'].write('Picha 3: 1.5 MB → 0.2 MB')
            r = self.client.post('/manage/optimize-images/', {'mode': 'apply'})
        self.assertEqual(r.status_code, 302)
        cc.assert_called_once()
        self.assertTrue(cc.call_args.kwargs['apply'])
        from django.core.cache import cache
        state = cache.get(mv.OPTIMIZE_STATE_KEY)
        self.assertEqual(state['status'], 'done')
        self.assertContains(self.client.get('/manage/optimize-images/'), 'Picha 3: 1.5 MB')

    def test_preview_haibadilishi_kitu(self):
        self.client.force_login(self.boss)
        with mock.patch('threading.Thread') as T:
            self.client.post('/manage/optimize-images/', {'mode': 'preview'})
        from apps import management_views as mv
        calls = [c for c in T.call_args_list if c.kwargs.get('target') is mv._run_optimize_images]
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0].kwargs['args'], (False,))


class NewsroomFactsTest(TestCase):
    """AI newsroom inaandika kutoka habari KAMILI, inaweka chanzo na kuonyesha mashaka.

    Des 14 2026 rasimu zilibuni "Geneva" na mikataba kwa sababu AI ilipewa kichwa tu.
    """
    SOURCE = ('Serengeti National Park was named World\'s Leading National Park at the 2026 '
              'World Travel Awards Grand Final, held at the new Serengeti Visitor Centre on '
              '12 December. ' * 8)
    EVENT = {'title': 'Serengeti crowned world\'s best', 'source': 'Daily News',
             'link': 'https://dailynews.co.tz/serengeti/', 'summary': 'Short summary.'}

    def _write(self, chat_replies, **event):
        import json
        from apps import news_blog as nb
        replies = iter(json.dumps(r) for r in chat_replies)
        calls = []

        def fake_chat(client, messages, temperature=0.5, max_tokens=1500, attempts=4):
            calls.append({'temperature': temperature, 'user': messages[-1]['content']})
            return next(replies)

        ev = dict(self.EVENT, **event)
        with mock.patch('apps.blog_ai._client', return_value=object()), \
             mock.patch.object(nb, '_chat', side_effect=fake_chat), \
             mock.patch.object(nb, 'fetch_article_text', return_value=''):
            ok, art = nb.write_article(ev, 'Tech')
        return ok, art, calls

    def test_short_source_is_skipped_not_guessed(self):
        ok, msg, calls = self._write([], full_text='Only a headline.')
        self.assertFalse(ok)
        self.assertIn('chanzo kifupi', msg)
        self.assertEqual(calls, [])          # AI haikuitwa kabisa

    def test_full_source_goes_to_ai_with_low_temperature_and_source_link(self):
        article = {'title': 'Serengeti named World\'s Leading National Park', 'excerpt': 'x',
                   'body': '<p>Serengeti won.</p>', 'editor_questions': ['Will tour bookings grow?']}
        ok, art, calls = self._write([article, {'unsupported': []}], full_text=self.SOURCE)
        self.assertTrue(ok, art)
        self.assertIn('Serengeti Visitor Centre', calls[0]['user'])   # habari kamili ilitumwa
        self.assertLessEqual(calls[0]['temperature'], 0.2)
        self.assertIn('href="https://dailynews.co.tz/serengeti/"', art['body'])
        self.assertIn('[[EDITOR-INSIGHT]]', art['body'])                # mhariri bado anahitajika
        self.assertNotIn('Check before publishing', art['body'])

    def test_unsupported_claims_are_listed_for_the_editor(self):
        article = {'title': 'Serengeti wins', 'excerpt': 'x',
                   'body': '<p>The awards were presented in Geneva.</p>'}
        ok, art, _ = self._write([article, {'unsupported': ['presented in Geneva']}],
                                 full_text=self.SOURCE)
        self.assertTrue(ok)
        self.assertIn('Check before publishing', art['body'])
        self.assertIn('presented in Geneva', art['body'])

    def test_page_text_skips_menus_and_reader_comments(self):
        from apps.news_blog import _html_to_text
        html = ('<header><p>Home News Sports Business Opinion Contact Us Subscribe</p></header>'
                '<article><p>Serengeti National Park was named World\'s Leading National Park.</p>'
                '<div class="comments"><div><p>Reader: beer causes many diseases in our village.</p>'
                '</div></div><p>Kilimanjaro won World\'s Leading Mountain Tourism Destination.</p>'
                '</article>')
        text = _html_to_text(html)
        self.assertIn('Kilimanjaro won', text)
        self.assertNotIn('beer', text)
        self.assertNotIn('Subscribe', text)


class ExpiredDomainDailyAlertTest(TestCase):
    """William (Des 22 2026): domain iliyoisha (mmexy.com) ilileta alert kila saa 6; sasa ni mara moja kwa siku."""

    def setUp(self):
        import datetime
        from .models import Client, DomainRecord, ManagedWebsite
        today = datetime.date.today()
        c = Client.objects.create(name='Mmexy', email='m@x.co.tz')
        self.site = ManagedWebsite.objects.create(client=c, name='mmexy.com', url='https://mmexy.com', status='active',
                                                  hosting_start_date=today, hosting_end_date=today + datetime.timedelta(days=100),
                                                  monthly_cost=1)
        DomainRecord.objects.create(website=self.site, domain_name='mmexy.com',
                                    registration_date=today - datetime.timedelta(days=400),
                                    expiry_date=today - datetime.timedelta(days=11), renewal_cost=1)

    def _expired(self):
        from . import alerts
        return [a for a in alerts.collect(self.site) if a.key.startswith('domexp:')]

    def test_expired_domain_alert_waits_a_day_not_six_hours(self):
        import datetime
        from django.utils import timezone
        from . import alerts
        from .models import IntegrationAuditLog
        found = self._expired()
        self.assertEqual([a.title for a in found], ['Domain IMEISHA'])
        with mock.patch('apps.alerts.notify'):
            self.assertEqual(len(alerts.dispatch(found)), 1)
            log = IntegrationAuditLog.objects.filter(action='alert').latest('created_at')
            IntegrationAuditLog.objects.filter(pk=log.pk).update(created_at=timezone.now() - datetime.timedelta(hours=7))
            self.assertEqual(alerts.dispatch(self._expired()), [])        # saa 7 baadaye: bado
            IntegrationAuditLog.objects.filter(pk=log.pk).update(created_at=timezone.now() - datetime.timedelta(hours=25))
            self.assertEqual(len(alerts.dispatch(self._expired())), 1)    # siku moja baadaye: ndiyo

    def test_other_critical_alerts_still_repeat_every_six_hours(self):
        from . import alerts
        a = alerts.Alert('down:1', 'critical', 'Site iko chini', 'x', self.site)
        self.assertIsNone(a.every)
        self.assertEqual(alerts.COOLDOWN['critical'].total_seconds(), 6 * 3600)


class NewsroomSourceMixTest(TestCase):
    """Newsroom isipendelee chanzo kimoja (Jan 1 2027: habari nyingi zilitoka TechCabal tu)."""

    def _feed(self, src, n):
        return [{'title': f'{src} {i}', 'source': src, 'link': f'https://{src}/{i}'} for i in range(n)]

    def test_vichwa_kwa_zamu_kila_chanzo_kinafika(self):
        from apps.news_blog import interleave
        big, small, tz = self._feed('techcabal', 30), self._feed('techpoint', 20), self._feed('dailynews', 3)
        out = interleave([big, small, tz], 40)
        self.assertEqual(len(out), 40)
        self.assertEqual({o['source'] for o in out[:3]}, {'techcabal', 'techpoint', 'dailynews'})
        self.assertEqual(sum(o['source'] == 'dailynews' for o in out), 3)

    def test_chanzo_kimoja_hakizidi_kikomo(self):
        from apps.news_blog import cap_per_source
        items = self._feed('techcabal', 6) + self._feed('bbc', 2) + self._feed('dailynews', 2)
        picked = cap_per_source(items, 5, max_per_source=2)
        self.assertEqual(len(picked), 5)
        self.assertLessEqual(sum(p['source'] == 'techcabal' for p in picked), 2)

    def test_chanzo_kimoja_tu_bado_kinajaza(self):
        from apps.news_blog import cap_per_source
        self.assertEqual(len(cap_per_source(self._feed('techcabal', 8), 5, max_per_source=2)), 5)

    def test_bila_ai_bado_mchanganyiko(self):
        from unittest import mock
        from apps import news_blog
        items = news_blog.interleave([self._feed('techcabal', 10), self._feed('bbc', 10)], 20)
        with mock.patch('apps.blog_ai._client', return_value=None):
            picked = news_blog.select_top(items, 4, 'x')
        self.assertEqual(sum(p['source'] == 'techcabal' for p in picked), 2)


class NewsroomFeedDiscoveryTest(TestCase):
    """The Citizen: link ya RSS inatafutwa kwenye ukurasa wao (Jan 1 2027)."""

    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def test_rss_inapatikana_kwenye_ukurasa(self):
        from unittest import mock
        from apps import news_blog
        html = ('<head><link rel="stylesheet" href="/a.css">'
                '<link rel="alternate" type="application/rss+xml" title="Business" href="/service/rss/business.xml">'
                '<link type="application/rss+xml" rel="alternate" href="https://www.thecitizen.co.tz/service/rss/all.xml"></head>')
        resp = mock.Mock(status_code=200, text=html)
        with mock.patch('requests.get', return_value=resp):
            feeds = news_blog.expand_feeds(['https://bbc/rss', 'discover:https://www.thecitizen.co.tz/tanzania/business'])
        self.assertEqual(feeds, ['https://bbc/rss', 'https://www.thecitizen.co.tz/service/rss/business.xml',
                                 'https://www.thecitizen.co.tz/service/rss/all.xml'])

    def test_ukurasa_ukishindwa_chanzo_kinarukwa(self):
        from unittest import mock
        from apps import news_blog
        with mock.patch('requests.get', side_effect=OSError('down')):
            self.assertEqual(news_blog.expand_feeds(['discover:https://x.example/biz', 'https://bbc/rss']),
                             ['https://bbc/rss'])

    def test_citizen_iko_kwenye_dawati(self):
        from apps.news_blog import DESK_FEEDS
        self.assertTrue(any('thecitizen.co.tz' in f for f in DESK_FEEDS))
