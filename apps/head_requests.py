"""
HEAD bila mwili (body).

Gunicorn HAITOI mwili wa jibu kwenye ombi la HEAD: inatuma ukurasa mzima kama GET
(imethibitishwa na gunicorn 23.0.0, Des 31 2026). Django inaondoa mwili kwenye
`runserver` na test client tu. UptimeRobot inapima `HEAD /` mara 2 kila dakika 5,
kwa hiyo kila kipimo kilikuwa kinashusha ukurasa wa nyumbani wote (~49KB):
karibu 28MB kwa siku, takriban robo ya bandwidth ya bure ya Render.

Middleware hii iko JUU kabisa ya MIDDLEWARE (ya kwanza kupokea ombi, ya mwisho
kuona jibu): inaacha headers zote (pamoja na Content-Length ya GET, kama HTTP
inavyotaka) lakini inaondoa mwili.
"""


class HeadRequestBodyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.method != 'HEAD':
            return response
        if getattr(response, 'streaming', False):
            # FileResponse / StreamingHttpResponse: file linafungwa na
            # response.close() kama kawaida; hatusomi hata kipande kimoja.
            response.streaming_content = iter(())
        else:
            length = response.get('Content-Length')
            if length is None:
                length = str(len(response.content))
            response.content = b''
            response['Content-Length'] = length
        return response
