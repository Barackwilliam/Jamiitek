"""Fomu ya maoni ya wateja: /feedback/ (Kiingereza) na /feedback/?lang=sw.

Mmiliki anatuma link hii kwa wateja aliowatengenezea website. Mteja:
  1. anaandika maoni na nyota (yanahifadhiwa kwenye ClientFeedback),
  2. anachagua kama maneno yake yaonekane jamiitek.com,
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
        'eyebrow': 'JamiiTek · Client feedback',
        'title': 'How did we do?', 'lead': '4 quick questions. About one minute.',
        'name': 'Your name', 'business': 'Your business name',
        'rating': 'How happy are you with your website?',
        'stars': ['Poor', 'Not good', 'Okay', 'Good', 'Excellent'],
        'quote': 'In one or two sentences, what would you tell a friend about JamiiTek?',
        'quote_ph': 'For example: They built my website fast and it looks great.',
        'publish': 'You can show my words on jamiitek.com',
        'send': 'Send', 'sending': 'Sending…', 'other': 'Kiswahili', 'missing': 'Please add your name, business, stars and a few words.',
        'private': 'We only show your words if you tick the first box.',
        'thanks_title': 'Thank you!', 'thanks_lead': 'We got your feedback. One last favour: share it on Google so other businesses can find us.',
        'google_btn': 'Copy my words and open Google', 'copy': 'Copy my words again', 'copied': 'Copied',
        'paste': 'Your words, ready to paste on Google', 'back': 'Back to jamiitek.com',
        'steps_title': 'On Google, 3 quick steps:',
        'steps': ['Choose your stars.',
                  'Press and hold the empty text box, then tap Paste. Your words are already copied.',
                  'Tap Post.'],
    },
    'sw': {
        'eyebrow': 'JamiiTek · Maoni ya wateja',
        'title': 'Tulifanyaje kazi?', 'lead': 'Maswali 4 mafupi. Dakika moja tu.',
        'name': 'Jina lako', 'business': 'Jina la biashara yako',
        'rating': 'Umeridhika kiasi gani na website yako?',
        'stars': ['Mbaya', 'Si nzuri', 'Sawa', 'Nzuri', 'Bora kabisa'],
        'quote': 'Kwa sentensi moja au mbili, ungemwambia nini rafiki kuhusu JamiiTek?',
        'quote_ph': 'Mfano: Walitengeneza website yangu haraka na inavutia sana.',
        'publish': 'Mnaweza kuweka maneno yangu kwenye jamiitek.com',
        'send': 'Tuma', 'sending': 'Inatuma…', 'other': 'English', 'missing': 'Tafadhali weka jina, biashara, nyota na maneno machache.',
        'private': 'Maneno yako yanaonekana tu ukiweka tiki ya kwanza.',
        'thanks_title': 'Asante sana!', 'thanks_lead': 'Tumepokea maoni yako. Ombi moja la mwisho: yaweke pia kwenye Google ili biashara nyingine zitupate.',
        'google_btn': 'Nakili maneno, fungua Google', 'copy': 'Nakili maneno tena', 'copied': 'Imenakiliwa',
        'paste': 'Maneno yako, tayari kubandika kwenye Google', 'back': 'Rudi jamiitek.com',
        'steps_title': 'Ukifika Google, hatua 3 fupi:',
        'steps': ['Chagua nyota zako.',
                  'Bonyeza kisanduku cha kuandika kwa muda, kisha gusa Paste (Bandika). Maneno yako yameshanakiliwa.',
                  'Gusa Post (Chapisha).'],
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
                ('name', 'business', 'website', 'rating', 'quote', 'improve')}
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
                website=form['website'][:200], rating=rating,
                quote=form['quote'][:600], improve=form['improve'][:1000],
                allow_publish=request.POST.get('allow_publish') == 'on', lang=lang)
            request.session['feedback_id'] = fb.pk
            try:
                from .notify import notify
                notify(f'⭐ Maoni mapya ya mteja: {fb.name} ({fb.business}) — {fb.rating}/5\n'
                       f'"{fb.quote[:300]}"\n'
                       f'Kuonyesha jamiitek.com: {"ndiyo" if fb.allow_publish else "hapana"}\n'
                       f'Admin → Client feedback')
            except Exception:
                logger.exception('Feedback: taarifa kwa mmiliki imeshindwa')
            return redirect(thanks)

    return render(request, 'site/feedback.html', {
        'lang': lang, 't': t, 'form': form, 'error': error,
        # Nyota 5 → 1 (CSS inazipanga kushoto-kulia), kila moja na neno lake
        'stars': [(n, t['stars'][n - 1]) for n in range(5, 0, -1)],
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
