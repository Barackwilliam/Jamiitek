"""
Audit log moja ya mfumo mzima (Manage → Infrastructure → Audit log).

Mmiliki anataka kuona KILA kinachofanyika mahali pamoja. Kumbukumbu zipo
kwenye vyanzo vinne tofauti; hapa zinaunganishwa kuwa mstari mmoja wa muda:

    IntegrationAuditLog  Infrastructure: tahadhari, sync, WhatsApp, kuunganisha
    ActivityEvent        wateja, malipo, logins, Admin, renewals, kila POST ya staff ndani ya Manage
    EmailLog             kila barua iliyotoka (na kama ilifika / ilizuiwa)
    VaultLog             nani aliona / alinakili password kwenye Credentials

Ukurasa unatumia "cursor" ya muda (`kabla`) badala ya namba za ukurasa, kwa
sababu vyanzo vinne haviwezi kuhesabiwa pamoja kwa offset.
"""
from datetime import datetime

from django.db.models import Q
from django.utils import timezone

PAGE = 60

# key: (lebo, icon, rangi)
KINDS = {
    'failed':  ('Imeshindwa', 'fas fa-triangle-exclamation', 'bad'),
    'alert':   ('Tahadhari', 'fas fa-bell', 'warn'),
    'money':   ('Malipo', 'fas fa-money-bill-wave', 'ok'),
    'staff':   ('Staff', 'fas fa-user-gear', 'acc'),
    'customer': ('Wateja', 'fas fa-user', 'acc'),
    'login':   ('Logins', 'fas fa-right-to-bracket', 'mute'),
    'email':   ('Barua', 'fas fa-envelope', 'acc'),
    'whatsapp': ('WhatsApp', 'fab fa-whatsapp', 'ok'),
    'infra':   ('Infrastructure', 'fas fa-server', 'acc'),
    'vault':   ('Credentials', 'fas fa-key', 'warn'),
}


def _kind(key, tone=None):
    label, icon, base = KINDS[key]
    return {'key': key, 'label': label, 'icon': icon, 'tone': tone or base}


def _infra_kind(action):
    a = (action or '').lower()
    if '_failed' in a or 'error' in a:
        return _kind('failed')
    if 'alert' in a:
        return _kind('alert')
    if 'baileys' in a or 'whatsapp' in a or 'bot' in a:
        return _kind('whatsapp')
    return _kind('infra')


def _activity_kind(e):
    a = e.action
    if e.level == 'danger' or a.endswith('_failed') or a == 'bot_disconnected':
        return _kind('failed')
    if a in ('payment_completed', 'payment_submitted', 'build_request_paid', 'payment_proof',
             'invoice_paid', 'renewal_invoice'):
        return _kind('money')
    if a.endswith('_login'):
        return _kind('login')
    if e.actor_kind == 'staff' or a.startswith('admin_') or a.startswith('website_') or a == 'manage_action':
        return _kind('staff', 'bad' if a == 'admin_delete' else None)
    if e.actor_kind == 'customer':
        return _kind('customer')
    return _kind('infra')


def _row(at, kind, title, summary='', who='', who_kind='system', where='', ip='', link='', code=''):
    return {'at': at, 'kind': kind, 'title': title, 'summary': summary, 'who': who or 'Mfumo',
            'who_kind': who_kind, 'where': where, 'ip': ip, 'link': link, 'code': code}


def _infra(before, q, limit):
    from apps.models import IntegrationAuditLog
    from apps.infra_views import audit_summary
    qs = (IntegrationAuditLog.objects.select_related('user', 'website')
          .only('created_at', 'action', 'ip_address', 'detail', 'user__username', 'website__name'))
    if before:
        qs = qs.filter(created_at__lt=before)
    if q:
        qs = qs.filter(Q(action__icontains=q) | Q(user__username__icontains=q)
                       | Q(website__name__icontains=q) | Q(ip_address__icontains=q))
    for r in qs[:limit]:
        k = _infra_kind(r.action)
        yield _row(r.created_at, k, r.action.replace('_', ' ').capitalize(), audit_summary(r.detail),
                   r.user.username if r.user else '', 'staff' if r.user else 'system',
                   r.website.name if r.website else '', r.ip_address or '', code=r.action)


