"""
Kuelekeza wageni kwenye domain rasmi: www.jamiitek.com.

Tatizo: jamiitek.onrender.com na jamiitek.com (bila www) zilionyesha tovuti
nzima bila kuelekeza popote. Search engines zilikuwa zinaorodhesha nakala ya
onrender.com badala ya www.jamiitek.com (Des 2026).

Tunaelekeza (301) KURASA ZA WAGENI tu — GET/HEAD kwenye host hizo mbili.
Hatuguswi:
  • maombi ya POST/PUT n.k. (fomu, webhooks za WhatsApp/Pesapal/Brevo);
  • njia za mashine (webhooks, cron, API, bridge, malipo) hata zikiwa GET,
    kwa sababu Meta inathibitisha webhook kwa GET na huduma za nje
    zimewekwa na URL ya onrender;
  • admin/manage/portal, ili staff wasipoteze session wakiwa onrender;
  • domain za wateja wa builder (CNAME → onrender, lakini Host ni yao).
"""
from django.conf import settings
from django.http import HttpResponsePermanentRedirect

REDIRECT_HOSTS = {'jamiitek.com', 'jamiitek.onrender.com'}

SKIP_PREFIXES = (
    '/api/', '/cron/', '/tasks/', '/webhooks/', '/webhook/', '/pay/',
    '/chatbot/webhook', '/chatbot/bridge/', '/bridge/', '/wafanyakazi/api/',
    '/admin/', '/manage/', '/portal/', '/static/', '/media/',
)


class CanonicalHostMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        self.target = getattr(settings, 'SITE_URL', 'https://www.jamiitek.com').rstrip('/')

    def __call__(self, request):
        host = request.get_host().split(':')[0].lower()
        if (
            host in REDIRECT_HOSTS
            and request.method in ('GET', 'HEAD')
            and not request.path.startswith(SKIP_PREFIXES)
        ):
            return HttpResponsePermanentRedirect(self.target + request.get_full_path())
        return self.get_response(request)
