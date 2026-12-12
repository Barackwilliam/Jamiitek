"""
JamiiBot — kujifunza kutoka link ya tovuti, faili au maandishi (BotDocument).
"""
import io
import socket
import zipfile
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, SimpleTestCase

from apps.chatbot import documents
from apps.tests_jamiibot_brain import _BotMixin


def _addr(ip):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, '', (ip, 443))]


def _resp(status=200, body=b'', ctype='text/html; charset=utf-8', location=None):
    r = mock.Mock(status_code=status, encoding='utf-8')
    r.headers = {'Content-Type': ctype}
    if location:
        r.headers['Location'] = location
    r.iter_content.return_value = [body]
    return r


def _docx(paragraphs):
    w = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    body = ''.join(f'<w:p><w:r><w:t>{p}</w:t></w:r></w:p>' for p in paragraphs)
    xml = f'<?xml version="1.0"?><w:document xmlns:w="{w}"><w:body>{body}</w:body></w:document>'
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        z.writestr('word/document.xml', xml)
    return buf.getvalue()


PAGE = b"""<html><head><title>Duka Bora</title><script>var x='siri 99,999';</script></head>
<body><h1>Karibu Duka Bora</h1><p>Tunauza viatu vya ngozi Kariakoo.</p>
<ul><li>Viatu vya ngozi: TZS 45,000</li><li>Sandals: TZS 15,000</li></ul>
<a href="/contact">Contact</a><a href="https://other.example/x">Nje</a>
<a href="/logo.png">Logo</a>
<footer>Tupo Mtaa wa Congo, wazi saa 2 asubuhi hadi saa 12 jioni.</footer></body></html>"""

CONTACT = b"""<html><head><title>Contact</title></head><body>
<p>Delivery Dar es Salaam ni TZS 5,000.</p></body></html>"""


class ChunkAndHtmlTests(SimpleTestCase):
    def test_chunks_join_short_paragraphs_and_split_long_ones(self):
        text = "Aya ya kwanza.\n\nAya ya pili.\n\n" + ("Sentensi ndefu sana hapa. " * 80)
        parts = documents.chunks(text, size=300)
        self.assertTrue(parts[0].startswith("Aya ya kwanza.\nAya ya pili."))
        self.assertTrue(all(len(p) <= 300 for p in parts))
        self.assertGreater(len(parts), 3)

    def test_html_drops_scripts_keeps_footer_and_lists(self):
        title, text, links = documents.html_to_text(PAGE.decode())
        self.assertEqual(title, "Duka Bora")
        self.assertNotIn("siri", text)
        self.assertIn("- Viatu vya ngozi: TZS 45,000", text)
        self.assertIn("Mtaa wa Congo", text)
        self.assertIn("/contact", links)


class UrlSafetyTests(SimpleTestCase):
    def check(self, url, ip='93.184.216.34'):
        with mock.patch('apps.chatbot.documents.socket.getaddrinfo', return_value=_addr(ip)):
            documents._check_url(url)

    def test_private_and_internal_addresses_are_refused(self):
        for ip in ('127.0.0.1', '10.0.0.5', '192.168.1.1', '169.254.169.254', '::1'):
            with self.subTest(ip=ip), self.assertRaises(documents.DocError):
                with mock.patch('apps.chatbot.documents.socket.getaddrinfo',
                                return_value=[(socket.AF_INET6 if ':' in ip else socket.AF_INET,
                                               socket.SOCK_STREAM, 6, '', (ip, 443))]):
                    documents._check_url('https://example.com/')

    def test_odd_schemes_ports_and_passwords_are_refused(self):
        for url in ('ftp://example.com/', 'https://example.com:8080/', 'https://u:p@example.com/',
                    'file:///etc/passwd', 'javascript:alert(1)'):
            with self.subTest(url=url), self.assertRaises(documents.DocError):
                self.check(url)

    def test_public_site_is_allowed(self):
        self.check('https://example.com/bei')

    def test_redirect_to_internal_address_is_refused(self):
        def addr(host, *a, **k):
            return _addr('127.0.0.1' if host == 'internal.example' else '93.184.216.34')
        with mock.patch('apps.chatbot.documents.socket.getaddrinfo', side_effect=addr), \
             mock.patch('apps.chatbot.documents.requests.get',
                        return_value=_resp(302, location='http://internal.example/admin')) as get:
            with self.assertRaises(documents.DocError):
                documents.read_url('https://example.com/')
        self.assertEqual(get.call_count, 1)
        self.assertFalse(get.call_args.kwargs['allow_redirects'])


