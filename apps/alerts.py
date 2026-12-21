"""
Kanuni za alerts.

MSINGI: code ya kawaida ndiyo inayogundua matatizo, si AI. AI inatumika
kwa muhtasari tu. Alert lazima iwe ya uhakika, isiyo na ubashiri.

Kila alert ina `key` ya kipekee ili isirudiwe kila dakika 15. Dedup
inatumia IntegrationAuditLog — hakuna table mpya inayohitajika.
"""
import logging
from datetime import date, timedelta

from django.utils import timezone

from .integrations import base
from .live_config import live_config
from .models import IntegrationAuditLog, ManagedWebsite
from .notify import notify

logger = logging.getLogger(__name__)

# Muda wa kutorudia alert ileile
COOLDOWN = {
    'critical': timedelta(hours=6),
    'warning': timedelta(days=1),
    'info': timedelta(days=7),
}

DOMAIN_WARN_DAYS = 45
SSL_WARN_DAYS = 14
SYNC_DEAD_HOURS = 6


class Alert:
    __slots__ = ('key', 'level', 'title', 'body', 'website', 'every')

    def __init__(self, key, level, title, body, website, every=None):
        self.key = key
        self.level = level
        self.title = title
        self.body = body
        self.website = website
        # Muda wa kutorudia alert hii (badala ya COOLDOWN ya level yake)
        self.every = every

    def as_message(self):
        icon = {'critical': '🔴', 'warning': '🟡', 'info': '🔵'}[self.level]
        return (f'{icon} <b>{self.title}</b>\n'
                f'{self.website.name} — {self.website.client.name}\n\n'
                f'{self.body}')


# ══════════════════════════════════════════════════════════════════
#  KANUNI
# ══════════════════════════════════════════════════════════════════

def _rule_hosting_down(w, cfg):
    status = cfg.live_status
    if status == 'failed':
        yield Alert(f'down:{w.pk}', 'critical', 'Site iko chini',
                    'Deploy ya mwisho imeshindwa. Angalia logs kwenye '
                    'JamiiTek → Infrastructure.', w)
    elif status == 'suspended' and w.status == 'active':
        yield Alert(f'susp:{w.pk}', 'critical', 'Service imesimamishwa',
                    'Hosting imesimamishwa ingawa bili bado ni hai. '
                    'Angalia malipo ya provider.', w)


def _rule_domain_expiry(w, cfg):
    r = w.resolve(base.DOMAIN_EXPIRY)
    expiry = _as_date(r.value)
    if not expiry:
        # hakuna RDAP — jaribu ya mkono
        dom = w.domains.first()
        expiry = dom.expiry_date if dom else None
    if not expiry:
        return

    days = (expiry - timezone.now().date()).days
    if days > DOMAIN_WARN_DAYS or days < -30:
        return

    auto = w.resolve(base.DOMAIN_AUTORENEW).value
    dom = w.domains.first()
    if auto is None and dom:
        auto = dom.auto_renew

    if days < 0:
        # William (Des 22 2026): domain iliyoisha ni alert MOJA kwa siku, si kila saa 6
        # (mmexy.com ilileta alerts 4 kwa siku tangu Des 11).
        yield Alert(f'domexp:{w.pk}', 'critical', 'Domain IMEISHA',
                    f'Ilipitwa siku {abs(days)} zilizopita ({expiry}). '
                    'Site inaweza kuzimika wakati wowote.', w, every=timedelta(days=1))
    elif not auto:
        level = 'critical' if days <= 7 else 'warning'
        yield Alert(f'domexp:{w.pk}', level, 'Domain inakaribia kuisha',
                    f'Siku {days} zimebaki ({expiry}) na auto-renew '
                    f'HAIJAWASHWA. Renew kwa registrar sasa.', w)


def _rule_ssl_expiry(w, cfg):
    days = cfg.ssl_days_left
    if days is None or days > SSL_WARN_DAYS:
        return
    level = 'critical' if days <= 3 else 'warning'
    yield Alert(f'ssl:{w.pk}', level, 'SSL inakaribia kuisha',
                f'Siku {days} zimebaki. Kama ni Cloudflare au Render, '
                'inajirenew yenyewe — thibitisha tu.', w)


def _rule_sync_dead(w, cfg):
    cutoff = timezone.now() - timedelta(hours=SYNC_DEAD_HOURS)
    for integ in w.integrations.filter(is_active=True):
        if integ.sync_error and (integ.last_synced_at or timezone.now()) < cutoff:
            yield Alert(f'sync:{integ.pk}', 'warning',
                        f'Sync imekufa — {integ.provider}',
                        f'Saa {SYNC_DEAD_HOURS}+ bila mafanikio.\n'
                        f'<code>{integ.sync_error[:120]}</code>', w)


def _rule_storage(w, cfg):
    used, limit = cfg.disk_used_gb, cfg.disk_total_gb
    if not used or not limit:
        return
    pct = float(used) / float(limit) * 100
    if pct >= 85:
        yield Alert(f'disk:{w.pk}', 'warning' if pct < 95 else 'critical',
                    'Storage inakaribia kikomo',
                    f'{used} GB kati ya {limit} GB ({pct:.0f}%). '
                    'Wakati wa kuzungumza na mteja kuhusu plan.', w)


