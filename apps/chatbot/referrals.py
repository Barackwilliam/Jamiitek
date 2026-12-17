"""Rufaa za JamiiBot: mteja wa Bure akimleta rafiki, wote wawili wanapata
jumbe 100 za ziada.

Mtiririko:
1. Mteja anashiriki link yake: /chatbot/register/?ref=ABCD1234
2. `remember(request)` — msimbo unahifadhiwa kwenye session (GET ya fomu).
3. `attach(client, request)` — rafiki akijisajili, `referred_by` inawekwa.
4. `reward(client)` — bot ya rafiki ikianza kufanya kazi (wizard 'deploy'),
   wote wawili wanapata `REFERRAL_BONUS` kwenye `bonus_messages`. Mara MOJA
   tu kwa kila rafiki (`referral_rewarded`).

Kinga: mtu hawezi kujialika mwenyewe (simu au email ile ile), na mteja
mmoja anapata zawadi kwa marafiki wasiozidi `REFERRAL_MONTHLY_CAP` kwa mwezi.
"""
import logging
import re

from django.db import transaction
from django.utils import timezone

from . import plans

logger = logging.getLogger(__name__)

SESSION_KEY = 'jb_ref'
_CODE = re.compile(r'^[A-Z0-9]{4,12}$')


def clean_code(raw):
    code = str(raw or '').strip().upper()[:12]
    return code if _CODE.match(code) else ''


def remember(request):
    code = clean_code(request.GET.get('ref'))
    if code:
        request.session[SESSION_KEY] = code


def _digits(phone):
    return re.sub(r'\D', '', phone or '')[-9:]


def attach(client, request):
    """Weka aliyemleta mteja huyu mpya. Inarudisha mteja aliyemleta au None."""
    from .models import ChatbotClient
    code = clean_code(request.POST.get('ref')) or clean_code(request.session.get(SESSION_KEY))
    if not code or client.referred_by_id:
        return None
    inviter = ChatbotClient.objects.filter(referral_code=code).exclude(pk=client.pk).first()
    if inviter is None:
        return None
    same_email = inviter.email and client.email and inviter.email.lower() == client.email.lower()
    same_phone = _digits(inviter.phone) and _digits(inviter.phone) == _digits(client.phone)
    if same_email or same_phone:
        return None
    client.referred_by = inviter
    client.save(update_fields=['referred_by'])
    request.session.pop(SESSION_KEY, None)
    return inviter


def _account_sub(client):
    bot = plans.primary_bot(client)
    return getattr(bot, 'subscription', None) if bot else None


def reward(client):
    """Toa jumbe za rufaa kwa mteja na aliyemleta. Inarudisha True ikitolewa."""
    from .billing import apply_topup
    from .models import ChatbotClient
    if not client.referred_by_id or client.referral_rewarded:
        return False
    inviter = client.referred_by
    month_start = timezone.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    given = ChatbotClient.objects.filter(referred_by=inviter, referral_rewarded=True,
                                         created_at__gte=month_start).count()
    if given >= plans.REFERRAL_MONTHLY_CAP:
        return False
    mine, theirs = _account_sub(client), _account_sub(inviter)
    if mine is None:
        return False
    with transaction.atomic():
        # Kufunga safu ya mteja: deploy mbili kwa wakati mmoja zisilipe mara mbili
        locked = ChatbotClient.objects.select_for_update().get(pk=client.pk)
        if locked.referral_rewarded:
            return False
        locked.referral_rewarded = True
        locked.save(update_fields=['referral_rewarded'])
        apply_topup(mine, plans.REFERRAL_BONUS)
        if theirs is not None:
            apply_topup(theirs, plans.REFERRAL_BONUS)
    client.referral_rewarded = True
    logger.info('Rufaa: %s na %s wamepata jumbe %s', client.pk, inviter.pk, plans.REFERRAL_BONUS)
    return True


def summary(client, request, bot=None):
    """Kwa ukurasa wa malipo — link ya kualika (kwa wateja wa Bure).

    `bot` (ya account.resolve) inajua tayari kifurushi cha akaunti — hakuna
    swali la ziada la kutafuta bot ya kwanza.
    """
    if client is None or not client.referral_code:
        return None
    first = bot if bot is not None and hasattr(bot, '_jb_primary') else plans.primary_bot(client)
    if first is not None and plans.tier(first) > 0:
        return None
    from django.urls import reverse
    link = request.build_absolute_uri(reverse('chatbot_register')) + '?ref=' + client.referral_code
    return {
        'link': link,
        'bonus': plans.REFERRAL_BONUS,
        'rewarded': client.referrals.filter(referral_rewarded=True).count(),
    }
