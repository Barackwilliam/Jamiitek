"""Fomu ya maoni ya wateja (/feedback/): inahifadhi, inazuia spam, na kila mteja anaona link ya Google."""
from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from apps.contact import contact
from apps.site_content import ClientFeedback, Testimonial


def _post(client, **extra):
    data = {'name': 'Juma Hassan', 'business': 'Mushi Traders', 'website': 'mushi.co.tz',
            'rating': '5', 'quote': 'Walitengeneza website nzuri kwa wakati.', 'nt': '9000'}
    data.update(extra)
    return client.post(reverse('client_feedback'), data)


class FeedbackFormTest(TestCase):
    def setUp(self):
        cache.clear()

    def test_ukurasa_unafunguka_kwa_lugha_zote_mbili_na_haupo_google(self):
        en = self.client.get(reverse('client_feedback'))
        sw = self.client.get(reverse('client_feedback') + '?lang=sw')
        self.assertContains(en, 'How did')
        self.assertContains(sw, 'Tulifanyaje')
        self.assertContains(en, 'noindex')

    def test_maoni_yanahifadhiwa_na_ruhusa(self):
        r = _post(self.client, allow_publish='on')
        self.assertRedirects(r, reverse('client_feedback_thanks'))
        fb = ClientFeedback.objects.get()
        self.assertEqual((fb.rating, fb.allow_publish), (5, True))

    def test_link_ya_google_inaonyeshwa_hata_kwa_nyota_moja(self):
        # Google hairuhusu "review gating": kila mteja anaona link
        _post(self.client, rating='1')
        r = self.client.get(reverse('client_feedback_thanks'))
        self.assertContains(r, contact()['google_review'])
        self.assertContains(r, 'Walitengeneza website nzuri')

    def test_ukurasa_wa_shukrani_unaonyesha_hatua_za_kubandika(self):
        # Wateja walikuwa wakiweka nyota tu Google; hatua zinawaonyesha wabandike maneno
        _post(self.client, lang='sw')
        r = self.client.get(reverse('client_feedback_thanks') + '?lang=sw')
        self.assertContains(r, 'Nakili maneno, fungua Google')
        self.assertContains(r, 'Paste (Bandika)')
        self.assertContains(r, 'id="fbGoogle"')

    def test_kiswahili_kinabaki_baada_ya_kutuma(self):
        r = _post(self.client, lang='sw')
        self.assertRedirects(r, reverse('client_feedback_thanks') + '?lang=sw')

    def test_sehemu_zinazokosekana_zinaonyesha_kosa(self):
        r = _post(self.client, quote='', rating='')
        self.assertContains(r, 'Please add your name')
        self.assertFalse(ClientFeedback.objects.exists())

    def test_bot_hazihifadhiwi(self):
        _post(self.client, company_website='spam.com')
        _post(self.client, nt='300')
        self.assertFalse(ClientFeedback.objects.exists())

    def test_kikomo_kwa_ip(self):
        for _ in range(7):
            _post(self.client)
        self.assertEqual(ClientFeedback.objects.count(), 5)

    def test_admin_inatengeneza_testimonial_iliyofichwa_kwa_walioruhusu_tu(self):
        ndiyo = ClientFeedback.objects.create(name='A', business='B', rating=5, quote='Safi', allow_publish=True)
        hapana = ClientFeedback.objects.create(name='C', business='D', rating=4, quote='Poa', allow_publish=False)
        User.objects.create_superuser('boss', 'b@x.com', 'pw-12345-xyz')
        self.client.login(username='boss', password='pw-12345-xyz')
        self.client.post(reverse('admin:apps_clientfeedback_changelist'),
                         {'action': 'make_testimonial', '_selected_action': [ndiyo.pk, hapana.pk]})
        t = Testimonial.objects.get()
        self.assertEqual((t.name, t.role, t.is_active), ('A', 'B', False))
        hapana.refresh_from_db()
        self.assertIsNone(hapana.testimonial)
