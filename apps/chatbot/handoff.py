"""
Handoff — mteja anapohitaji binadamu.

SHERIA MOJA INAYOONGOZA KILA KITU HAPA:
Bot ikishasimama kwa mazungumzo fulani, HAIJIBU TENA hata mara moja
mpaka mmiliki aseme irudi. Si "inajibu kwa upole", si "inakumbusha
kila baada ya muda" — inanyamaza kabisa.

Sababu: mteja ameambiwa "nakuunganisha na mtu halisi". Bot ikiendelea
kuandika baada ya hapo, ahadi ile inakuwa uongo, na mteja anajua
anazungumza na mashine iliyodai imeondoka.

Zamani `is_human_handoff = True` iliwekwa na hakuna kilichofuata:
hakuna aliyearifiwa, na ujumbe uliofuata ulipita kwenye AI kama
kawaida.

MMILIKI ANAZUNGUMZA NA BOT KWA WHATSAPP
Bot inatuma taarifa kwenye namba ya mmiliki kutoka WhatsApp ya
biashara. Mmiliki anajibu pale pale kwa amri:

    orodha              — mazungumzo yanayosubiri
    jibu a1b2c3 ujumbe  — mjibu mgeni wa tovuti (kumbukumbu iko kwenye taarifa)
    endelea 255712...   — bot irudi kwa mteja huyo
    endelea             — bot irudi kwa aliyesubiri muda mrefu zaidi
    simamisha 255712... — simamisha bot kwa mteja huyo
    msaada              — orodha ya amri

Hakuna app ya kupakua, hakuna ukurasa wa kufungua. Mmiliki wa duka
la Kariakoo hatatafuta dashboard akiwa kwenye foleni ya benki — lakini
atajibu WhatsApp.
"""
import logging
import re

from django.utils import timezone

logger = logging.getLogger('chatbot.handoff')


# ══════════════════════════════════════════════════════════════
#  KUTAMBUA
# ══════════════════════════════════════════════════════════════
# Maneno haya yalikuwa mara mbili — `views.py` na `ai_engine.py` —
# na orodha hizo mbili hazikulingana. Sasa ziko hapa pekee.

TRIGGERS = [
    # Kiswahili
    'binadamu', 'muhudumu', 'mtoa huduma', 'huduma kwa wateja', 'mtu halisi', 'mtu mwenyewe', 'mwambie mtu', 'nizungumze na mtu',
    'naomba kuongea na', 'nipigie', 'nipigie simu', 'piga simu', 'namba ya mmiliki',
    'muuzaji', 'meneja', 'mwenye duka', 'mwenye biashara', 'sitaki kuongea na robot',
    'wewe ni robot', 'wewe ni mashine',
    # Kiingereza
    'human', 'real person', 'real human', 'agent', 'operator', 'representative',
    'speak to someone', 'talk to someone', 'call me', 'customer service',
    'manager', 'not a bot', 'youre a bot', "you're a bot",
]

# Mteja aliyekasirika — hapa AI haipaswi kujaribu kutuliza, mtu ahitajika
FRUSTRATION = [
    'hujanielewa', 'haujanielewa', 'sijaelewa kabisa', 'unanichosha',
    'hii haisaidii', 'mnanicheza', 'nimechoka',
    'you dont understand', "you don't understand", 'this is useless',
    'not helpful', 'stop wasting my time',
]


# ══════════════════════════════════════════════════════════════
#  AHADI ZA BOT
# ══════════════════════════════════════════════════════════════
# Orodha ya maneno haitatosha kamwe. Mteja aliandika "mtu HARISI"
# badala ya "halisi" — herufi moja — na handoff haikuwaka. AI ikaona
# swali, ikaahidi kumuunganisha kwa maneno yake, na bot ikaendelea
# kuongea kwa sababu `is_human_handoff` haikuwekwa.
#
# Mteja aliambiwa "nitakupeleka kwa muhudumu" na hakuna aliyekuja.
#
# Kwa hiyo hatuangalii swali pekee — tunaangalia JIBU. Bot ikiahidi
# kuunganisha, tunaunganisha kweli. Hii inashinda makosa ya tahajia,
# lugha, na njia zote za kuuliza, kwa sababu inapima matokeo.

PROMISES = [
    # Kiswahili
    'nitakupeleka', 'nitakuunganisha', 'nimekuunganisha', 'nakuunganisha',
    'muhudumu', 'nitamwita', 'atakujibu', 'atawasiliana nawe',
    'timu yetu itakujibu', 'subiri kidogo',
    # Kiingereza
    'connect you', 'connecting you', 'transfer you', 'transferring you',
    'someone will', 'a team member', 'our team will', 'get back to you shortly',
    'hold on', 'put you through',
]


