"""Vifurushi vya JamiiBot — chanzo KIMOJA cha "kifurushi hiki kinaruhusu nini".

Bei na idadi ya jumbe ziko kwenye `SubscriptionPlan` (database, migration
0028). Hapa ni ngazi (tier) ya kila kifurushi na kipengele kipi kinahitaji
ngazi gani:

    Ngazi 0  Bure        0/=     jumbe 250    chat ya tovuti, bot 1, mhudumu 1,
                                              ikoni na "Powered by JamiiBot"
    Ngazi 1  Mwanzo      1,000/= jumbe 1,500  + ikoni/logo yako, rangi, kuondoa
                                              "Powered by", tiketi, Visitors
    Ngazi 2  Biashara    5,000/= jumbe 7,000  + WhatsApp, inbox moja, Contacts na
                                              CSV, tags, majibu ya haraka,
                                              katalogi ya bidhaa na oda
    Ngazi 3  Pro        10,000/= jumbe 15,000 + bot 3, wahudumu wengi, Deals,
                                              Reports, miadi

`enterprise` (15,000/=, bila kikomo) imeondolewa kwenye mauzo lakini wateja
waliopo wanaibaki nayo — ina ngazi 3.

Kifurushi cha kulipia kikiisha (au majaribio ya zamani), akaunti inashuka
kwenye Bure badala ya bot kunyamaza: inaendelea kujibu hadi jumbe 250.
"""
import logging

from django.utils import timezone

logger = logging.getLogger(__name__)

FREE_SLUG = 'free'

# slug -> ngazi. Slug isiyojulikana inakisiwa kwa bei (angalia `tier_of`).
PLAN_TIERS = {
    'free': 0,
    'mwanzo': 1,
    'basic': 2,
    'pro': 3,
    'enterprise': 3,
}

# Kipengele -> ngazi ya chini inayokiruhusu
FEATURE_TIER = {
    # Ngazi 1 — 1,000/=
    'custom_icon':   1,
    'colors':        1,
    'hide_branding': 1,
    'tickets':       1,
    'visitors':      1,
    # Ngazi 2 — 5,000/=
    'whatsapp':      2,
    'inbox':         2,
    'contacts':      2,
    'tags':          2,
    'quick_replies': 2,
    'catalog':       2,
    # Ngazi 3 — 10,000/=
    'deals':         3,
    'reports':       3,
    'appointments':  3,
    'team':          3,
    'multi_bot':     3,
}

# Majina ya vipengele kwa ukurasa wa "fungua kipengele hiki"
FEATURE_LABELS = {
    'custom_icon':   'Ikoni au logo yako kwenye chat',
    'colors':        'Rangi za chat ya tovuti',
    'hide_branding': 'Kuondoa "Powered by JamiiBot"',
    'tickets':       'Tiketi',
    'visitors':      'Wageni wa tovuti (Visitors)',
    'whatsapp':      'WhatsApp',
    'inbox':         'Inbox moja ya WhatsApp na tovuti',
    'contacts':      'Contacts na CSV',
    'tags':          'Tags za mazungumzo',
    'quick_replies': 'Majibu ya haraka',
    'catalog':       'Katalogi ya bidhaa na oda',
    'deals':         'Deals',
    'reports':       'Reports',
    'appointments':  'Miadi (booking) na kumbusho',
    'team':          'Wahudumu wengi',
    'multi_bot':     'Bot zaidi ya moja',
}

MAX_BOTS = {0: 1, 1: 1, 2: 1, 3: 3}
# Wahudumu WA ZIADA (bila kuhesabu mmiliki)
MAX_AGENTS = {0: 0, 1: 0, 2: 0, 3: 10}

# Top-up: (TZS, jumbe). Jumbe moja = shilingi moja.
TOPUP_PACKS = ((500, 500), (1000, 1000), (2000, 2000), (5000, 5000))
# Kwa dola (wateja wa nje): jumbe 500 = $1.
TOPUP_PACKS_USD = ((1, 500), (2, 1000), (4, 2000), (10, 5000))


def topup_packs(currency='TZS'):
    return TOPUP_PACKS_USD if currency == 'USD' else TOPUP_PACKS

# Rufaa: kila mmoja anapata jumbe hizi; mteja mmoja anaweza kupata zawadi
# kwa marafiki wasiozidi hawa kwa mwezi (kuzuia akaunti bandia nyingi).
REFERRAL_BONUS = 100
REFERRAL_MONTHLY_CAP = 10

# Onyo kwa mmiliki jumbe zikikaribia kwisha
WARN_AT_PERCENT = 80


def tier_of(plan):
    if plan is None:
        return 0
    slug = getattr(plan, 'slug', '') or ''
    if slug in PLAN_TIERS:
        return PLAN_TIERS[slug]
    price = int(getattr(plan, 'price_tzs', 0) or 0)
    if price >= 10000:
        return 3
    if price >= 5000:
        return 2
    if price >= 1000:
        return 1
    return 0


