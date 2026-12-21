"""
CRM ya JamiiBot (hatua 6 ya tawk.to): wateja, deals na ripoti.

PENGO
Mmiliki alikuwa na mazungumzo, ticket na oda, kila kimoja ukurasa wake.
Hakuna mahali pa kuona "huyu ni nani, namba yake ni ipi, amenunua nini",
wala kufuatilia biashara inayozungumzwa (oda kubwa ya jumla, mkataba)
mpaka ifanikiwe. Na hakuna aliyejua kama timu inawajibu wateja haraka.

SASA
  • Contacts: kila mteja (tovuti na WhatsApp) mara moja, na namba/email
    zilizopatikana kwenye mazungumzo, ticket na oda zake. Utafutaji,
    kichujio cha tag, na CSV ya kupeleka Excel.
  • Deals: biashara zinazoweza kutokea, kwenye safu nne
    (New → In talks → Won / Lost), zikiunganishwa na mteja.
  • Reports: siku 7 au 30. Mazungumzo kwa kituo, waliohitaji muhudumu,
    muda wa jibu la kwanza la timu, walioachwa (uokoaji), ticket, alama
    za wateja, wageni, oda, mauzo na thamani ya deals.

Kila hesabu ni swali moja au machache (database iko Supabase, kila swali
ni safari ya mtandao), si swali kwa kila safu.
"""
import re
from datetime import datetime, time, timedelta

from django.db.models import Count, Q, Sum
from django.utils import timezone

from . import livechat

LIST_LIMIT = 300        # Contacts: safu za karibuni tu; utafutaji uko kwa database
EXPORT_LIMIT = 5000     # CSV: wateja wote (kwa kawaida), si 300 za ukurasa
SCAN_LIMIT = 2000       # Kichujio cha tag kinachuja mazungumzo haya ya karibuni
MAX_TITLE = 120
MAX_NOTE = 1000
MAX_AMOUNT = 2_000_000_000
PERIODS = (7, 30)

STAGE_KEYS = ('new', 'talks', 'won', 'lost')
OPEN_STAGES = ('new', 'talks')
CLOSED_STAGES = ('won', 'lost')


# ══════════════════════════════════════════════════════════════
#  CONTACTS
# ══════════════════════════════════════════════════════════════

def _real_phone(raw):
    """Namba halisi (tarakimu 9–14), si LID ya WhatsApp wala funguo ya tovuti."""
    d = re.sub(r'\D', '', raw or '')
    return d if 9 <= len(d) <= 14 else ''


def _tel(digits):
    """0712… → +255712…; tarakimu tupu → ''."""
    if not digits:
        return ''
    if digits.startswith('0') and len(digits) == 10:
        digits = '255' + digits[1:]
    return '+' + digits