NOT_HANDOFF = [
    'human hair', 'human-hair', 'agent wa', 'mpesa agent', 'm-pesa agent', 'tigo pesa agent',
    'airtel money agent', 'travel agent', 'real estate agent', 'clearing agent', 'agent banking',
    'human resource', 'human rights', 'manager wa mradi',
]

# Mpaka wa neno: neno la handoff lisilingane ndani ya neno jingine ('human' ndani ya 'humanitarian')
_TRIGGER_RX = [(kw, re.compile(r'(?<![a-z])' + re.escape(kw) + r'(?![a-z])')) for kw in TRIGGERS]


def promised_handoff(reply):
    """
    Je, bot imeahidi kumuunganisha mteja na binadamu?

    Ikirudisha True, handoff inaanzishwa hata kama swali la mteja
    halikulingana na neno lolote la `TRIGGERS`.
    """
    low = (reply or '').lower()
    return any(kw in low for kw in PROMISES)


def detect(text):
    """
    Inarudisha (inahitajika, sababu) au (False, '').

    Ni kulinganisha maneno tu — haraka, bure, na haiwezi kukosea kwa
    njia ya hatari. AI nayo inaweza kuomba handoff yenyewe ikishindwa;
    hiyo inapita kwenye `by='ai'`.
    """
    low = (text or '').lower()
    # Bidhaa/huduma zenye maneno ya handoff ndani yake ("human hair",
    # "wakala/agent wa M-Pesa") si ombi la binadamu. Awali duka la nywele
    # lilimkabidhi kwa mmiliki kila mteja aliyeuliza bei ya "human hair".
    for phrase in NOT_HANDOFF:
        low = low.replace(phrase, ' ')

    for kw, rx in _TRIGGER_RX:
        if rx.search(low):
            return True, f"Mteja aliomba muhudumu ({kw})"

    for kw in FRUSTRATION:
        if kw in low:
            return True, f"Mteja amekasirika ({kw})"

    return False, ''


# ══════════════════════════════════════════════════════════════
#  AMRI ZA MMILIKI
# ══════════════════════════════════════════════════════════════

CMD_RESUME = ['endelea', 'rudi', 'resume', 'continue', 'maliza', 'done']
CMD_PAUSE  = ['simamisha', 'simama', 'pause', 'stop', 'shika']
CMD_LIST   = ['orodha', 'list', 'wanaosubiri', 'pending', 'nani']
CMD_HELP   = ['msaada', 'help', 'amri', 'commands']
CMD_LEADS  = ['wateja', 'leads']
CMD_REPLY  = ['jibu', 'reply']

# Kumbukumbu ya mgeni wa tovuti: herufi za mwisho za funguo yake ('a1b2c3'),
# au funguo nzima ('w3f9…'). Namba ya simu ina tarakimu 9 au zaidi.
_WEB_REF = re.compile(r'^w?[a-z0-9]{4,19}$')


def _is_web_ref(token):
    return bool(_WEB_REF.match(token or '')) and not (token.isdigit() and len(token) >= 9)


def parse_command(text):
    """
    Inarudisha (amri, namba) au (None, None).

    Namba ni ya hiari — 'endelea' bila namba inamaanisha aliyesubiri
    muda mrefu zaidi.
    """
    low = (text or '').strip().lower()
    if not low:
        return None, None

    parts = low.split()
    first = parts[0]
    phone = None

    m = re.search(r'(\+?\d[\d\s\-]{7,17})', low)
    if m and not (len(parts) > 1 and re.search(r'[a-z]', parts[1])):
        phone = re.sub(r'\D', '', m.group(1))
    elif len(parts) > 1 and _is_web_ref(parts[1]):
        # Mgeni wa tovuti: `endelea a1b2c3` — kumbukumbu, si namba
        phone = parts[1]

    if first in CMD_RESUME:
        return 'resume', phone
    if first in CMD_PAUSE:
        return 'pause', phone
    if first in CMD_LIST:
        return 'list', None
    if first in CMD_HELP:
        return 'help', None
    if first in CMD_LEADS:
        return 'leads', None
    return None, None