def required_plan(feature):
    """Kifurushi cha bei ya chini kinachofungua kipengele hiki."""
    from .models import SubscriptionPlan
    need = FEATURE_TIER.get(feature, 0)
    for plan in SubscriptionPlan.objects.filter(is_active=True).order_by('price_tzs'):
        if tier_of(plan) >= need:
            return plan
    return None


def free_plan():
    from .models import SubscriptionPlan
    plan = SubscriptionPlan.objects.filter(slug=FREE_SLUG).first()
    if plan is None:
        plan = SubscriptionPlan.objects.create(
            name='Bure', slug=FREE_SLUG, price_tzs=0, msg_limit=250,
            sort_order=0, features=[])
    return plan


# ─────────────────────────────────────────────
# Akaunti: bot zote za mteja zinashiriki kifurushi kimoja
# ─────────────────────────────────────────────
def _client_bots(client):
    return client.bots.order_by('created_at')


def primary_bot(client):
    """Bot ya kwanza ya mteja — subscription yake ndiyo ya akaunti nzima."""
    return (_client_bots(client).filter(subscription__isnull=False)
            .select_related('subscription__plan').first())


_MISS = object()


def account_sub(bot):
    """Subscription inayolipiwa na kuhesabu jumbe kwa bot hii.

    Pro ina bot 3 lakini kifurushi ni kimoja: bot ya pili na ya tatu
    zinatumia jumbe za bot ya kwanza.

    Bot iliyosomwa na `account.resolve` (ukurasa wa dashboard) inakumbuka
    jibu kwa ombi zima — menyu, kufuli na ukurasa wenyewe hawaulizi tena.
    """
    if bot is None:
        return None
    memo = getattr(bot, '_jb_memo', None)
    if memo is not None and memo.get('sub', _MISS) is not _MISS:
        return memo['sub']
    sub = None
    client = getattr(bot, 'client', None)
    primary = getattr(bot, '_jb_primary', _MISS)
    if primary is not _MISS:
        # account.resolve imeshaleta bot ya kwanza na kifurushi (hakuna swali jipya)
        if primary is not None and primary != bot.pk:
            from .models import BotSubscription
            sub = BotSubscription.objects.select_related('plan').filter(bot_id=primary).first()
        else:
            sub = getattr(bot, 'subscription', None)
    elif client is not None:
        first = primary_bot(client)
        if first is not None:
            if first.pk != bot.pk:
                sub = first.subscription
            else:
                cache = bot._state.fields_cache
                # Kitu kile kile ambacho `bot.subscription` inarudisha
                sub = cache.setdefault('subscription', first.subscription)
    if sub is None:
        sub = getattr(bot, 'subscription', None)
    if memo is not None:
        memo['sub'] = sub
    return sub


def ensure_current(sub, notify=True):
    """Kifurushi au majaribio yakiisha, shusha akaunti kwenye Bure.

    Awali bot ilinyamaza kabisa ('trial_ended' / 'plan_ended'). Sasa
    inaendelea na kifurushi cha Bure (jumbe 250) — mmiliki anaarifiwa mara
    moja. Hali za 'suspended', 'overdue', 'cancelled' (admin) hazibadilishwi.
    """
    if sub is None:
        return sub
    if sub.status in ('trial', 'active') and sub.is_expired:
        old = sub.plan.name
        sub.plan = free_plan()
        sub.status = 'active'
        sub.end_date = None
        sub.trial_ends = None
        sub.messages_used = 0
        sub.usage_period_start = sub._period_start()
        sub.save(update_fields=['plan', 'status', 'end_date', 'trial_ends',
                                'messages_used', 'usage_period_start'])
        sync_extra_bots(sub)
        if notify:
            _notify_owner(sub.bot, 'downgraded', old)
    return sub


def sync_extra_bots(sub):
    """Bot za ziada zinafuata kifurushi cha bot ya kwanza."""
    client = sub.bot.client
    for b in _client_bots(client).exclude(pk=sub.bot.pk):
        extra = getattr(b, 'subscription', None)
        if extra is None:
            continue
        changed = []
        if extra.plan_id != sub.plan_id:
            extra.plan = sub.plan
            changed.append('plan')
        if extra.status != sub.status or extra.end_date != sub.end_date:
            extra.status, extra.end_date = sub.status, sub.end_date
            changed += ['status', 'end_date']
        if changed:
            extra.save(update_fields=changed)


def tier(bot):
    sub = account_sub(bot)
    if sub is None:
        return 0
    ensure_current(sub)
    return tier_of(sub.plan)


def has(bot, feature):
    """Je, kifurushi cha bot hii kinaruhusu kipengele hiki?"""
    if bot is None:
        return False
    return tier(bot) >= FEATURE_TIER.get(feature, 0)


def bot_allowed(bot):
    """Bot hii iko ndani ya idadi ya bot za kifurushi? (Pro: 3, vingine: 1)"""
    client = getattr(bot, 'client', None)
    if client is None:
        return True
    limit = MAX_BOTS.get(tier(bot), 1)
    ids = list(_client_bots(client).values_list('pk', flat=True)[:limit])
    return bot.pk in ids


def can_add_bot(client):
    first = primary_bot(client)
    if first is None:
        return False
    return client.bots.count() < MAX_BOTS.get(tier(first), 1)


