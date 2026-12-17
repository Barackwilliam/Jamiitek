"""Nani anaingia kwenye dashboard ya JamiiBot, na bot ipi anaiona.

- Mmiliki: `ChatbotClient.user`.
- Mhudumu (kifurushi cha 10,000/=): `TeamMember.user` — anaona bot za mmiliki
  wake na anajibu wateja, lakini hagusi malipo, timu wala mipangilio ya bot.
- Bot zaidi ya moja (10,000/=): bot iliyochaguliwa inahifadhiwa kwenye
  session (`jb_bot`). Isipochaguliwa, ni bot mpya zaidi (kama awali).

Kila ukurasa na menyu ya pembeni wanapita hapa, ili wote waone bot ile ile.
"""
SESSION_BOT = 'jb_bot'


def member_of(user):
    """TeamMember hai wa mtumiaji huyu, au None."""
    from .models import TeamMember
    if not getattr(user, 'is_authenticated', False):
        return None
    return (TeamMember.objects.select_related('client')
            .filter(user=user, is_active=True, client__is_active=True).first())


def is_member(request):
    resolve(request)
    return getattr(request, '_portal_member', None) is not None


def bots_with_extras(**filters):
    """BotConfig pamoja na vitu ambavyo kila ukurasa wa dashboard unahitaji.

    Kwenye swali lile lile moja la bot (badala ya maswali 3-4 zaidi kwa ukurasa):
    - kifurushi na mpango wake (`subscription__plan`),
    - bot ya kwanza ya akaunti yenye kifurushi (`_jb_primary`, kwa plans.account_sub),
    - idadi ya oda zinazomsubiri mmiliki (`_jb_open_orders`, beji ya menyu).
    """
    from django.db.models import OuterRef, Subquery
    from .models import BotConfig, Order
    from .onetrip import count
    primary = (BotConfig.objects.filter(client=OuterRef('client'), subscription__isnull=False)
               .order_by('created_at').values('pk')[:1])
    waiting = Order.objects.filter(bot=OuterRef('pk'), status__in=Order.OPEN_STATUSES)
    return (BotConfig.objects.select_related('client', 'subscription__plan').filter(**filters)
            .annotate(_jb_primary=Subquery(primary), _jb_open_orders=count(waiting)))


def resolve(request, create=True):
    """(client, bot) wa ombi hili — inasomwa mara moja tu kwa ombi.

    Njia ya kawaida (mmiliki mwenye bot) ni swali MOJA lenye join, kama
    awali; mhudumu na mmiliki asiye na bot wanaangaliwa baadaye tu.
    """
    if hasattr(request, '_portal_bot'):
        return request._portal_client, request._portal_bot
    from .models import ChatbotClient
    user = request.user
    chosen = request.session.get(SESSION_BOT) if hasattr(request, 'session') else None

    def pick(bots):
        bot = None
        if chosen:
            try:
                bot = bots.filter(pk=chosen).first()
            except Exception:       # thamani mbovu kwenye session
                bot = None
        return bot or bots.order_by('-created_at').first()

    member, client = None, None
    bot = pick(bots_with_extras(client__user=user))
    if bot is not None:
        client = bot.client
    else:
        member = member_of(user)
        if member is not None:
            client = member.client
            bot = pick(bots_with_extras(client=client))
        elif create:
            from .views import _get_or_create_client
            client = _get_or_create_client(user)
        else:
            client = ChatbotClient.objects.filter(user=user).first()
    if bot is not None:
        bot._jb_memo = {}       # plans.account_sub inakumbuka jibu kwa ombi hili
    request._portal_member = member
    request._portal_client = client
    request._portal_bot = bot
    return client, bot


def select(request, bot):
    request.session[SESSION_BOT] = str(bot.pk)
    for attr in ('_portal_bot', '_portal_client'):
        if hasattr(request, attr):
            delattr(request, attr)
