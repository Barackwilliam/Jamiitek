"""
Kitabu kimoja cha ukweli wa JamiiTek.

Bei, namba, saa za kazi na sera zinaishi hapa PEKEE (model `Ukweli`,
inabadilishwa kwenye admin). Wanaokisoma:

  • kila mfanyakazi, kupitia ai.persona() — rasimu zinatumia bei sahihi
  • Mhakiki (mhakiki.py) — anakamata namba za zamani na bei zisizo kwenye kitabu
  • JamiiBot ya JamiiTek — ukibonyeza "Tuma kwa JamiiBot" kwenye admin,
    kitabu kinawekwa kama FAQ yake ya kwanza

Ukibadilisha bei hapa, inabadilika kila mahali. Hakuna haja ya kutafuta
"350,000" kwenye code tena.
"""
import logging
import re

logger = logging.getLogger(__name__)

# (key, jina, thamani, kundi). Ukweli huu ni wa mmiliki mwenyewe (Desemba 2026).
DEFAULTS = [
    ('simu', 'Simu na WhatsApp ya JamiiTek', '0750 910 158', 'Mawasiliano'),
    ('email', 'Email rasmi', 'info@jamiitek.com', 'Mawasiliano'),
    ('tovuti', 'Tovuti', 'www.jamiitek.com', 'Mawasiliano'),
    ('saa', 'Saa za kazi',
     'Jumatatu hadi Ijumaa, saa 2 asubuhi hadi saa 8 mchana. Jumamosi na Jumapili tumefunga.',
     'Mawasiliano'),
    ('mahali', 'Mahali', 'Dar es Salaam, Tanzania', 'Mawasiliano'),
    ('tangu', 'Tulianza', '12 Agosti 2023', 'Mawasiliano'),
    ('jamiibot_demo', 'Namba ya kujaribu JamiiBot', '0768 146 230', 'Mawasiliano'),
    ('website', 'Website', 'Kuanzia TZS 180,000', 'Bei'),
    ('mfumo', 'Mfumo (system)', 'Kuanzia TZS 500,000', 'Bei'),
    ('app', 'App ya simu', 'Kuanzia TZS 650,000', 'Bei'),
    ('jamiibot', 'JamiiBot (chatbot ya WhatsApp)', 'Bure (jumbe 250), au TZS 1,000, 5,000 na 10,000 kwa mwezi; nje ya Tanzania $2, $5 na $10', 'Bei'),
    ('template_hosting', 'Template ikihostiwa na JamiiTek',
     'Mwaka wa kwanza hosting bure, kisha TZS 15,000 kwa mwezi', 'Bei'),
    ('template_nje', 'Template ikinunuliwa na kuhostiwa kwingine', 'Hakuna ada ya hosting', 'Bei'),
    ('domain_tz', 'Domain .tz na .co.tz', 'TZS 22,000', 'Bei'),
    ('domain_com', 'Domain .com', 'TZS 36,000', 'Bei'),
    ('jamiilite', 'JamiiLite (mfumo wa WiFi)', 'Siku 30 bure, kisha TZS 10,000 kwa mwezi', 'Bei'),
    ('review', 'Link ya review ya Google', 'https://g.page/r/CeqYekKD1U-1EAI/review', 'Sera'),
    ('feedback', 'Fomu ya maoni ya wateja', 'https://www.jamiitek.com/feedback/?lang=sw', 'Sera'),
    ('namba_zamani', 'Namba za zamani (zisitumike tena)', '0629 712 678, 0757 854 907', 'Sera'),
]

FAQ_QUESTION = 'Bei, mawasiliano na saa za kazi za JamiiTek (taarifa rasmi)'
# Hazimfikii mteja kupitia JamiiBot: ni za ndani ya timu.
NOT_FOR_BOT = ('namba_zamani', 'review', 'feedback')


def seed(model):
    """Weka ukweli wa mwanzo. Haubadilishi ulichokwisha kuhariri."""
    for order, (key, jina, thamani, kundi) in enumerate(DEFAULTS):
        model.objects.get_or_create(key=key, defaults={
            'jina': jina, 'thamani': thamani, 'kundi': kundi, 'order': order * 10})


def rows():
    """[(key, jina, thamani, kundi)] kutoka database; DEFAULTS kama jedwali halipo."""
    from .models import Ukweli
    try:
        found = list(Ukweli.objects.values_list('key', 'jina', 'thamani', 'kundi'))
    except Exception:
        found = []
    return found or list(DEFAULTS)


def facts():
    return {key: thamani for key, _, thamani, _ in rows()}


def get(key, default=''):
    return facts().get(key, default)


def as_prompt():
    """Kifungu cha prompt: ukweli pekee unaoruhusiwa kutajwa kwenye rasimu."""
    lines = [f'- {jina}: {thamani}' for key, jina, thamani, _ in rows() if key != 'namba_zamani']
    old = get('namba_zamani')
    text = ('UKWELI WA JAMIITEK (tumia huu tu; bei, namba au ahadi isiyo hapa usiitaje):\n'
            + '\n'.join(lines))
    if old:
        text += f'\nNamba hizi ni za zamani, USIZITAJE kamwe: {old}.'
    return text


def phone_digits(text):
    """Namba za simu zote kwenye maandishi, kwa tarakimu 9 za mwisho."""
    out = set()
    for m in re.finditer(r'(?:\+?255|0)[\s-]?\d{3}[\s-]?\d{3}[\s-]?\d{3}', text or ''):
        d = re.sub(r'\D', '', m.group(0))
        if len(d) >= 9:
            out.add(d[-9:])
    return out


def known_phones():
    """Namba za JamiiTek zinazoruhusiwa (tarakimu 9 za mwisho)."""
    f = facts()
    return phone_digits(' '.join([f.get('simu', ''), f.get('jamiibot_demo', '')]))


def old_phones():
    return phone_digits(get('namba_zamani'))


def bot_answer():
    lines = [f'• {jina}: {thamani}' for key, jina, thamani, _ in rows() if key not in NOT_FOR_BOT]
    return 'Taarifa rasmi za JamiiTek:\n' + '\n'.join(lines)


def sync_jamiibot():
    """
    Weka kitabu kama FAQ ya kwanza ya JamiiBot ya JamiiTek. Rudisha idadi ya
    bot zilizosasishwa. Bot za wateja haziguswi (ibrahimu.bots()).
    """
    from apps.chatbot.models import BotFAQ

    from .ibrahimu import bots

    count = 0
    answer = bot_answer()
    for bot in bots():
        faq = BotFAQ.objects.filter(bot=bot, question=FAQ_QUESTION).first()
        if faq:
            if faq.answer != answer or not faq.is_active:
                faq.answer, faq.is_active = answer, True
                faq.save(update_fields=['answer', 'is_active'])
        else:
            BotFAQ.objects.create(bot=bot, question=FAQ_QUESTION, answer=answer, sort_order=0)
        count += 1
    return count