def _rule_hosting_billing(w, cfg):
    days = (w.hosting_end_date - timezone.now().date()).days
    if 0 < days <= 7 and w.status == 'active':
        yield Alert(f'bill:{w.pk}', 'info', 'Hosting inaisha',
                    f'Siku {days} zimebaki. Tuma invoice kama '
                    'haujatuma bado.', w)


RULES = [
    _rule_hosting_down,
    _rule_domain_expiry,
    _rule_ssl_expiry,
    _rule_sync_dead,
    _rule_storage,
    _rule_hosting_billing,
]


# ══════════════════════════════════════════════════════════════════
#  ENDESHAJI
# ══════════════════════════════════════════════════════════════════

def _as_date(value):
    if isinstance(value, date):
        return value
    if isinstance(value, str) and value:
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None
    return None


def collect(website=None):
    """Rudisha alerts zote zilizopo sasa hivi."""
    qs = ManagedWebsite.objects.select_related('client').prefetch_related(
        'integrations', 'domains')
    if website is not None:
        qs = qs.filter(pk=website.pk)
    else:
        qs = qs.exclude(status='terminated')

    alerts = []
    for w in qs:
        cfg = live_config(w)
        for rule in RULES:
            try:
                alerts.extend(rule(w, cfg))
            except Exception as e:
                logger.warning('Rule %s imeshindwa kwa %s: %s',
                               rule.__name__, w.pk, type(e).__name__)
    return alerts


def _recently_sent(alert):
    since = timezone.now() - (getattr(alert, 'every', None) or COOLDOWN[alert.level])
    return IntegrationAuditLog.objects.filter(
        action='alert', created_at__gte=since,
        detail__key=alert.key).exists()


def dispatch(alerts, dry_run=False):
    """Tuma alerts ambazo hazijatumwa hivi karibuni.

    Alerts zote mpya za ukaguzi mmoja zinatumwa kwenye ujumbe MMOJA (email moja), si moja moja —
    tovuti tano zenye domain zilizoisha zilileta email tano mfululizo. Email ina kadi moja kwa
    kila alert; Telegram/WhatsApp zinapata maandishi ya combined_message().
    """
    fresh = [a for a in alerts if not _recently_sent(a)]
    if fresh and not dry_run:
        notify(combined_message(fresh), email=email_parts(fresh))
        for a in fresh:
            IntegrationAuditLog.record(
                'alert', website=a.website,
                detail={'key': a.key, 'level': a.level, 'title': a.title})
    return fresh


_ORDER = {'critical': 0, 'warning': 1, 'info': 2}


def combined_message(alerts):
    if len(alerts) == 1:
        return alerts[0].as_message()
    alerts = sorted(alerts, key=lambda a: _ORDER[a.level])
    icon = {'critical': '🔴', 'warning': '🟡', 'info': '🔵'}[alerts[0].level]
    head = f'{icon} <b>{len(alerts)} alerts need attention</b>'
    return head + '\n\n' + '\n\n'.join(a.as_message() for a in alerts)


# ══════════════════════════════════════════════════════════════════
#  EMAIL — kadi moja kwa kila alert
# ══════════════════════════════════════════════════════════════════

# kiambishi cha key -> (lebo ya Kiingereza, maandishi ya kiungo)
_KINDS = {
    'down': ('Site down', 'Open website'),
    'susp': ('Service suspended', 'Open website'),
    'domexp': ('Domain expiring', 'Renew domain'),
    'ssl': ('SSL ending', 'Check SSL'),
    'sync': ('Sync stopped', 'Check integration'),
    'disk': ('Storage almost full', 'Open website'),
    'bill': ('Hosting ending', 'Open website'),
}


def _domain(w):
    dom = next(iter(w.domains.all()), None)        # .all() inatumia prefetch ya collect()
    if dom:
        return dom.domain_name
    from urllib.parse import urlparse
    return urlparse(w.url or '').netloc


def alert_card(a):
    from . import alert_email
    from .notify import _plain
    prefix = a.key.split(':', 1)[0]
    tag, action = _KINDS.get(prefix, (a.title, 'Open website'))
    if prefix == 'domexp' and 'IMEISHA' in a.title:
        tag = 'Domain expired'
    if prefix == 'sync' and '—' in a.title:
        tag = f"{tag} · {a.title.split('—', 1)[1].strip()}"
    w = a.website
    meta = ' · '.join(x for x in (_domain(w), w.client.name) if x)
    return alert_email.card(a.level, _plain(a.body), tag=tag, title=w.name, meta=meta,
                            url=alert_email.admin_url(f'/manage/websites/{w.pk}/'), action=action)


def email_parts(alerts):
    """(subject, maandishi, html) ya email ya alerts."""
    from . import alert_email
    alerts = sorted(alerts, key=lambda a: _ORDER[a.level])
    icon = {'critical': '🔴', 'warning': '🟡', 'info': '🔵'}[alerts[0].level]
    n = len(alerts)
    if n == 1:
        c = alert_card(alerts[0])
        subject = f"[JamiiTek] {icon} {c['tag']} — {alerts[0].website.name}"
        heading = '1 thing needs your attention'
    else:
        subject = f'[JamiiTek] {icon} {n} alerts need attention'
        heading = f'{n} things need your attention'
    body, html = alert_email.render(subject, [alert_card(a) for a in alerts], heading=heading, counts=n > 1)
    return subject[:150], body, html
