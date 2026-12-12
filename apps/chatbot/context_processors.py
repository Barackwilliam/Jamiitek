"""
Context ya kurasa za JamiiBot portal (/chatbot/).

Sidebar na topbar zilikuwa zinaita `client.bots.first` mara tatu kwa kila
ukurasa (maombi 3 ya database) na `client.user` mara moja zaidi. Sasa bot na
client wa mtumiaji wanasomwa MARA MOJA kwa ombi (swali moja lenye join) na
kuhifadhiwa kwenye request — na tu kama kiolezo kinavitumia.
"""


def _load(request):
    if not hasattr(request, '_portal_bot'):
        from .models import BotConfig, ChatbotClient
        bot = (BotConfig.objects.select_related('client')
               .filter(client__user=request.user).order_by('-created_at').first())
        request._portal_bot = bot
        request._portal_client = bot.client if bot else (
            ChatbotClient.objects.filter(user=request.user).first())
    return request._portal_bot, request._portal_client


def portal(request):
    if not request.path.startswith('/chatbot/'):
        return {}
    user = getattr(request, 'user', None)
    if not user or not user.is_authenticated:
        return {}
    # Callable: Django inaiita kiolezo kikiitumia tu, na _load inahifadhi jibu
    return {'portal_bot': lambda: _load(request)[0],
            'portal_client': lambda: _load(request)[1]}