HELP_TEXT = (
    "*Amri za bot*\n\n"
    "`orodha` — ona mazungumzo yanayosubiri\n"
    "`jibu a1b2c3 ujumbe` — mjibu mgeni wa tovuti moja kwa moja\n"
    "`endelea` — bot irudi kwa aliyesubiri muda mrefu zaidi\n"
    "`endelea 255712345678` — bot irudi kwa mteja huyo\n"
    "`simamisha 255712345678` — simamisha bot kwa mteja huyo\n"
    "`wateja` — wateja wenye nia ya kununua (siku 7)\n"
    "`tiketi` — ticket zilizo wazi (walioacha namba nje ya saa za kazi)\n"
    "`funga 12` — funga ticket #12 ukishamhudumia mteja\n"
    "`msaada` — ujumbe huu"
)


def handle_owner_command(bot, wa, from_phone, text):
    """
    Inashughulikia ujumbe kutoka kwa mmiliki.

    Inarudisha True kama ujumbe ulikuwa amri (kwa hiyo usipite kwenye
    AI), au False kama ni mazungumzo ya kawaida.

    NB: mmiliki anaweza kuwa mteja wa bot yake mwenyewe. Ndiyo maana
    ujumbe usio amri unaachwa upite kama kawaida badala ya kuzuiwa.
    """
    from .models import Conversation

    if handle_reply_command(bot, wa, from_phone, text):
        return True

    from . import tickets
    if tickets.handle_owner_command(bot, wa, from_phone, text):
        return True

    cmd, phone = parse_command(text)
    if not cmd:
        return False

    if cmd == 'help':
        text = HELP_TEXT
        try:
            from apps.wafanyakazi import amri
            if amri.is_team_bot(bot):
                text += amri.HELP
        except Exception:
            pass
        wa.send_text(from_phone, text)
        return True

    if cmd == 'leads':
        from . import leads
        wa.send_text(from_phone, leads.owner_list_text(bot))
        return True

    waiting = (Conversation.objects
               .filter(bot=bot, is_human_handoff=True)
               .order_by('handoff_at'))

    if cmd == 'list':
        if not waiting.exists():
            wa.send_text(from_phone, "Hakuna mteja anayesubiri. Bot inashughulikia wote.")
            return True
        lines = [f"*Wanaosubiri ({waiting.count()})*", ""]
        for c in waiting[:10]:
            who = c.customer_name or c.wa_contact_name or 'Hajulikani'
            mins = c.handoff_waiting_minutes
            dur = f"dakika {mins}" if mins < 60 else f"saa {mins // 60}"
            lines.append(f"• *{who}* — {c.customer_phone}")
            lines.append(f"  amesubiri {dur} · {c.handoff_reason or 'hakuna sababu'}")
        lines.append("")
        lines.append("Andika `endelea <namba>` bot irudi.")
        wa.send_text(from_phone, "\n".join(lines))
        return True

    if cmd == 'resume':
        conv = _find(waiting, phone) if phone else waiting.first()
        if not conv:
            wa.send_text(from_phone,
                         f"Sijampata mteja {phone} anayesubiri." if phone
                         else "Hakuna mteja anayesubiri.")
            return True
        conv.resume_bot()
        who = conv.customer_name or conv.customer_phone
        wa.send_text(from_phone, f"Sawa. Bot imerudi kwa *{who}* ({conv.customer_phone}).")
        logger.info('[%s] handoff imemalizwa: %s', bot.session_name, conv.customer_phone)
        return True

    if cmd == 'pause':
        if not phone:
            wa.send_text(from_phone, "Andika namba: `simamisha 255712345678`")
            return True
        conv = Conversation.objects.filter(bot=bot).filter(
            customer_phone__endswith=phone[-9:]).first()
        if not conv:
            wa.send_text(from_phone, f"Sijampata mteja {phone}.")
            return True
        conv.start_handoff(by='owner', reason='Mmiliki alisimamisha')
        who = conv.customer_name or conv.customer_phone
        wa.send_text(from_phone,
                     f"Bot imesimama kwa *{who}*. Haitajibu mpaka useme `endelea {conv.customer_phone}`.")
        return True

    return False


def _find(qs, phone):
    """Namba zinakuja kwa maumbo tofauti (0712..., 255712..., +255712...)."""
    if not phone:
        return None
    if _is_web_ref(phone):
        # Mgeni wa tovuti: herufi za mwisho za funguo yake
        return qs.filter(customer_phone__startswith='w', customer_phone__iendswith=phone).first()
    tail = phone[-9:]
    return qs.filter(customer_phone__endswith=tail).first()