def can_add_agent(client):
    first = primary_bot(client)
    if first is None:
        return False
    active = client.team.filter(is_active=True).count()
    return active < MAX_AGENTS.get(tier(first), 0)


# ─────────────────────────────────────────────
# Kuhesabu jumbe
# ─────────────────────────────────────────────
def use_message(bot):
    """Hesabu jibu moja la bot kwenye kifurushi cha akaunti, na onya
    mmiliki jumbe zikifika asilimia 80."""
    sub = account_sub(bot)
    if sub is None:
        return
    sub.use_message()
    try:
        if sub.plan.is_unlimited or not sub.plan.msg_limit:
            return
        total = sub.plan.msg_limit + (sub.bonus_messages or 0)
        # Jumbe zikiisha kabisa, `_notify_owner_paused` (views.py) inaarifu
        # kwenye ujumbe unaofuata — hapa ni onyo la mapema tu.
        if 0 < sub.messages_remaining <= total * (100 - WARN_AT_PERCENT) / 100:
            _notify_owner(sub.bot, 'warn80')
    except Exception:
        logger.exception('onyo la jumbe kukaribia kwisha limeshindwa')


_OWNER_TEXT = {
    'warn80': ("⚠️ *{bot}*: umetumia zaidi ya asilimia 80 ya jumbe za kifurushi "
               "chako mwezi huu. Zikiisha, bot itaacha kujibu hadi mwezi ujao.\n\n"
               "Ongeza jumbe au panda kifurushi hapa:\n{link}"),
    'limit': ("⛔ *{bot}*: jumbe za kifurushi chako mwezi huu zimekwisha, kwa hiyo bot "
              "imeacha kujibu wateja kwa AI. Wateja wanaendelea kukuandikia — wajibu "
              "mwenyewe, au ongeza jumbe hapa:\n{link}"),
    'downgraded': ("ℹ️ *{bot}*: kifurushi cha {old} kimeisha, kwa hiyo sasa uko kwenye "
                   "kifurushi cha Bure (jumbe 250 kwa mwezi). Bot inaendelea kujibu.\n\n"
                   "Kurudi kwenye kifurushi chako:\n{link}"),
    'whatsapp': ("⚠️ *{bot}*: kuna wateja wanaokuandikia WhatsApp lakini kifurushi chako "
                 "hakina WhatsApp, kwa hiyo bot haiwajibu. Panda kifurushi cha 5,000/= hapa:\n{link}"),
    'extra_bot': ("⚠️ *{bot}* haijibu wateja kwa sababu kifurushi chako kinaruhusu bot moja tu. "
                  "Panda kifurushi cha 10,000/= kupata bot 3:\n{link}"),
}


# Wateja wa nje (dashboard ya English) wanapokea taarifa hizi kwa English
_OWNER_TEXT_EN = {
    'warn80': ("⚠️ *{bot}*: you've used over 80% of this month's messages. When they run out, "
               "the bot stops replying until next month.\n\nAdd messages or upgrade here:\n{link}"),
    'limit': ("⛔ *{bot}*: this month's messages are used up, so the bot has stopped replying "
              "with AI. Customers can still write to you, so reply yourself, or add messages here:\n{link}"),
    'downgraded': ("ℹ️ *{bot}*: your {old} plan has ended, so you're now on the Free plan "
                   "(250 messages a month). The bot keeps replying.\n\nGo back to your plan:\n{link}"),
    'whatsapp': ("⚠️ *{bot}*: customers are writing to you on WhatsApp, but your plan doesn't include "
                 "WhatsApp, so the bot isn't replying to them. Upgrade to Business here:\n{link}"),
    'extra_bot': ("⚠️ *{bot}* isn't replying because your plan allows one bot. "
                  "Upgrade to Pro for 3 bots:\n{link}"),
}


def _owner_text(bot, kind):
    client = getattr(bot, 'client', None)
    if getattr(client, 'ui_language', '') == 'en' and getattr(client, 'currency', '') == 'USD':
        return _OWNER_TEXT_EN[kind]
    return _OWNER_TEXT[kind]


def _notify_owner(bot, kind, old=''):
    """Ujumbe MMOJA kwa siku kwa kila aina — kwa WhatsApp ya mmiliki."""
    from django.conf import settings
    from django.core.cache import cache
    owner = getattr(bot, 'owner_digits', '')
    if not owner:
        return
    key = f'plan_notice:{kind}:{bot.pk}:{timezone.now().date()}'
    if not cache.add(key, 1, timeout=60 * 60 * 26):
        return
    from django.urls import reverse
    base = getattr(settings, 'SITE_URL', 'https://www.jamiitek.com').rstrip('/')
    try:
        link = base + reverse('chatbot_billing')
    except Exception:
        link = base + '/chatbot/billing/'
    text = _owner_text(bot, kind).format(bot=bot.bot_name, old=old, link=link)
    try:
        from .bridge import BaileysHandler
        BaileysHandler(bot).send_text(owner, text)
    except Exception:
        logger.exception('[%s] taarifa ya kifurushi (%s) haikutumwa', getattr(bot, 'session_name', bot.pk), kind)