def contacts(bot, q='', tag='', channel='', limit=LIST_LIMIT, totals=False):
    """
    Orodha ya wateja: mazungumzo moja = mteja mmoja (kwa sasa mgeni wa tovuti
    na mteja wa WhatsApp hawaunganishwi hata kama ni mtu mmoja; hatuna njia
    ya kuthibitisha hilo).

    Kila safu inapata: `channel`, `ref`, `display_name`, `phone`, `tel`,
    `email`, `n_tickets`, `n_orders`, `spent`, `n_deals`.

    Yote kwa swali MOJA la database: hesabu na jina/namba/email kutoka kwenye
    ticket na oda ni subquery ndani ya SELECT ile ile (awali maswali 3, kila
    moja ~0.2s kutoka Oregon hadi Stockholm). `totals=True` inaongeza hesabu
    za vichujio (wote / tovuti / waliozuiwa) kwenye kila safu, `_t_*`.
    """
    from django.db.models import OuterRef, Subquery
    from .models import Deal, Order, Ticket
    from .onetrip import count, total

    qs = bot.conversations.all()
    q = (q or '').strip()[:80]
    if q:
        qs = qs.filter(Q(customer_name__icontains=q) | Q(wa_contact_name__icontains=q)
                       | Q(customer_phone__icontains=q) | Q(notes__icontains=q)
                       | Q(tickets__phone__icontains=q) | Q(tickets__email__icontains=q)
                       | Q(tickets__name__icontains=q)).distinct()
    if channel == 'web':
        qs = qs.filter(customer_phone__startswith='w')
    elif channel == 'whatsapp':
        qs = qs.exclude(customer_phone__startswith='w')
    elif channel == 'banned':
        qs = qs.filter(is_banned=True)

    tickets = Ticket.objects.filter(conversation=OuterRef('pk'))
    orders = Order.objects.filter(conversation=OuterRef('pk'))

    def latest(rel, field):
        # Thamani ya mwisho isiyo tupu (ticket/oda ya karibuni yenye kitu)
        return Subquery(rel.exclude(**{field: ''}).exclude(**{f'{field}__isnull': True})
                        .order_by('-created_at').values(field)[:1])

    qs = qs.annotate(
        n_tickets=count(tickets), n_orders=count(orders),
        n_deals=count(Deal.objects.filter(conversation=OuterRef('pk'))),
        _tk_name=latest(tickets, 'name'), _tk_phone=latest(tickets, 'phone'),
        _tk_email=latest(tickets, 'email'),
        _od_name=latest(orders, 'customer_name'), _od_phone=latest(orders, 'customer_phone'),
        _od_spent=total(orders.filter(status__in=('paid', 'delivered')), 'total'),
    ).order_by('-last_message_at')
    if totals:
        every = bot.conversations.all()
        qs = qs.annotate(_t_total=count(every),
                         _t_web=count(every.filter(customer_phone__startswith='w')),
                         _t_banned=count(every.filter(is_banned=True)))

    tag = (tag or '').strip().lower()
    if tag:
        rows = [c for c in qs[:max(SCAN_LIMIT, limit)] if tag in (c.tags or [])][:limit]
    else:
        rows = list(qs[:limit])

    for c in rows:
        c.channel = 'web' if livechat.is_web(c) else 'whatsapp'
        c.ref = livechat.short_ref(c) if c.channel == 'web' else ''
        own = '' if c.channel == 'web' else _real_phone(c.customer_phone)
        phone = (own or _real_phone((c.metadata or {}).get('provided_phone', ''))
                 or _real_phone(c._tk_phone) or _real_phone(c._od_phone))
        c.phone = phone
        c.tel = _tel(phone)
        c.wa_link = f'https://wa.me/{c.tel[1:]}' if c.tel else ''
        c.email = c._tk_email or ''
        c.display_name = (c.customer_name or c.wa_contact_name or c._tk_name or c._od_name
                          or ('Website visitor' if c.channel == 'web' else 'WhatsApp customer'))
        c.spent = c._od_spent or 0
    return rows


def tag_options(bot):
    """Tag zote zinazotumika kwenye mazungumzo ya karibuni, kwa kichujio."""
    seen = set()
    for tags in bot.conversations.order_by('-last_message_at').values_list('tags', flat=True)[:SCAN_LIMIT]:
        seen.update(tags or [])
    return sorted(seen)


CSV_HEADER = ['Name', 'Channel', 'Phone', 'Email', 'Tags', 'Notes', 'Chats (messages)',
              'Rating', 'Tickets', 'Orders', 'Paid (TZS)', 'Deals', 'First seen', 'Last seen', 'Banned']


def csv_rows(rows):
    local = timezone.localtime
    for c in rows:
        yield [c.display_name, 'Website' if c.channel == 'web' else 'WhatsApp', c.tel, c.email,
               ', '.join(c.tags or []), c.notes, c.message_count,
               {'up': 'Good', 'down': 'Bad'}.get(c.rating, ''), c.n_tickets, c.n_orders, c.spent,
               c.n_deals, f"{local(c.started_at):%Y-%m-%d %H:%M}",
               f"{local(c.last_message_at):%Y-%m-%d %H:%M}", 'Yes' if c.is_banned else '']


# ══════════════════════════════════════════════════════════════
#  DEALS
# ══════════════════════════════════════════════════════════════

def parse_amount(raw):
    """'600,000' / '600 000' / 'TZS 600000' → 600000; kitu kibaya → None."""
    d = re.sub(r'[^\d]', '', str(raw or ''))
    if not d:
        return 0 if not str(raw or '').strip() else None
    n = int(d[:12])
    return n if n <= MAX_AMOUNT else None


def save_deal(bot, data, deal=None):
    """
    Unda au hariri deal. `data`: title, amount, stage, note, conv (uuid au '').
    Inarudisha (deal, kosa). Kosa ni ujumbe wa Kiingereza (dashboard).
    """
    from .models import Conversation, Deal

    title = re.sub(r'\s+', ' ', (data.get('title') or '')).strip()[:MAX_TITLE]
    if not title:
        return None, 'Give the deal a name, e.g. "20 pairs wholesale".'
    amount = parse_amount(data.get('amount'))
    if amount is None:
        return None, 'Write the amount in TZS, numbers only.'
    stage = data.get('stage') or (deal.stage if deal else 'new')
    if stage not in STAGE_KEYS:
        return None, 'Unknown stage.'

    conv = None
    raw_conv = (data.get('conv') or '').strip()
    if raw_conv:
        try:
            conv = Conversation.objects.filter(bot=bot, id=raw_conv).first()
        except Exception:      # si uuid halali
            conv = None
        if conv is None:
            return None, 'That customer was not found.'

    if deal is None:
        deal = Deal(bot=bot)
    deal.title = title
    deal.amount = amount
    deal.note = (data.get('note') or '').strip()[:MAX_NOTE]
    if raw_conv or deal.pk is None:
        deal.conversation = conv
    _set_stage_fields(deal, stage)
    deal.save()
    return deal, ''


