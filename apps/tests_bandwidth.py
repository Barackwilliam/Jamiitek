"""Bandwidth ya Render (Des 31 2026): HEAD bila mwili."""
import io

from django.conf import settings
from django.http import FileResponse, HttpResponse, StreamingHttpResponse
from django.test import RequestFactory, SimpleTestCase

from apps.head_requests import HeadRequestBodyMiddleware


class HeadRequestBodyTest(SimpleTestCase):
    def run_mw(self, method, response):
        req = getattr(RequestFactory(), method.lower())('/')
        return HeadRequestBodyMiddleware(lambda r: response)(req)

    def test_head_keeps_headers_but_sends_no_body(self):
        resp = HttpResponse(b'x' * 49000, content_type='text/html')
        resp['Cache-Control'] = 'public, max-age=60'
        out = self.run_mw('HEAD', resp)
        self.assertEqual(out.content, b'')
        self.assertEqual(out['Content-Length'], '49000')     # urefu wa GET, kama HTTP inavyotaka
        self.assertEqual(out['Content-Type'], 'text/html')
        self.assertEqual(out['Cache-Control'], 'public, max-age=60')

    def test_head_keeps_existing_content_length(self):
        resp = HttpResponse(b'abc')
        resp['Content-Length'] = '3'
        self.assertEqual(self.run_mw('HEAD', resp)['Content-Length'], '3')

    def test_streaming_and_file_responses_are_emptied(self):
        out = self.run_mw('HEAD', StreamingHttpResponse(iter([b'a' * 1000, b'b' * 1000])))
        self.assertEqual(b''.join(out.streaming_content), b'')
        out = self.run_mw('HEAD', FileResponse(io.BytesIO(b'%PDF' + b'0' * 5000)))
        self.assertEqual(b''.join(out.streaming_content), b'')
        out.close()

    def test_get_is_untouched(self):
        out = self.run_mw('GET', HttpResponse(b'hello'))
        self.assertEqual(out.content, b'hello')

    def test_middleware_is_first(self):
        self.assertEqual(settings.MIDDLEWARE[0], 'apps.head_requests.HeadRequestBodyMiddleware')

