"""
Amri zako kwa timu kupitia WhatsApp (JamiiBot ya JamiiTek).

Inaitwa na apps/chatbot/views.py ujumbe ukitoka kwa mmiliki wa bot ya
JamiiTek yenyewe (ibrahimu.bots()) — si bot za wateja, na si web chat.

    1 ndio, 2 hapana, 3 badilisha: ...   majibu ya maamuzi (maamuzi.py)
    zote ndio                              kubali zote kwenye orodha
    maamuzi                                orodha ya kinachosubiri sasa hivi
    Timu, <maelezo>  (sauti au maandishi)  kazi mpya kwa timu (sauti.py)

Ujumbe mwingine wowote unapita kama kawaida (mmiliki anaweza kuijaribu bot).
"""
import logging

from django.utils import timezone

from . import maamuzi, sauti

logger = logging.getLogger(__name__)

HELP = (
    "\n\n*Amri za timu*\n"
    "`maamuzi` — kinachosubiri idhini yako\n"
    "`1 ndio, 2 hapana, 3 badilisha: ...` — jibu orodha\n"
    "`Timu, ...` — mteja au kazi mpya (sauti au maandishi)"
)


def is_team_bot(bot):
    from .ibrahimu import bots
    try:
        return bots().filter(pk=bot.pk).exists()
    except Exception:
        return False


def reply_for(text, now=None):
    """Rudisha jibu (str) kama ujumbe ni amri ya timu, au None."""
    now = now or timezone.now()
    if maamuzi.LIST_CMD.match(text or ''):
        body, ids = maamuzi.build(timezone.localtime(now))
        if not body:
            return 'Hakuna kinachosubiri idhini yako sasa hivi. 👍'
        maamuzi.remember(ids, now)
        return body
    decisions = maamuzi.parse(text)
    if decisions:
        return maamuzi.execute(decisions, now)
    if sauti.is_intake(text):
        return sauti.intake(text)
    return None


def handle(bot, wa, from_phone, text):
    """True kama ujumbe ulikuwa amri ya timu (umejibiwa), vinginevyo False."""
    if not is_team_bot(bot):
        return False
    try:
        answer = reply_for(text)
    except Exception:
        logger.exception('[amri] %s', (text or '')[:60])
        answer = 'Samahani, timu imeshindwa kushughulikia ujumbe huo. Jaribu kwenye panel.'
    if answer is None:
        return False
    wa.send_text(from_phone, answer[:3800])
    return True
