"""Fomu ya maoni ya wateja: /feedback/ (Kiingereza) na /feedback/?lang=sw.

Mmiliki anatuma link hii kwa wateja aliowatengenezea website. Mteja:
  1. anaandika maoni na nyota (yanahifadhiwa kwenye ClientFeedback),
  2. anachagua kama maneno yake yaonekane jamiitek.com na kama link ya
     "Website by JamiiTek" ibaki kwenye website yake,
  3. anaonyeshwa link ya review ya Google.

Sheria ya Google: kila mteja anaonyeshwa link ya review, nyota zozote
alizotoa ("review gating" hairuhusiwi), na hakuna zawadi kwa review.
"""
import logging

from django.core.cache import cache
from django.shortcuts import redirect, render
from django.urls import reverse

from .contact import contact
from .site_content import ClientFeedback
from .turnstile import get_client_ip

logger = logging.getLogger(__name__)

PER_IP_HOUR = 5         # maoni kwa IP moja kwa saa
MIN_FILL_MS = 4000      # binadamu hachukui chini ya sekunde 4 kujaza fomu hii

TEXT = {
    'en': {
        'title': 'Tell us how we did',
        'lead': 'We built your website, and your words help other businesses decide. It takes about two minutes.',
        'name': 'Your name', 'business': 'Business or organisation', 'website': 'Your website (optional)',
        'phone': 'WhatsApp number (optional)', 'rating': 'How happy are you with JamiiTek?',
        'quote': 'What would you tell another business owner about working with us?',
        'improve': 'Anything we could do better? Only JamiiTek sees this. (optional)',
        'publish': 'JamiiTek may show my words, my name and my business on jamiitek.com.',
        'link': 'JamiiTek may keep a small "Website by JamiiTek" link at the bottom of my website.',
        'send': 'Send', 'other': 'Kiswahili', 'missing': 'Please fill in your name, business, stars and a few words.',
        'thanks_title': 'Asante! We got your feedback.',
        'thanks_lead': 'One more step helps us a lot: post a review on Google, so people searching for web developers in Tanzania can find us.',
        'google_btn': 'Write a review on Google', 'copy': 'Copy what you wrote', 'copied': 'Copied',
        'paste': 'You can paste the same words on Google.',
        'back': 'Back to jamiitek.com',
    },
    'sw': {
        'title': 'Tuambie tulivyofanya kazi',
        'lead': 'Tulitengeneza website yako, na maneno yako yanasaidia biashara nyingine kuamua. Inachukua kama dakika mbili.',
        'name': 'Jina lako', 'business': 'Biashara au taasisi', 'website': 'Website yako (si lazima)',
        'phone': 'Namba ya WhatsApp (si lazima)', 'rating': 'Umeridhika kiasi gani na JamiiTek?',
        'quote': 'Ungemwambia nini mfanyabiashara mwingine kuhusu kufanya kazi na sisi?',
        'improve': 'Tuboreshe nini? JamiiTek pekee ndiyo itaona. (si lazima)',
        'publish': 'JamiiTek inaweza kuonyesha maneno yangu, jina langu na biashara yangu kwenye jamiitek.com.',
        'link': 'JamiiTek inaweza kubakiza link ndogo ya "Website by JamiiTek" chini ya website yangu.',
        'send': 'Tuma', 'other': 'English', 'missing': 'Tafadhali jaza jina, biashara, nyota na maneno machache.',
        'thanks_title': 'Asante! Tumepokea maoni yako.',
        'thanks_lead': 'Hatua moja zaidi inatusaidia sana: andika review kwenye Google, ili watu wanaotafuta wataalamu wa website Tanzania watupate.',
        'google_btn': 'Andika review kwenye Google', 'copy': 'Nakili ulichoandika', 'copied': 'Imenakiliwa',
        'paste': 'Unaweza kubandika maneno hayo hayo kwenye Google.',
        'back': 'Rudi jamiitek.com',
    },
}


def _lang(request):
    return 'sw' if (request.GET.get('lang') or request.POST.get('lang')) == 'sw' else 'en'


def _is_spam(request):
    """True kama ombi linaonekana la bot (mtego, muda mfupi mno, au maombi mengi)."""
    if request.POST.get('company_website', '').strip():
        return True
    try:
        filled_ms = int(request.POST.get('nt') or 0)
    except ValueError:
        filled_ms = 0
    if filled_ms < MIN_FILL_MS:
        return True
    key = f'jamiitek:feedback-ip:{get_client_ip(request)}'
    n = cache.get(key, 0) + 1
    cache.set(key, n, 3600)
    return n > PER_IP_HOUR


def feedback(request):
    lang = _lang(request)
    t = TEXT[lang]
    thanks = reverse('client_feedback_thanks') + ('?lang=sw' if lang == 'sw' else '')
    form = {}
    error = ''

    if request.method == 'POST':
        form = {k: (request.POST.get(k) or '').strip() for k in
                ('name', 'business', 'website', 'phone', 'rating', 'quote', 'improve')}
        try:
            rating = int(form['rating'])
        except ValueError:
            rating = 0
        if not (form['name'] and form['business'] and form['quote'] and 1 <= rating <= 5):
            error = t['missing']
        elif _is_spam(request):
            # Bot inaona "mafanikio" ili isijue imezuiwa; hakuna kinachohifadhiwa
            return redirect(thanks)
        else:
            fb = ClientFeedback.objects.create(
                name=form['name'][:120], business=form['business'][:160],
                website=form['website'][:200], phone=form['phone'][:40], rating=rating,
                quote=form['quote'][:600], improve=form['improve'][:1000],
                allow_publish=request.POST.get('allow_publish') == 'on',
                allow_link=request.POST.get('allow_link') == 'on', lang=lang)
            request.session['feedback_id'] = fb.pk
            try:
                from .notify import notify
                notify(f'⭐ Maoni mapya ya mteja: {fb.name} ({fb.business}) — {fb.rating}/5\n'
                       f'"{fb.quote[:300]}"\n'
                       f'Kuonyesha jamiitek.com: {"ndiyo" if fb.allow_publish else "hapana"} · '
                       f'Link ya JamiiTek: {"ndiyo" if fb.allow_link else "hapana"}\n'
                       f'Admin → Client feedback')
            except Exception:
                logger.exception('Feedback: taarifa kwa mmiliki imeshindwa')
            return redirect(thanks)

    return render(request, 'site/feedback.html', {
        'lang': lang, 't': t, 'form': form, 'error': error,
        'stars': range(5, 0, -1),
    })


def feedback_thanks(request):
    lang = _lang(request)
    fb = None
    fb_id = request.session.get('feedback_id')
    if fb_id:
        fb = ClientFeedback.objects.filter(pk=fb_id).first()
    # Link ya Google inaonyeshwa kwa KILA mtu, bila kuangalia nyota (Google inakataza kuchuja)
    return render(request, 'site/feedback_thanks.html', {
        'lang': lang, 't': TEXT[lang], 'fb': fb, 'google_review': contact()['google_review'],
    })