def handle_reply_command(bot, wa, from_phone, text):
    """
    `jibu a1b2c3 Habari, ndiyo tunayo` — mmiliki anamjibu mgeni wa tovuti
    kutoka WhatsApp yake. Jibu linafika kwenye kidirisha cha tovuti.

    Kwa mteja wa WhatsApp hili halihitajiki: mmiliki anamjibu moja kwa
    moja kwenye WhatsApp ya biashara.
    """
    raw = (text or '').strip()
    parts = raw.split(None, 2)
    if not parts or parts[0].lower() not in CMD_REPLY:
        return False
    if len(parts) < 3:
        wa.send_text(from_phone, "Andika hivi: `jibu a1b2c3 ujumbe wako`\n"
                                 "Kumbukumbu (a1b2c3) iko kwenye taarifa ya mgeni.")
        return True

    from . import livechat
    conv = livechat.find_web_conv(bot, parts[1])
    if not conv:
        wa.send_text(from_phone, f"Sijampata mgeni wa tovuti mwenye kumbukumbu {parts[1]}.")
        return True

    msg, err = livechat.human_reply(conv, parts[2], via='whatsapp')
    who = conv.customer_name or 'mgeni wa tovuti'
    if err:
        wa.send_text(from_phone, err)
    else:
        wa.send_text(from_phone,
                     f"✓ Imefika kwa *{who}* kwenye tovuti. Bot imesimama kwake.\n"
                     f"Ukimaliza: `endelea {livechat.short_ref(conv)}`")
    return True


# ══════════════════════════════════════════════════════════════
#  KUANZISHA HANDOFF
# ══════════════════════════════════════════════════════════════

def trigger(bot, wa, conv, from_phone, by='customer', reason=''):
    """
    Simamisha bot, mwambie mteja, mjulishe mmiliki.

    Inarudisha True kama handoff mpya imeanza.
    """
    started = conv.start_handoff(by=by, reason=reason)
    if not started:
        return False   # tayari ilikuwa imesimama

    # 1. Mteja — ahadi tunayoitimiza kwa kunyamaza baada ya hapa.
    #    WhatsApp nje ya saa za kazi: "atakujibu hivi punde" si kweli, kwa
    #    hiyo ombi linakuwa ticket na mteja anaambiwa lini atajibiwa.
    msg = ''
    try:
        from . import tickets
        msg = tickets.whatsapp_offline(conv)
    except Exception:
        logger.exception('[%s] ticket ya WhatsApp imeshindwa', bot.session_name)
    msg = msg or bot.human_handoff_msg or (
        "Nimekuunganisha na mtoa huduma wetu. "
        "Atakujibu hapa hivi punde — usifunge mazungumzo haya."
    )
    _send(wa, conv, from_phone, msg)

    # 2. Mteja kuhitaji binadamu NI kushindwa kwa bot. Hifadhi swali
    #    lililomfikisha hapo — mara nyingi ndilo bot isilolijua.
    if by == 'customer':
        try:
            from . import knowledge
            last = conv.messages.filter(role='user').order_by('-created_at').first()
            if last:
                knowledge.record(bot, conv, last.content, source='handoff')
        except Exception:
            logger.exception('kuhifadhi pengo kumeshindwa')

    # 3. Mmiliki
    notify_owner(bot, wa, conv, reason)

    logger.info('[%s] handoff: %s (%s)', bot.session_name, from_phone, reason)
    return True


