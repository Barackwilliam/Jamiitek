"""
Chat ya moja kwa moja — mmiliki anamjibu mgeni wa tovuti mwenyewe.

PENGO LILILOKUWEPO
Mgeni wa tovuti akiomba binadamu, bot ilisimama na kumwambia "mpigie
mmiliki simu". Hakukuwa na njia ya jibu la mmiliki kufika kwenye
kidirisha cha tovuti: chat ya tovuti ilikuwa ombi-jibu tu (browser
inauliza, server inajibu), kwa hiyo kitu kilichotokea upande wa server
baadaye hakikuwa na mlango wa kurudi.

SASA
  • Mmiliki anajibu kutoka dashboard (ukurasa wa mazungumzo) au kwa
    WhatsApp yake: `jibu <kumbukumbu> ujumbe`.
  • Jibu linahifadhiwa kama `Message` ya kawaida, `ai_model='mtu'`.
  • Kidirisha cha tovuti kinauliza server kila sekunde chache
    (`web_poll`) na kuonyesha jumbe mpya za "nje ya mzunguko".
  • Kwa mteja wa WhatsApp, jibu la dashboard linatumwa WhatsApp moja
    kwa moja.

HAKUNA MABADILIKO YA DATABASE
Alama zote ziko kwenye `Message.ai_model` na `Conversation.metadata`.

UOKOAJI WA CHAT (chat rescue)
Kama tawk.to: mgeni akisubiri binadamu na hakuna aliyemjibu ndani ya
dakika `RESCUE_AFTER_MINUTES`, bot inamwambia ukweli (timu iko na
shughuli), inamwomba aache namba/email, na inarudi kumhudumia. Mmiliki
akija baadaye na kujibu, bot inanyamaza tena.
"""
import logging
from datetime import timezone as dt_timezone

from datetime import timedelta

from django.utils import timezone
from django.utils.dateparse import parse_datetime

logger = logging.getLogger('chatbot.livechat')

# Alama za `Message.ai_model` kwa jumbe zisizotoka kwenye injini ya bot
HUMAN = 'mtu'        # mmiliki/timu ameandika mwenyewe
RESCUE = 'rescue'    # ujumbe wa uokoaji (timu imechelewa)
OUT_OF_BAND = (HUMAN, RESCUE)

# Dakika za kusubiri jibu la binadamu kabla bot haijarudi kumhudumia mgeni.
# Hii ni chaguo-msingi; mmiliki anaweza kubadilisha (`BotConfig.rescue_minutes`).
RESCUE_AFTER_MINUTES = 3

MAX_REPLY = 2000

RESCUE_TEXT = (
    "Samahani kwa kukusubirisha. Timu yetu iko na shughuli kwa sasa. "
    "Tafadhali acha namba yako ya simu au email hapa, tutakutafuta mapema. "
    "Unaweza pia kuendelea kuuliza, nitajitahidi kukusaidia."
)


# ══════════════════════════════════════════════════════════════
#  MSAADA
# ══════════════════════════════════════════════════════════════

def is_web(conv):
    """Mazungumzo ya tovuti: funguo ya mgeni inaanza na 'w' (`webchat._customer_key`)."""
    return (conv.customer_phone or '').startswith('w')


def short_ref(conv):
    """Kumbukumbu fupi ya mgeni wa tovuti, ya kuandika kwenye WhatsApp: herufi 6 za mwisho."""
    return (conv.customer_phone or '')[-6:]


def human_replied_at(conv):
    raw = (conv.metadata or {}).get('human_replied_at')
    return parse_datetime(raw) if raw else None


def human_is_live(conv):
    """Binadamu amejibu tangu handoff ya sasa ianze?"""
    if not conv.is_human_handoff:
        return False
    at = human_replied_at(conv)
    return bool(at and conv.handoff_at and at >= conv.handoff_at)


def find_web_conv(bot, ref):
    """Mgeni wa tovuti kwa kumbukumbu (herufi za mwisho za funguo yake)."""
    from .models import Conversation
    ref = (ref or '').strip()
    if len(ref) < 4:
        return None
    return (Conversation.objects
            .filter(bot=bot, customer_phone__startswith='w', customer_phone__iendswith=ref)
            .order_by('-is_human_handoff', '-last_message_at')
            .first())


# ══════════════════════════════════════════════════════════════
#  JIBU LA BINADAMU
# ══════════════════════════════════════════════════════════════

def human_reply(conv, text, via='dashboard'):
    """
    Mmiliki anamjibu mteja mwenyewe. Inarudisha (message, kosa).

    • Tovuti: ujumbe unahifadhiwa tu — kidirisha kinauchukua kwa `web_poll`.
    • WhatsApp: unatumwa kwanza; ukishindwa, haukuhifadhiwa ili mmiliki
      ajaribu tena badala ya kudhani umefika.

    Bot inasimama kwa mazungumzo haya (kama haikuwa imesimama), ili
    isimkatize binadamu katikati ya mazungumzo. Mmiliki anairudisha kwa
    kitufe au `endelea`.
    """
    from .models import Message

    text = (text or '').strip()[:MAX_REPLY]
    if not text:
        return None, 'Ujumbe ni mtupu.'

    wa_id = ''
    if not is_web(conv):
        from .bridge import BaileysHandler
        jid = (conv.metadata or {}).get('jid') or None
        res = BaileysHandler(conv.bot, jid=jid).send_text(conv.customer_phone, text, jid=jid)
        if not res.get('success'):
            logger.error('[%s] jibu la mmiliki halikufika kwa %s: %s',
                         conv.bot.session_name, conv.customer_phone, res.get('error'))
            return None, 'WhatsApp haikutuma ujumbe. Hakikisha bot imeunganishwa, kisha jaribu tena.'
        wa_id = res.get('message_id', '') or ''
        # WhatsApp imepokea ujumbe: dashibodi inapiga mlio wa 'umefika'
        from . import pulse
        pulse.event(conv.bot_id, 'delivered', {'conv': str(conv.id), 'ch': 'whatsapp'})

    conv.start_handoff(by='owner', reason='Mmiliki anajibu mwenyewe')

    now = timezone.now()
    msg = Message.objects.create(conversation=conv, role='assistant', content=text,
                                 ai_model=HUMAN, wa_message_id=wa_id, is_delivered=True)
    meta = conv.metadata or {}
    meta['human_replied_at'] = now.isoformat()
    meta['human_via'] = via
    conv.metadata = meta
    conv.last_message_at = now
    conv.save(update_fields=['metadata', 'last_message_at'])
    return msg, ''


