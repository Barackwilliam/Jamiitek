"""
Context ya kurasa za JamiiBot portal (/chatbot/).

Sidebar na topbar zilikuwa zinaita `client.bots.first` mara tatu kwa kila
ukurasa (maombi 3 ya database) na `client.user` mara moja zaidi. Sasa bot na
client wa mtumiaji wanasomwa MARA MOJA kwa ombi (swali moja lenye join) na
kuhifadhiwa kwenye request — na tu kama kiolezo kinavitumia.
"""


def _load(request):
    # Bot ile ile ambayo kurasa zinaonyesha (bot iliyochaguliwa, au ya mhudumu)
    from .account import resolve
    bot, client = None, None
    client, bot = resolve(request, create=False)
    return bot, client


def portal(request):
    if not request.path.startswith('/chatbot/'):
        return {}
    user = getattr(request, 'user', None)
    if not user or not user.is_authenticated:
        # Kurasa za usajili/kuingia zinapewa lugha na view zenyewe
        return {}
    # Lugha ya dashboard (EN/SW)
    from .i18n import lang_of
    lang = lambda: lang_of(request)
    # Callable: Django inaiita kiolezo kikiitumia tu, na _load inahifadhi jibu
    def _plan():
        from . import plans
        bot = _load(request)[0]
        if bot is None:
            return {}
        t = plans.tier(bot)
        return {
            'tier': t,
            'locked': {f for f, need in plans.FEATURE_TIER.items() if t < need},
            'multi_bot': t >= plans.FEATURE_TIER['multi_bot'],
        }

    from .account import is_member
    return {'portal_bot': lambda: _load(request)[0],
            'portal_client': lambda: _load(request)[1],
            'portal_plan': _plan,
            'portal_is_member': lambda: is_member(request),
            'jb_lang': lang}