def notify_owner(bot, wa, conv, reason=''):
    """Taarifa kwenda namba ya mmiliki kupitia WhatsApp ya biashara."""
    if not bot.notify_handoff:
        return
    owner = bot.owner_digits
    if not owner:
        logger.warning('[%s] hakuna owner_whatsapp — hakuna aliyearifiwa', bot.session_name)
        return

    # Usimtumie mmiliki taarifa kuhusu mazungumzo yake mwenyewe
    if bot.is_owner(conv.customer_phone):
        return

    who = conv.customer_name or conv.wa_contact_name or 'Mteja'
    recent = conv.get_recent_messages(limit=4)

    # LID (tarakimu 15) si namba ya simu — huwezi kuipigia. Kumwonyesha
    # mmiliki `158351803576497` kama "namba" kunamdanganya. Tunamwelekeza
    # kwenye chat badala yake.
    ident = (conv.customer_phone or '')
    is_lid = len(ident) >= 15
    contact = 'fungua chat kwenye WhatsApp ya biashara' if is_lid else ident
    if ident.startswith('w'):
        contact = 'mgeni wa tovuti'

    lines = [
        "🙋 *Mteja anasubiri muhudumu*",
        "",
        f"*{who}* — {contact}",
        f"Sababu: {reason or 'Ameomba'}",
    ]
    from . import tickets
    open_t = tickets.open_ticket(conv)
    if open_t:
        lines.append(f"🎫 Ticket #{open_t.number} (nje ya saa za kazi). "
                     f"Ukishamhudumia: `funga {open_t.number}`")
    # Mteja mwenye nia ya kununua: mmiliki aone anachotaka kabla ya kusoma chat
    from . import leads
    lead_lines = leads.summary_lines(leads.get(conv))
    if lead_lines:
        lines += ["", "💰 *Anataka kununua*", *lead_lines]
    lines += ["", "*Mazungumzo ya mwisho:*"]
    for m in recent:
        tag = "Mteja" if m.role == 'user' else "Bot"
        body = (m.content or '')[:140]
        lines.append(f"_{tag}:_ {body}")
    from . import livechat
    if livechat.is_web(conv):
        ref = livechat.short_ref(conv)
        lines += [
            "",
            "Bot imesimama kwa mgeni huyu wa tovuti.",
            f"Mjibu hapa hapa: `jibu {ref} ujumbe wako`",
            "au kwenye dashboard yako (Conversations).",
            _rescue_line(conv),
            f"Ukimaliza, andika: `endelea {ref}`",
        ]
    else:
        lines += [
            "",
            "Bot imesimama kwa mteja huyu na haitajibu tena.",
            f"Ukimaliza, andika: `endelea {conv.customer_phone}`",
        ]

    res = wa.send_text(bot.owner_whatsapp, "\n".join(lines))
    if res.get('success'):
        conv.handoff_notified_at = timezone.now()
        conv.save(update_fields=['handoff_notified_at'])
    else:
        logger.error('[%s] taarifa kwa mmiliki imeshindwa: %s',
                     bot.session_name, res.get('error'))


def _send(wa, conv, to, text):
    """
    Tuma kwa MTEJA na hifadhi.

    `wa.jid` ni ya mazungumzo haya, kwa hiyo ni sahihi hapa. Kwa
    mmiliki (`notify_owner`) hatuitumii — jid ingepeleka taarifa kwa
    mteja badala ya mmiliki.
    """
    from .models import Message
    res = wa.send_text(to, text, jid=getattr(wa, 'jid', None))
    Message.objects.create(
        conversation=conv, role='assistant', content=text,
        wa_message_id=res.get('message_id', '') or '',
    )
    return res


# ══════════════════════════════════════════════════════════════
#  KUMKUMBUSHA MMILIKI
# ══════════════════════════════════════════════════════════════

REMIND_AFTER_MINUTES = 15


def remind_owner_if_stale(bot, wa, conv, latest_text=''):
    """
    Mteja anaendelea kuandika lakini hajajibiwa na mtu.

    Bot HAIMJIBU mteja — hiyo ndiyo sheria. Lakini inaweza kumgusa
    mmiliki tena, kwa sababu mteja anayeandika mara ya tatu bila
    jibu ndiye anayekaribia kuondoka.

    Kikomo cha dakika 15 ni cha makusudi: mmiliki akipokea taarifa
    kila ujumbe, ataacha kuzisoma zote.
    """
    if not bot.notify_handoff or not bot.owner_digits:
        return

    last = conv.handoff_notified_at or conv.handoff_at
    if not last:
        return

    mins = int((timezone.now() - last).total_seconds() // 60)
    if mins < REMIND_AFTER_MINUTES:
        return

    who = conv.customer_name or conv.wa_contact_name or 'Mteja'
    waited = conv.handoff_waiting_minutes
    dur = f"dakika {waited}" if waited < 60 else f"saa {waited // 60}"

    lines = [
        "⏰ *Bado anasubiri*",
        "",
        f"*{who}* — {conv.customer_phone}",
        f"Amesubiri {dur} na ameandika tena:",
        "",
        f"_{(latest_text or '')[:180]}_",
        "",
        f"Ukimaliza: `endelea {conv.customer_phone}`",
    ]

    res = wa.send_text(bot.owner_whatsapp, "\n".join(lines))
    if res.get('success'):
        conv.handoff_notified_at = timezone.now()
        conv.save(update_fields=['handoff_notified_at'])


def _rescue_line(conv):
    """Mstari wa taarifa ya mmiliki: bot itarudi lini kwa mgeni wa tovuti."""
    from . import widget_settings as ws
    if not ws.is_open(conv.bot):
        return "Uko nje ya saa za kazi, kwa hiyo bot imemwomba aache namba au email."
    return f"Asipojibiwa ndani ya dakika {ws.rescue_minutes(conv.bot)}, bot itarudi kumhudumia."