def _set_stage_fields(deal, stage):
    """`closed_at` = ilipofungwa (Won/Lost); ikirudi New/In talks inafutwa."""
    if stage in CLOSED_STAGES:
        if deal.stage not in CLOSED_STAGES or not deal.closed_at:
            deal.closed_at = timezone.now()
    else:
        deal.closed_at = None
    deal.stage = stage


def move(deal, stage):
    if stage not in STAGE_KEYS:
        return False
    if stage != deal.stage:
        _set_stage_fields(deal, stage)
        deal.save(update_fields=['stage', 'closed_at', 'updated_at'])
    return True


def board(bot):
    """{'new': {'deals': [...], 'total': n, 'label': 'New'}, ...} kwa swali moja."""
    from .models import Deal
    labels = dict(Deal.STAGES)
    cols = {k: {'key': k, 'label': labels[k], 'deals': [], 'total': 0} for k in STAGE_KEYS}
    # Zilizofungwa zamani hazijazi ubao: Won/Lost za siku 90 za mwisho tu
    since = timezone.now() - timedelta(days=90)
    qs = (Deal.objects.filter(bot=bot)
          .filter(Q(stage__in=OPEN_STAGES) | Q(closed_at__gte=since))
          .select_related('conversation').order_by('-updated_at')[:400])
    for d in qs:
        c = d.conversation
        d.who = ''
        if c:
            d.who = c.customer_name or c.wa_contact_name or (
                f'Website · {livechat.short_ref(c)}' if livechat.is_web(c) else _real_phone(c.customer_phone) or 'WhatsApp customer')
        col = cols[d.stage]
        col['deals'].append(d)
        col['total'] += d.amount
    return [cols[k] for k in STAGE_KEYS]


# ══════════════════════════════════════════════════════════════
#  REPORTS
# ══════════════════════════════════════════════════════════════

def _minutes(td):
    return round(td.total_seconds() / 60, 1)


def first_response_times(bot, since):
    """
    Dakika kati ya mteja kuhitaji muhudumu (`handoff_at`) na jibu la kwanza la
    timu (ujumbe wa `livechat.HUMAN`), kwa waliohitaji muhudumu tangu `since`.
    Handoff aliyoianzisha mmiliki mwenyewe hazihesabiwi: hapo mmiliki ndiye
    aliyeandika kwanza.
    Inarudisha (orodha ya dakika, idadi isiyojibiwa).
    """
    from django.db.models import OuterRef, Subquery
    from .models import Message
    first = (Message.objects.filter(conversation=OuterRef('pk'), ai_model=livechat.HUMAN,
                                    created_at__gte=OuterRef('handoff_at'))
             .order_by('created_at').values('created_at')[:1])
    rows = (bot.conversations.filter(handoff_at__gte=since)
            .exclude(handoff_by='owner')
            .annotate(first_human=Subquery(first))
            .values_list('handoff_at', 'first_human'))
    mins, missed = [], 0
    for at, reply in rows:
        if reply:
            mins.append(_minutes(reply - at))
        else:
            missed += 1
    return mins, missed