class ReadUrlTests(SimpleTestCase):
    def test_reads_page_and_same_site_pages_only(self):
        pages = {'https://duka.example/': _resp(body=PAGE),
                 'https://duka.example/contact': _resp(body=CONTACT)}
        with mock.patch('apps.chatbot.documents.socket.getaddrinfo', return_value=_addr('93.184.216.34')), \
             mock.patch('apps.chatbot.documents.requests.get', side_effect=lambda u, **k: pages[u]) as get:
            title, text = documents.read_url('duka.example/')
        self.assertEqual(title, "Duka Bora")
        self.assertIn("TZS 45,000", text)
        self.assertIn("Delivery Dar es Salaam ni TZS 5,000.", text)
        opened = [c.args[0] for c in get.call_args_list]
        self.assertNotIn('https://other.example/x', opened)
        self.assertNotIn('https://duka.example/logo.png', opened)

    def test_page_without_text_is_refused(self):
        with mock.patch('apps.chatbot.documents.socket.getaddrinfo', return_value=_addr('93.184.216.34')), \
             mock.patch('apps.chatbot.documents.requests.get', return_value=_resp(body=b'<html><body></body></html>')):
            with self.assertRaises(documents.DocError):
                documents.read_url('https://duka.example/')


class FileTests(SimpleTestCase):
    def test_word_file(self):
        f = SimpleUploadedFile('Bei Zetu.docx', _docx(['Menyu ya leo', 'Chipsi kuku: TZS 7,000']))
        title, text = documents.read_file(f)
        self.assertEqual(title, 'Bei Zetu')
        self.assertIn('Chipsi kuku: TZS 7,000', text)

    def test_text_file(self):
        f = SimpleUploadedFile('maswali.txt', 'Tunafungua Jumapili pia.\n\nDelivery bure.'.encode())
        self.assertIn('Delivery bure.', documents.read_file(f)[1])

    def test_wrong_type_and_large_file_are_refused(self):
        with self.assertRaises(documents.DocError):
            documents.read_file(SimpleUploadedFile('virus.exe', b'MZ' * 50))
        big = SimpleUploadedFile('kubwa.txt', b'a' * (documents.FILE_MAX_BYTES + 1))
        with self.assertRaises(documents.DocError):
            documents.read_file(big)


class SaveAndBrainTests(_BotMixin, TestCase):
    def test_limits_on_count_and_length(self):
        self.make_bot()
        with mock.patch.object(documents, 'DOC_MAX_CHARS', 500):
            doc, cut = documents.save(self.bot, 'text', 'Ndefu', '', 'neno ' * 400)
        self.assertTrue(cut)
        self.assertEqual(doc.chars, 500)
        with mock.patch.object(documents, 'MAX_DOCS', 1):
            with self.assertRaises(documents.DocError):
                documents.save(self.bot, 'text', 'Ya pili', '', 'maandishi mengine hapa')

    def test_small_document_goes_into_the_prompt_whole(self):
        self.make_bot()
        documents.save(self.bot, 'text', 'Delivery', '', 'Tunapeleka Arusha kwa TZS 10,000.')
        prompt = self.bot.build_system_prompt(question='mnapeleka arusha?')
        self.assertIn('TAARIFA KUTOKA TOVUTI NA NYARAKA ZETU', prompt)
        self.assertIn('Tunapeleka Arusha kwa TZS 10,000.', prompt)

    def test_large_document_sends_only_matching_parts(self):
        self.make_bot()
        filler = '\n\n'.join(f'Aya ya historia ya kampuni namba {i}. ' + 'maelezo ' * 60 for i in range(40))
        text = filler + '\n\nUdhamini: kila kiatu kina udhamini wa miezi sita.\n\n' + filler
        documents.save(self.bot, 'file', 'Brosha', 'brosha.pdf', text)
        prompt = self.bot.build_system_prompt(question='viatu vina udhamini?')
        self.assertIn('udhamini wa miezi sita', prompt)
        self.assertIn('[Brosha]', prompt)
        self.assertLess(prompt.count('historia ya kampuni'), 5)

    def test_switched_off_document_is_not_used(self):
        self.make_bot()
        doc, _ = documents.save(self.bot, 'text', 'Zamani', '', 'Bei ya zamani TZS 1,000,000.')
        doc.is_active = False
        doc.save()
        self.assertNotIn('1,000,000', self.bot.build_system_prompt(question='bei?'))

    def test_guard_accepts_a_price_from_a_document(self):
        from apps.chatbot import brain, guard
        self.make_bot()
        documents.save(self.bot, 'text', 'Bei', '', 'Kofia: TZS 12,500')
        ok, _ = guard.check('Kofia ni TZS 12,500.', brain.all_knowledge_text(self.bot))
        self.assertTrue(ok)
        ok, problems = guard.check('Kofia ni TZS 13,000.', brain.all_knowledge_text(self.bot))
        self.assertFalse(ok)


