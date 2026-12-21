"""
Hali ya wizard ya mteja (/chatbot/setup/) kwenye RAM — fomu ifunguke bila database.

KWA NINI: Des 16 2026 mmiliki alitaka fomu ya kuanzisha bot ionekane chini ya
sekunde 0.4. Seva iko Oregon na database Stockholm: kila swali ni ~0.2s, na
ukurasa ulikuwa na maswali 2 (client + bot) au 3 (+ huduma za hatua ya 2).
Sasa GET ya wizard inasoma kamusi ndogo kutoka `caches['fast']` (RAM), na swali
moja tu (lenye join) pale ambapo haipo kwenye RAM.

Kinachohifadhiwa ni DATA tu (majina, maelezo, huduma) — si HTML na si CSRF
token. Token inaandikwa upya kwenye kila ukurasa.

Inafutika papo hapo BotConfig / BotService / ChatbotClient ikihifadhiwa au
kufutwa (signals, `connect()`). Inafanya kazi tu kwenye process MOJA ya
gunicorn (`settings.SINGLE_PROCESS`), kama session na cache ya mtumiaji;
vinginevyo kila ombi linasoma database kama zamani.
"""
from django.conf import settings
from django.core.cache import caches

TTL = 600
BOT_FIELDS = ('id', 'bot_name', 'business_name', 'description', 'whatsapp_number',
              'language', 'tone', 'status')


def _on():
    return getattr(settings, 'SINGLE_PROCESS', False)


def _c():
    return caches['fast']


def _k(uid):
    return f'wizard:u:{uid}'


def _ck(client_id):
    return f'wizard:c:{client_id}'


def _bk(bot_id):
    return f'wizard:b:{bot_id}'


def _load(user):
    """Swali MOJA: client + bot yake mpya zaidi (LEFT JOIN). None kama hana client."""
    from .models import ChatbotClient
    rows = list(ChatbotClient.objects.filter(user=user)
                .order_by('-bots__created_at')
                .values('id', 'ui_language', *[f'bots__{f}' for f in BOT_FIELDS])[:1])
    if not rows:
        return None
    row = rows[0]
    bot = None
    if row['bots__id'] is not None:
        bot = {f: row[f'bots__{f}'] for f in BOT_FIELDS}
    # Lugha ya dashibodi: wizard inaitumia bila swali jingine la database
    return {'client_id': row['id'], 'bot': bot, 'ui_language': row['ui_language']}


def _services(bot_id):
    from .models import BotService
    return list(BotService.objects.filter(bot_id=bot_id)
                .values('id', 'name', 'description', 'price'))


def _save(uid, state):
    if not _on():
        return
    keys = {_k(uid): state, _ck(state['client_id']): uid}
    if state['bot']:
        keys[_bk(state['bot']['id'])] = uid
    _c().set_many(keys, TTL)


def get(user, with_services=False):
    """
    {'client_id', 'bot': dict|None, 'services': list (with_services tu)}.
    Mtumiaji asiye na ChatbotClient anatengenezewa (kama views._get_or_create_client).
    """
    state = None
    if _on():
        state = _c().get(_k(user.pk))
        if state is not None:
            # Funguo za kurudi nyuma ziguswe pamoja na hali, ili LocMem isizifute mapema
            _c().get_many([_ck(state['client_id'])] + ([_bk(state['bot']['id'])] if state['bot'] else []))
    if state is None:
        state = _load(user)
        if state is None:
            # Mhudumu (TeamMember) hana client wake — asitengenezewe
            from .account import member_of
            if member_of(user) is not None:
                return {'client_id': None, 'bot': None, 'services': [], 'member': True}
            from .views import _get_or_create_client
            client = _get_or_create_client(user)
            state = {'client_id': client.pk, 'bot': None, 'ui_language': client.ui_language}
        _save(user.pk, state)
    if with_services and 'services' not in state:
        state = dict(state, services=_services(state['bot']['id']) if state['bot'] else [])
        _save(user.pk, state)
    return state


def prime(user, client_id, ui_language='en'):
    """Baada ya kujisajili: client mpya, hana bot — wizard ifunguke bila swali lolote."""
    _save(user.pk, {'client_id': client_id, 'bot': None, 'services': [], 'ui_language': ui_language})
    # Mtumiaji naye RAM: ukurasa wa kwanza baada ya kujisajili usisubiri
    # swali la auth_user (~0.2s) — apps/security.py get_user inasoma hapa.
    from django.conf import settings
    if getattr(settings, 'AUTH_USER_CACHE', False):
        from apps.speed import USER_TTL, user_key
        _c().set(user_key(user.pk), user, USER_TTL)


def _forget_uid(uid):
    if uid is not None:
        _c().delete(_k(uid))


def forget_client(sender=None, instance=None, **_kw):
    if not _on() or instance is None:
        return
    _forget_uid(getattr(instance, 'user_id', None))
    _forget_uid(_c().get(_ck(instance.pk)))


def forget_bot(sender=None, instance=None, **_kw):
    if not _on() or instance is None:
        return
    _forget_uid(_c().get(_ck(instance.client_id)))
    _forget_uid(_c().get(_bk(instance.pk)))


def forget_service(sender=None, instance=None, **_kw):
    if not _on() or instance is None:
        return
    _forget_uid(_c().get(_bk(instance.bot_id)))


def connect():
    """Inaitwa kutoka ChatbotConfig.ready()."""
    from django.db.models.signals import post_delete, post_save
    from .models import BotConfig, BotService, ChatbotClient
    for sig in (post_save, post_delete):
        sig.connect(forget_client, sender=ChatbotClient, dispatch_uid=f'wz_client_{sig is post_save}')
        sig.connect(forget_bot, sender=BotConfig, dispatch_uid=f'wz_bot_{sig is post_save}')
        sig.connect(forget_service, sender=BotService, dispatch_uid=f'wz_svc_{sig is post_save}')