def _median(values):
    if not values:
        return None
    v = sorted(values)
    n = len(v)
    return v[n // 2] if n % 2 else round((v[n // 2 - 1] + v[n // 2]) / 2, 1)


def report(bot, days):
    from django.db.models.functions import ExtractHour, TruncDate
    from .models import Deal, Message, Order, Ticket, WebVisitor

    days = days if days in PERIODS else PERIODS[0]
    now = timezone.now()
    today = timezone.localdate()
    start_day = today - timedelta(days=days - 1)
    since = timezone.make_aware(datetime.combine(start_day, time.min))

    # Hesabu zote 22 kwa swali MOJA la database (awali maswali 9 tofauti,
    # kila moja safari ya ~0.15s kwenda Supabase).
    from . import onetrip
    cnt, tot = onetrip.count, onetrip.total
    convs = bot.conversations.filter(started_at__gte=since)
    web_q = Q(customer_phone__startswith='w')
    rated = bot.conversations.filter(rated_at__gte=since)
    msgs = Message.objects.filter(conversation__bot=bot, created_at__gte=since)
    tickets = Ticket.objects.filter(bot=bot)
    visitors = WebVisitor.objects.filter(bot=bot)
    orders = Order.objects.filter(bot=bot)
    paid = orders.filter(paid_at__gte=since, status__in=('paid', 'delivered'))
    deals = Deal.objects.filter(bot=bot)
    won = deals.filter(stage='won', closed_at__gte=since)
    open_deals = deals.filter(stage__in=OPEN_STAGES)
    n = onetrip.fetch(
        bot,
        c_total=cnt(convs), c_web=cnt(convs.filter(web_q)), c_wa=cnt(convs.exclude(web_q)),
        r_up=cnt(rated.filter(rating='up')), r_down=cnt(rated.filter(rating='down')),
        m_inbound=cnt(msgs.filter(role='user')),
        m_bot=cnt(msgs.filter(role='assistant').exclude(ai_model__in=livechat.OUT_OF_BAND)),
        m_team=cnt(msgs.filter(ai_model=livechat.HUMAN)),
        m_rescues=cnt(msgs.filter(ai_model=livechat.RESCUE)),
        handoffs=cnt(bot.conversations.filter(handoff_at__gte=since)),
        t_opened=cnt(tickets.filter(created_at__gte=since)),
        t_closed=cnt(tickets.filter(closed_at__gte=since)),
        t_open_now=cnt(tickets.filter(status='open')),
        v_seen=cnt(visitors.filter(last_seen__gte=since)),
        v_new=cnt(visitors.filter(first_seen__gte=since)),
        o_placed=cnt(orders.filter(created_at__gte=since).exclude(status='cancelled')),
        o_paid=cnt(paid), o_revenue=tot(paid, 'total'),
        d_won=cnt(won), d_won_value=tot(won, 'amount'),
        d_lost=cnt(deals.filter(stage='lost', closed_at__gte=since)),
        d_open=cnt(open_deals), d_open_value=tot(open_deals, 'amount'))

    def group(prefix):
        return {k[len(prefix):]: (v or 0) if not k.endswith(('revenue', 'value')) else v
                for k, v in n.items() if k.startswith(prefix)}

    c, r, m = group('c_'), group('r_'), group('m_')
    t, v, o, d = group('t_'), group('v_'), group('o_'), group('d_')
    handoffs = n['handoffs'] or 0
    # Hakuna aliyehitaji muhudumu? Hakuna swali la muda wa kujibu.
    mins, missed = first_response_times(bot, since) if handoffs else ([], 0)

    # Mazungumzo mapya kwa siku, tovuti na WhatsApp (swali moja)
    by_day = {}
    for row in [] if not c['total'] else (convs.annotate(_d=TruncDate('started_at'))
                .values('_d').annotate(web=Count('id', filter=web_q), wa=Count('id', filter=~web_q))
                .order_by()):
        by_day[row['_d']] = row
    daily = []
    for i in range(days):
        day = start_day + timedelta(days=i)
        row = by_day.get(day, {})
        daily.append({'date': day.strftime('%d %b'), 'web': row.get('web', 0), 'wa': row.get('wa', 0)})

    # Saa zenye jumbe nyingi za wateja (saa za Dar)
    hours = [0] * 24
    for row in [] if not m['inbound'] else (msgs.filter(role='user')
                .annotate(_h=ExtractHour('created_at', tzinfo=timezone.get_current_timezone()))
                .values('_h').annotate(n=Count('id')).order_by()):
        if row['_h'] is not None:
            hours[row['_h']] = row['n']
    peak = max(range(24), key=lambda h: hours[h]) if any(hours) else None

    answered = len(mins)
    return {
        'days': days, 'start': start_day, 'end': today, 'generated': now,
        'convs': c, 'ratings': r, 'msgs': m,
        'handoffs': handoffs, 'answered': answered, 'missed': missed,
        'median_reply': _median(mins),
        'within5': round(100 * sum(1 for x in mins if x <= 5) / answered) if answered else None,
        'satisfaction': round(100 * r['up'] / (r['up'] + r['down'])) if (r['up'] + r['down']) else None,
        'bot_share': round(100 * m['bot'] / (m['bot'] + m['team'])) if (m['bot'] + m['team']) else None,
        'tickets': t, 'visitors': v,
        'orders': {**o, 'revenue': o['revenue'] or 0},
        'deals': {**d, 'won_value': d['won_value'] or 0, 'open_value': d['open_value'] or 0},
        'daily': daily, 'hours': hours, 'peak_hour': peak,
    }