class PortalTests(_BotMixin, TestCase):
    def setUp(self):
        self.make_bot()
        self.client.force_login(self.bot.client.user)

    def test_paste_text_toggle_and_delete(self):
        from apps.chatbot.models import BotDocument
        r = self.client.post('/chatbot/knowledge/', {'action': 'add_text', 'title': 'Delivery',
                                                     'text': 'Delivery ni siku 2.'})
        self.assertEqual(r.status_code, 302)
        doc = BotDocument.objects.get(bot=self.bot)
        self.assertEqual(doc.title, 'Delivery')

        page = self.client.get('/chatbot/knowledge/')
        self.assertContains(page, 'Teach from your website or files')
        self.assertContains(page, 'Delivery')

        self.client.post(f'/chatbot/knowledge/source/{doc.id}/', {'action': 'toggle'})
        doc.refresh_from_db()
        self.assertFalse(doc.is_active)
        self.client.post(f'/chatbot/knowledge/source/{doc.id}/', {'action': 'delete'})
        self.assertFalse(BotDocument.objects.exists())

    def test_upload_file(self):
        from apps.chatbot.models import BotDocument
        f = SimpleUploadedFile('menyu.docx', _docx(['Wali nyama: TZS 6,000']))
        self.client.post('/chatbot/knowledge/', {'action': 'add_file', 'file': f})
        self.assertIn('Wali nyama', BotDocument.objects.get(bot=self.bot).content)

    def test_bad_link_shows_a_message_and_saves_nothing(self):
        from apps.chatbot.models import BotDocument
        with mock.patch('apps.chatbot.documents.socket.getaddrinfo', return_value=_addr('127.0.0.1')):
            r = self.client.post('/chatbot/knowledge/', {'action': 'add_url', 'url': 'http://localhost/'},
                                 follow=True)
        self.assertContains(r, "isn&#x27;t a public website")
        self.assertFalse(BotDocument.objects.exists())

    def test_cannot_touch_another_owners_document(self):
        from django.contrib.auth.models import User
        from apps.chatbot.models import BotConfig, BotDocument, ChatbotClient
        other_user = User.objects.create_user('mwingine', 'm@x.com', 'x')
        other_client = ChatbotClient.objects.create(user=other_user, full_name='M', business_name='M',
                                                    email='m@x.com')
        other_bot = BotConfig.objects.create(client=other_client, bot_name='M', business_name='M')
        doc = BotDocument.objects.create(bot=other_bot, kind='text', title='Siri', content='siri')
        r = self.client.post(f'/chatbot/knowledge/source/{doc.id}/', {'action': 'delete'})
        self.assertEqual(r.status_code, 404)
        self.assertTrue(BotDocument.objects.filter(id=doc.id).exists())


# ── Mmiliki anaona kilichosomwa (Dec 12) ─────────────────────────

APP_PAGE = b"""<html><head><title>JamiiLite 5G</title>
<meta name="description" content="JamiiLite 5G ni mfumo wa kuuza WiFi hotspot kwa wenye router za MikroTik.">
</head><body><div id="root"></div>
<a href="/login/">Ingia</a><a href="/jisajili/">Jisajili</a><a href="/bei/">Bei</a></body></html>"""
BEI = b"<html><head><title>Bei</title></head><body><p>Kifurushi cha saa moja ni TZS 500.</p></body></html>"