def _activity(before, q, limit):
    from apps.models import ActivityEvent
    qs = ActivityEvent.objects.only('created_at', 'action', 'actor_kind', 'actor_name', 'title',
                                     'rows', 'link', 'level')
    if before:
        qs = qs.filter(created_at__lt=before)
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(action__icontains=q) | Q(actor_name__icontains=q)
                       | Q(actor_email__icontains=q))
    for e in qs[:limit]:
        rows = {str(r[0]): str(r[1]) for r in (e.rows or []) if isinstance(r, (list, tuple)) and len(r) == 2}
        summary = ' · '.join(f'{k}: {v}' for k, v in rows.items() if k not in ('IP', 'Ukurasa'))[:160]
        yield _row(e.created_at, _activity_kind(e), e.title, summary, e.actor_name, e.actor_kind,
                   ip=rows.get('IP', ''), link=e.link, code=e.action)


def _email(before, q, limit):
    from apps.models import EmailLog
    qs = EmailLog.objects.only('created_at', 'to_email', 'subject', 'category', 'status')
    if before:
        qs = qs.filter(created_at__lt=before)
    if q:
        qs = qs.filter(Q(to_email__icontains=q) | Q(subject__icontains=q))
    for m in qs[:limit]:
        bad = m.status in ('bounced', 'spam', 'blocked', 'error')
        k = _kind('failed') if bad else _kind('email')
        k = {**k, 'label': 'Barua' if not bad else 'Barua haikufika', 'icon': KINDS['email'][1]}
        yield _row(m.created_at, k, (m.subject or '').replace('*', '')[:160],
                   ' · '.join(x for x in (f'Kwa {m.to_email}', m.get_status_display(),
                                          (m.category or '').replace('_', ' ')) if x),
                   link=f'/manage/emails/?q={m.to_email}', code=m.status)


def _vault(before, q, limit):
    from apps.models import VaultLog
    qs = VaultLog.objects.select_related('user', 'project').only(
        'at', 'action', 'label', 'ip', 'user__username', 'project__name')
    if before:
        qs = qs.filter(at__lt=before)
    if q:
        qs = qs.filter(Q(label__icontains=q) | Q(user__username__icontains=q) | Q(project__name__icontains=q))
    for v in qs[:limit]:
        k = _kind('failed') if v.action == 'fail' else _kind('vault')
        yield _row(v.at, k, f'Credentials: {v.get_action_display()}', v.label,
                   v.user.username if v.user else '', 'staff', v.project.name if v.project else '',
                   v.ip or '', link=f'/manage/credentials/{v.project_id}/' if v.project_id else '',
                   code=f'vault_{v.action}')


SOURCES = (_infra, _activity, _email, _vault)


def parse_before(value):
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return None
    return dt if timezone.is_aware(dt) else timezone.make_aware(dt)


def feed(before=None, q='', kind='', size=PAGE):
    """Safu `size` za karibuni kabisa (kabla ya `before`) kutoka vyanzo vyote, + kama zipo zaidi."""
    # Kichujio cha aina kinatumika baada ya kusoma, kwa hiyo kila chanzo kinasomwa zaidi
    limit = size * 5 + 1 if kind else size + 1
    rows = []
    for source in SOURCES:
        try:
            rows.extend(source(before, q, limit))
        except Exception:                      # chanzo kimoja kikivunjika, vingine vionekane
            import logging
            logging.getLogger(__name__).exception('Audit feed: %s imeshindwa', source.__name__)
    if kind:
        rows = [r for r in rows if r['kind']['key'] == kind]
    rows.sort(key=lambda r: r['at'], reverse=True)
    more = len(rows) > size
    return rows[:size], more
