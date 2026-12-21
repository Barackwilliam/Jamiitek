"""Kufunga kurasa za dashboard kwa kifurushi (angalia `plans.FEATURE_TIER`).

Mteja asiye na kifurushi kinachohitajika anaona ukurasa wa "kipengele hiki
kiko kwenye kifurushi X" badala ya kurasa yenyewe. Maombi ya POST/JSON
yanapata 403 ya JSON — dashboard inaonyesha ujumbe.

Data inaendelea kukusanywa nyuma (tiketi, wageni, contacts): mteja
akipanda kifurushi, anaona historia yake yote.
"""
from functools import wraps

from django.http import JsonResponse
from django.shortcuts import render

from . import plans


def requires(feature):
    def deco(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return view(request, *args, **kwargs)
            from .views import _client_and_bot
            _client, bot = _client_and_bot(request)
            if bot is None or plans.has(bot, feature):
                return view(request, *args, **kwargs)
            return locked(request, bot, feature)
        return wrapped
    return deco


def locked(request, bot, feature):
    label = plans.FEATURE_LABELS.get(feature, feature)
    need = plans.required_plan(feature)
    wants_json = (request.method != 'GET'
                  or 'application/json' in request.headers.get('Accept', '')
                  or request.headers.get('X-Requested-With') == 'XMLHttpRequest')
    if wants_json:
        return JsonResponse({
            'ok': False, 'error': 'upgrade', 'feature': feature,
            'message': f"{label} needs the {need.name if need else 'a higher'} plan.",
            'pay_url': f"/chatbot/billing/?need={feature}",
        }, status=403)
    from .billing import currency_of, money, monthly_price
    from .i18n import t as _t
    sub = plans.account_sub(bot)
    currency = currency_of(getattr(bot, 'client', None))
    return render(request, 'chatbot/portal/locked.html', {
        'bot': bot, 'feature': feature, 'feature_label': _t(request, label),
        'need_plan': need, 'current_plan': sub.plan if sub else None,
        'need_price': money(monthly_price(need, currency), currency) if need else '',
    })