class WhatWasReadTests(_BotMixin, TestCase):
    def setUp(self):
        self.make_bot()
        self.client.force_login(self.bot.client.user)

    def _read(self, pages):
        with mock.patch('apps.chatbot.documents.socket.getaddrinfo', return_value=_addr('93.184.216.34')), \
             mock.patch('apps.chatbot.documents.requests.get', side_effect=lambda u, **k: pages[u]) as get:
            r = self.client.post('/chatbot/knowledge/', {'action': 'add_url', 'url': 'https://wifi.example/'},
                                 follow=True)
        return r, [c.args[0] for c in get.call_args_list]

    def test_meta_text_is_kept_and_login_pages_are_skipped(self):
        from apps.chatbot.models import BotDocument
        r, opened = self._read({'https://wifi.example/': _resp(body=APP_PAGE),
                                'https://wifi.example/bei/': _resp(body=BEI)})
        doc = BotDocument.objects.get(bot=self.bot)
        self.assertIn('mfumo wa kuuza WiFi hotspot', doc.content)
        self.assertIn('TZS 500', doc.content)
        self.assertNotIn('https://wifi.example/login/', opened)
        self.assertNotIn('https://wifi.example/jisajili/', opened)
        # Mmiliki anaona kurasa zilizosomwa, idadi ya herufi na onyo la maandishi machache
        self.assertEqual([p for p, _n in documents.pages_of(doc)],
                         ['https://wifi.example/', 'https://wifi.example/bei/'])
        self.assertContains(r, '2 pages')
        self.assertContains(r, 'Only ')
        self.assertContains(r, 'See what Bora read')
        self.assertContains(r, 'https://wifi.example/bei/')

    def test_old_document_without_marks_shows_its_source(self):
        from apps.chatbot.models import BotDocument
        doc = BotDocument.objects.create(bot=self.bot, kind='url', title='T',
                                         source='https://x.example/', content='Maandishi ya zamani.')
        self.assertEqual(documents.pages_of(doc), [('https://x.example/', 20)])

    def test_read_again_replaces_the_text(self):
        from apps.chatbot.models import BotDocument
        doc = BotDocument.objects.create(bot=self.bot, kind='url', title='Zamani',
                                         source='https://wifi.example/', content='tupu')
        with mock.patch('apps.chatbot.documents.socket.getaddrinfo', return_value=_addr('93.184.216.34')), \
             mock.patch('apps.chatbot.documents.requests.get',
                        side_effect=lambda u, **k: {'https://wifi.example/': _resp(body=APP_PAGE),
                                                    'https://wifi.example/bei/': _resp(body=BEI)}[u]):
            self.client.post(f'/chatbot/knowledge/source/{doc.id}/', {'action': 'refresh'})
        doc.refresh_from_db()
        self.assertEqual(doc.title, 'JamiiLite 5G')
        self.assertIn('TZS 500', doc.content)

    def test_test_box_shows_the_matching_website_part(self):
        from apps.chatbot.models import BotDocument, BotFAQ
        for i in range(40):     # maarifa makubwa: bot inachagua
            BotFAQ.objects.create(bot=self.bot, question=f"Swali la viatu namba {i}",
                                  answer="Viatu vya ngozi vinapatikana dukani kila siku " * 3)
        BotDocument.objects.create(bot=self.bot, kind='url', title='JamiiLite 5G', source='https://wifi.example/',
                                   content='Ukurasa: https://wifi.example/\nJamiiLite 5G ni mfumo wa WiFi hotspot.')
        r = self.client.get('/chatbot/knowledge/', {'jaribu': 'Unaijua Jamiilite?'})
        self.assertContains(r, 'Website / file')
        self.assertContains(r, 'mfumo wa WiFi hotspot')
        self.assertEqual(r.context['trial']['docs_used'], 1)

        r = self.client.get('/chatbot/knowledge/', {'jaribu': 'Mnauza magari?'})
        self.assertContains(r, 'Nothing from your website or files matched')


# ── Kuchambua na kupanga kabla ya kuhifadhi (digest.py) ─────────

PANGWA = """## Huduma na bidhaa
- JamiiLite 5G: mfumo wa kuuza WiFi hotspot kwa vocha.

## Bei na vifurushi
- Kifurushi cha saa moja: TZS 500."""