# ══════════════════════════════════════════════════════════════
#  UOKOAJI
# ══════════════════════════════════════════════════════════════

def maybe_rescue(conv, now=None):
    """
    Mgeni wa tovuti amesubiri binadamu kwa muda mrefu bila jibu.

    Mara MOJA kwa kila handoff. Inarudisha Message iliyoundwa au None.
    Handoff iliyoanzishwa na mmiliki mwenyewe (`by='owner'`) haiokolewi:
    yeye ndiye aliyeamua kuzungumza na mteja huyo.
    """
    from .models import Message

    if not (is_web(conv) and conv.is_human_handoff and conv.handoff_at):
        return None
    if conv.handoff_by == 'owner' or human_is_live(conv):
        return None
    from . import widget_settings as ws
    bot = conv.bot
    now = now or timezone.now()
    # Nje ya saa za kazi hakuna wa kusubiri: mgeni anaambiwa papo hapo.
    offline = not ws.is_open(bot, now)
    wait = 0 if offline else ws.rescue_minutes(bot) * 60
    if (now - conv.handoff_at).total_seconds() < wait:
        return None

    meta = conv.metadata or {}
    stamp = conv.handoff_at.isoformat()
    if meta.get('rescued_for') == stamp:
        return None

    if offline:
        text = ws.server_text(bot, 'offline', hours=ws.hours_label(bot))
    else:
        text = ws.server_text(bot, 'rescue')
    msg = Message.objects.create(conversation=conv, role='assistant',
                                 content=text, ai_model=RESCUE, is_delivered=True)
    meta['rescued_for'] = stamp
    # `tickets.capture_from_web`: namba/email itakayofuata inakuwa ticket
    meta['rescued_offline'] = offline
    meta['rescued_at'] = now.isoformat()
    conv.metadata = meta
    conv.save(update_fields=['metadata'])
    conv.resume_bot()
    _tell_owner_rescued(conv, offline=offline)
    logger.info('[%s] uokoaji wa chat: %s', conv.bot.session_name, conv.customer_phone)
    return msg


def _tell_owner_rescued(conv, offline=False):
    """Ujumbe mfupi kwa mmiliki: bot imerudi kwa mgeni, bado anaweza kujibu."""
    from . import widget_settings as ws
    bot = conv.bot
    if not (bot.notify_handoff and bot.owner_whatsapp):
        return
    who = conv.customer_name or conv.wa_contact_name or 'Mgeni wa tovuti'
    if offline:
        why = ("aliomba muhudumu nje ya saa za kazi, kwa hiyo bot imemwomba aache "
               "namba au email na inaendelea kumhudumia.")
    else:
        why = (f"alisubiri dakika {ws.rescue_minutes(bot)} bila jibu, "
               "kwa hiyo bot imerudi kumhudumia.")
    text = (
        f"⏳ *{who}* (tovuti) {why}\n\n"
        f"Bado unaweza kumjibu: `jibu {short_ref(conv)} ujumbe wako`"
    )
    try:
        from .bridge import BaileysHandler, is_configured
        if is_configured():
            BaileysHandler(bot).send_text(bot.owner_whatsapp, text)
    except Exception:
        logger.exception('[%s] taarifa ya uokoaji kwa mmiliki imeshindwa', bot.session_name)


# ══════════════════════════════════════════════════════════════
#  KWA KIDIRISHA CHA TOVUTI
# ══════════════════════════════════════════════════════════════

def parse_cursor(raw):
    dt = parse_datetime(raw or '') if raw else None
    if dt and timezone.is_naive(dt):
        dt = timezone.make_aware(dt, dt_timezone.utc)
    return dt


def initial_cursor(conv):
    """
    Mgeni anafungua kidirisha. Majibu ya binadamu yaliyokuja baada ya
    ujumbe wake wa mwisho yanapaswa kumfikia (huenda alifunga tab
    akisubiri). Mgeni mpya: kuanzia sasa.
    """
    last = (conv.messages.filter(role='user').order_by('-created_at')
            .values_list('created_at', flat=True).first())
    if last:
        return last
    # Hajawahi kuandika: salamu ya mmiliki (`visitors.invite`) ilikuja kabla
    # hajafungua kidirisha, kwa hiyo tunaanzia mazungumzo yalipoanza, si sasa.
    # Si zaidi ya siku moja nyuma, ili salamu ya zamani isijitokeze wiki ijayo.
    now = timezone.now()
    return max(conv.started_at - timedelta(seconds=1), now - timedelta(days=1))


def pending(conv, cursor):
    """Jumbe za nje ya mzunguko (binadamu, uokoaji) baada ya `cursor`."""
    qs = conv.messages.filter(role='assistant', ai_model__in=OUT_OF_BAND)
    if cursor:
        qs = qs.filter(created_at__gt=cursor)
    return list(qs.order_by('created_at')[:20])
