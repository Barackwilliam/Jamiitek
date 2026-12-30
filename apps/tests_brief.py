"""Fomu ya chatbot ya shule: majibu na faili zinaingia Picha & Faili, hakuna sehemu ya lazima, bot zinazuiwa."""
from io import BytesIO
from unittest import mock

from django.contrib.auth.models import User
from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from apps import brief_views, storage
from apps.client_files_models import ClientAlbum, ClientFile


def _png():
    out = BytesIO()
    Image.new('RGB', (900, 500), '#0A2245').save(out, 'PNG')
    return out.getvalue()


@override_settings(OWNER_NOTICE_EMAIL='mmiliki@example.com')
class SchoolBotBriefTest(TestCase):
    def setUp(self):
        cache.clear()
        self.url, self.file_url = reverse('school_bot_brief'), reverse('school_bot_brief_file')
        self.saved = {}

        def put(path, data, content_type):
            self.saved[path] = bytes(data)
            return {'success': True, 'path': path, 'error': ''}
        p = mock.patch.object(storage, 'put_private', side_effect=put)
        p.start()
        self.addCleanup(p.stop)

    def send(self, **data):
        return self.client.post(self.url, {'nt': '60000', **data})

    def upload(self, ticket, name, body, slot='nyaraka'):
        return self.client.post(self.file_url, {'ticket': ticket, 'slot': slot,
                                                'file': SimpleUploadedFile(name, body)})

    def test_ukurasa_hauna_sehemu_ya_lazima_na_unaonyesha_malipo(self):
        html = self.client.get(self.url).content.decode()
        form = html[html.index('id="bfForm"'):html.index('</form>', html.index('id="bfForm"'))]
        self.assertNotIn('required', form)
        self.assertNotIn('optional', form.lower())
        self.assertNotIn('si lazima', form.lower())
        self.assertEqual(form.count('<strong>50%</strong>'), 2)
        self.assertIn('Kabla ya kazi kuanza', form)
        self.assertIn('Baada ya kazi kukamilika', form)
        self.assertIn('noindex', html)
        for s in brief_views.SECTIONS:
            for f in s['fields']:
                self.assertIn(f'name="{f["name"]}"', form)

    def test_majibu_yanaingia_albamu_na_mmiliki_anaarifiwa(self):
        r = self.send(shule='Tumaini <b>School</b>', simu='0712 000 000',
                      msingi=['Kujibu maswali ya kawaida', 'Uongo'], ada='Laki 9\nAwamu 3')
        self.assertTrue(r.json()['ticket'])
        a = ClientAlbum.objects.get()
        self.assertEqual(a.client_name, 'Tumaini <b>School</b>')
        self.assertIn('Kujibu maswali ya kawaida', a.notes)
        self.assertIn('Laki 9\nAwamu 3', a.notes)
        self.assertNotIn('Uongo', a.notes)
        self.assertIn('0712 000 000', mail.outbox[0].body)
        self.assertNotIn('<b>School</b>', mail.outbox[0].alternatives[0][0])

    def test_jibu_moja_tu_linatosha(self):
        self.assertTrue(self.send(tatizo='Simu nyingi').json()['ok'])
        self.assertEqual(ClientAlbum.objects.count(), 1)

    def test_fomu_tupu_haihifadhiwi(self):
        self.assertEqual(self.send().status_code, 400)
        self.assertFalse(ClientAlbum.objects.exists())

    def test_faili_zinaingia_albamu_ya_fomu(self):
        ticket = self.send(shule='Tumaini', files='2').json()['ticket']
        self.assertTrue(self.upload(ticket, 'logo.png', _png(), 'logo').json()['ok'])
        self.assertTrue(self.upload(ticket, 'ada.pdf', b'%PDF-1.4 x').json()['ok'])
        self.assertTrue(self.upload(ticket, 'ada.pdf', b'%PDF-1.4 x').json()['ok'])   # jaribio la pili
        logo, pdf = ClientFile.objects.order_by('id')
        self.assertEqual((logo.kind, logo.ext, logo.client_name), ('logo', 'png', 'Tumaini'))
        self.assertTrue(logo.thumb_path)
        self.assertEqual((pdf.kind, pdf.album.client_name), ('hati', 'Tumaini'))

    def test_faili_mbaya_zinakataliwa(self):
        ticket = self.send(shule='Tumaini').json()['ticket']
        for name, body in (('x.html', b'<script>'), ('x.exe', b'MZ'), ('x.png', b'si picha'), ('x.pdf', b'si pdf')):
            self.assertEqual(self.upload(ticket, name, body).status_code, 400, name)
        with mock.patch.object(brief_views, 'MAX_BYTES', 5):
            self.assertEqual(self.upload(ticket, 'x.pdf', b'%PDF-1.4').status_code, 400)
        self.assertEqual(self.upload('uongo', 'x.pdf', b'%PDF-1.4').status_code, 403)
        self.assertFalse(ClientFile.objects.exists())

    def test_kikomo_cha_faili(self):
        ticket = self.send(shule='Tumaini').json()['ticket']
        with mock.patch.object(brief_views, 'MAX_FILES', 1):
            self.upload(ticket, 'a.pdf', b'%PDF-1')
            self.assertEqual(self.upload(ticket, 'b.pdf', b'%PDF-2').status_code, 400)

    def test_bot_na_maombi_mengi_yanazuiwa(self):
        self.assertEqual(self.send(shule='Bot', jt_tupu='x').json()['ticket'], '')
        self.assertEqual(self.send(shule='Bot', nt='100').json()['ticket'], '')
        self.assertFalse(ClientAlbum.objects.exists())
        with mock.patch.object(brief_views, 'PER_IP_HOUR', 1):
            self.send(shule='A')
            self.assertEqual(self.send(shule='B').status_code, 429)

    def test_staff_anaona_majibu_kwenye_albamu(self):
        self.send(shule='Tumaini', ada='Laki 9')
        self.client.force_login(User.objects.create_superuser('w', 'w@example.com', 'x'))
        r = self.client.get(reverse('client_files') + f'?albamu={ClientAlbum.objects.get().pk}')
        self.assertContains(r, 'Laki 9')

    def test_ukurasa_wa_asante(self):
        self.assertContains(self.client.get(reverse('school_bot_brief_thanks')), 'tumepokea')