class CleanPagesTests(SimpleTestCase):
    def test_menu_buttons_cookies_and_repeats_are_dropped(self):
        from apps.chatbot.digest import clean_pages
        p1 = "Ukurasa: https://a.example/\nNyumbani\nIngia\nJamiiLite 5G ni mfumo wa WiFi.\n© 2025 JamiiTek"
        p2 = ("Ukurasa: https://a.example/bei/\nNyumbani\nWe use cookies to improve your experience.\n"
              "Kifurushi cha saa moja ni TZS 500.\n© 2025 JamiiTek")
        a, b = clean_pages([p1, p2])
        self.assertNotIn('Nyumbani', a + b)
        self.assertNotIn('Ingia', a)
        self.assertNotIn('cookies', b)
        self.assertIn('JamiiLite 5G ni mfumo wa WiFi.', a)
        self.assertIn('TZS 500', b)
        # Mstari unaojirudia unabaki mara moja tu; alama za kurasa zinabaki zote
        self.assertEqual((a + b).count('© 2025 JamiiTek'), 1)
        self.assertTrue(b.startswith('Ukurasa: https://a.example/bei/'))


class OrganizeTests(_BotMixin, TestCase):
    def setUp(self):
        self.make_bot()

    def test_invented_numbers_are_removed(self):
        from apps.chatbot.digest import _drop_invented
        out = _drop_invented("- Bei: TZS 500\n- Simu: 0750 910 158\n- Bei ya mwezi: TZS 20,000\n- Saa 24",
                             "Bei TZS 500. Piga 0750910158. Tupo wazi saa 24.")
        self.assertIn('TZS 500', out)
        self.assertIn('0750 910 158', out)
        self.assertIn('Saa 24', out)
        self.assertNotIn('20,000', out)

    def test_organized_text_is_saved_with_pages_and_counts(self):
        raw = "Ukurasa: https://a.example/\nJamiiLite 5G ni mfumo wa kuuza WiFi hotspot.\n\n" \
              "Ukurasa: https://a.example/bei/\nKifurushi cha saa moja ni TZS 500."
        with mock.patch('apps.chatbot.digest._ask', return_value=('```\n' + PANGWA + '\n```', '')):
            content, state, _why = documents.prepare(self.bot, 'url', 'JamiiLite', raw)
        self.assertEqual(state, 'ok')
        doc, _cut = documents.save(self.bot, 'url', 'JamiiLite', 'https://a.example/', content)
        self.assertEqual(documents.body_of(doc.content), PANGWA)
        self.assertEqual(documents.organized_from(doc), len(documents.body_of(raw)))
        self.assertEqual([u for u, _n in documents.pages_of(doc)],
                         ['https://a.example/', 'https://a.example/bei/'])
        self.assertEqual(documents.warnings(doc), [])
        # Bot inasoma maandishi yaliyopangwa tu, si mistari ya alama
        pieces = ' '.join(documents.chunks(documents.body_of(doc.content)))
        self.assertNotIn('Imepangwa', pieces)

    def test_nothing_useful_is_refused(self):
        with mock.patch('apps.chatbot.digest._ask', return_value=('HAKUNA', '')):
            with self.assertRaises(documents.DocError):
                documents.prepare(self.bot, 'url', 'Ingia', "Ukurasa: https://a.example/\nIngia kwenye akaunti yako")

    def test_without_ai_the_text_is_kept_as_read(self):
        raw = "Ukurasa: https://a.example/\nKifurushi cha saa moja ni TZS 500."
        with mock.patch('apps.chatbot.digest.ai_engine.jamiibot_gemini_key', return_value=''):
            content, state, why = documents.prepare(self.bot, 'url', 'Bei', raw)
        self.assertEqual(state, 'raw')
        self.assertIn("isn't set up", why)
        self.assertEqual(content, raw)

    def test_pasted_text_is_not_sent_to_ai(self):
        with mock.patch('apps.chatbot.digest._ask') as ask:
            content, state, _why = documents.prepare(self.bot, 'text', 'Notes', 'Tunafunga saa 12 jioni.')
        ask.assert_not_called()
        self.assertEqual((content, state), ('Tunafunga saa 12 jioni.', 'pasted'))

    def test_gemini_call_and_cooldown(self):
        from apps.chatbot import digest
        from django.core.cache import cache
        cache.delete(digest.ai_engine.GEMINI_COOL_KEY)
        ok = mock.Mock(status_code=200)
        ok.json.return_value = {'candidates': [{'content': {'parts': [{'text': PANGWA}]}, 'finishReason': 'STOP'}]}
        with mock.patch('apps.chatbot.digest.ai_engine.jamiibot_gemini_key', return_value='k'), \
             mock.patch('apps.llm.requests.post', return_value=ok) as post:
            text, state, _why = digest.organize(self.bot, 'url', 'T', 'JamiiLite 5G hotspot. Saa moja TZS 500.')
        self.assertEqual(state, 'ok')
        self.assertIn('TZS 500', text)
        self.assertIn('JamiiLite 5G hotspot', post.call_args.kwargs['json']['contents'][0]['parts'][0]['text'])

        busy = mock.Mock(status_code=429, text='RESOURCE_EXHAUSTED quota')
        with mock.patch('apps.chatbot.digest.ai_engine.jamiibot_gemini_key', return_value='k'), \
             mock.patch('apps.llm.requests.post', return_value=busy):
            _text, state, why = digest.organize(self.bot, 'url', 'T', 'x')
        self.assertEqual((state, why), ('raw', digest.BUSY))
        self.assertTrue(cache.get(digest.ai_engine.GEMINI_COOL_KEY))
        # Wakati wa kupumzika Gemini haiitwi kabisa, na mmiliki anaambiwa sababu
        with mock.patch('apps.chatbot.digest.ai_engine.jamiibot_gemini_key', return_value='k'), \
             mock.patch('apps.llm.requests.post') as post:
            self.assertEqual(digest.organize(self.bot, 'url', 'T', 'x')[2], digest.BUSY)
        post.assert_not_called()
        cache.delete(digest.ai_engine.GEMINI_COOL_KEY)

    def test_dashboard_says_it_was_organized(self):
        self.client.force_login(self.bot.client.user)
        with mock.patch('apps.chatbot.documents.socket.getaddrinfo', return_value=_addr('93.184.216.34')), \
             mock.patch('apps.chatbot.documents.requests.get',
                        side_effect=lambda u, **k: {'https://wifi.example/': _resp(body=APP_PAGE),
                                                    'https://wifi.example/bei/': _resp(body=BEI)}[u]), \
             mock.patch('apps.chatbot.digest._ask', return_value=(PANGWA, '')):
            r = self.client.post('/chatbot/knowledge/', {'action': 'add_url', 'url': 'https://wifi.example/'},
                                 follow=True)
        self.assertContains(r, 'kept the useful parts and organized them')
        self.assertContains(r, 'Organized from')
        self.assertContains(r, 'See what Bora kept')
        self.assertNotContains(r, 'characters were read')

    def test_dashboard_says_why_it_was_not_organized(self):
        from apps.chatbot import digest
        self.client.force_login(self.bot.client.user)
        with mock.patch('apps.chatbot.documents.socket.getaddrinfo', return_value=_addr('93.184.216.34')), \
             mock.patch('apps.chatbot.documents.requests.get',
                        side_effect=lambda u, **k: {'https://wifi.example/': _resp(body=APP_PAGE),
                                                    'https://wifi.example/bei/': _resp(body=BEI)}[u]), \
             mock.patch('apps.chatbot.digest._ask', return_value=('', digest.BUSY)):
            r = self.client.post('/chatbot/knowledge/', {'action': 'add_url', 'url': 'https://wifi.example/'},
                                 follow=True)
        self.assertContains(r, 'saved as read, without organizing')
        self.assertContains(r, 'about 10 minutes')


class LanguageCopyTests(SimpleTestCase):
    def test_same_page_in_another_language_is_skipped(self):
        home = (b"<html><head><title>W</title></head><body><p>" + b"Huduma ya WiFi hotspot kwa vocha. " * 5 +
                b"</p><a href='/?lang=sw'>Kiswahili</a><a href='/bei/'>Bei</a></body></html>")
        pages = {'https://w.example/': _resp(body=home), 'https://w.example/bei/': _resp(body=BEI)}
        with mock.patch('apps.chatbot.documents.socket.getaddrinfo', return_value=_addr('93.184.216.34')), \
             mock.patch('apps.chatbot.documents.requests.get', side_effect=lambda u, **k: pages[u]) as get:
            documents.read_url('https://w.example/')
        opened = [c.args[0] for c in get.call_args_list]
        self.assertNotIn('https://w.example/?lang=sw', opened)
        self.assertIn('https://w.example/bei/', opened)
