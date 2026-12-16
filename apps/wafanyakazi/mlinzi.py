"""
Mlinzi wa tovuti za wateja — anagundua tatizo kabla mteja hajakupigia.

Kila saa 3 (CHECK_EVERY) anapitia tovuti za wateja zilizo "active"
(ManagedWebsite) na kuangalia:

  • Je, inafunguka? (HTTP; tatizo linaripotiwa likijirudia mara 2 mfululizo,
    ili hitilafu ya sekunde moja isikusumbue)
  • Cheti cha SSL (https) kinaisha ndani ya siku 14?

Tatizo likionekana, Ibrahimu anaandaa kazi ya haraka yenye rasimu ya ujumbe
kwa mteja ("tumeona, tunashughulikia") — inasubiri idhini yako, kwa sababu
ni wewe utakayerekebisha. Tovuti ikirudi, kazi inafungwa yenyewe.

Domain zinazokaribia kuisha tayari zinashughulikiwa na renewals.py (invoice).
"""
import logging
import socket
import ssl
from datetime import datetime, timedelta, timezone as dt_timezone
from urllib.parse import urlparse

import requests

from .board import found, site
from .models import Alama
from .team import signature

logger = logging.getLogger(__name__)

SLUG = 'ibrahimu'
CHECK_EVERY = timedelta(hours=3)
PER_RUN = 25
TIMEOUT = 15
FAILS_BEFORE_ALERT = 2
SSL_WARN_DAYS = 14
HEADERS = {'User-Agent': 'JamiiTek-Mlinzi/1.0 (+https://www.jamiitek.com)'}


def is_up(url):
    """Rudisha (inafunguka, maelezo)."""
    try:
        r = requests.get(url, timeout=TIMEOUT, headers=HEADERS, allow_redirects=True)
    except requests.exceptions.SSLError:
        return False, 'cheti cha SSL kina tatizo'
    except requests.exceptions.Timeout:
        return False, f'haikujibu ndani ya sekunde {TIMEOUT}'
    except requests.exceptions.RequestException as exc:
        return False, f'haipatikani ({type(exc).__name__})'
    if r.status_code >= 500:
        return False, f'server inarudisha kosa {r.status_code}'
    if r.status_code in (404, 410):
        return False, f'ukurasa wa mwanzo haupo ({r.status_code})'
    return True, f'inafunguka ({r.status_code})'


def ssl_days_left(url):
    """Siku zilizobaki kwa cheti cha SSL, au None (si https / haikusomeka)."""
    parsed = urlparse(url)
    if parsed.scheme != 'https' or not parsed.hostname:
        return None
    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((parsed.hostname, parsed.port or 443), timeout=TIMEOUT) as sock:
            with ctx.wrap_socket(sock, server_hostname=parsed.hostname) as tls:
                cert = tls.getpeercert()
        ends = datetime.strptime(cert['notAfter'], '%b %d %H:%M:%S %Y %Z').replace(tzinfo=dt_timezone.utc)
        return (ends - datetime.now(dt_timezone.utc)).days
    except Exception:
        return None


def _client_contact(site_obj):
    client = getattr(site_obj, 'client', None)
    return (getattr(client, 'name', '') or '', getattr(client, 'phone', '') or '',
            getattr(client, 'email', '') or '')


def _draft_down(name, site_name):
    hello = f"Habari {name}," if name else "Habari,"
    return (f"{hello} tumeona kwamba tovuti yako ({site_name}) haipatikani kwa sasa. "
            "Tayari tunalishughulikia na tutakujulisha ikirudi hewani. "
            f"Samahani kwa usumbufu.\n\n— {signature(SLUG).splitlines()[0]}, JamiiTek")


def check(now):
    from apps.models import ManagedWebsite

    last = Alama.get('mlinzi:last')
    if last:
        try:
            if now - datetime.fromisoformat(last) < CHECK_EVERY:
                return {'detail': 'si muda wake bado'}
        except ValueError:
            pass
    Alama.put('mlinzi:last', now.isoformat(timespec='seconds'))

    sites = (ManagedWebsite.objects.filter(status='active').exclude(url='')
             .select_related('client').order_by('pk')[:PER_RUN])
    down_seen, ssl_seen = set(), set()
    report = {'checked': 0, 'down': 0, 'ssl': 0}
    for s in sites:
        report['checked'] += 1
        up, why = is_up(s.url)
        fail_key = f'mlinzi:fail:{s.pk}'
        name, phone, email = _client_contact(s)
        if up:
            Alama.put(fail_key, '0')
        else:
            fails = int(Alama.get(fail_key, '0') or 0) + 1
            Alama.put(fail_key, str(fails))
            key = f'ibra:mlinzi:{s.pk}:down'
            if fails >= FAILS_BEFORE_ALERT:
                down_seen.add(key)
                report['down'] += 1
                channel = 'whatsapp' if phone else 'email' if email else 'none'
                draft = None
                if channel == 'whatsapp':
                    draft = (lambda n=name, sn=s.name: _draft_down(n, sn))
                elif channel == 'email':
                    draft = (lambda n=name, sn=s.name: (
                        f'{sn}: we are on it',
                        f"Hello {n or 'there'},\n\nWe noticed that your website ({sn}) is not "
                        "reachable at the moment. We are already working on it and will let you "
                        "know as soon as it is back online. Sorry for the inconvenience.\n\n"
                        f"{signature(SLUG, 'en')}"))
                found(SLUG, key, f'Tovuti ya mteja iko chini: {s.name}', draft=draft, priority=1,
                      detail=f"{s.url} — {why} (mara {fails} mfululizo). Irekebishe kwanza; "
                             "ujumbe kwa mteja ni wa hiari.",
                      link=site(f'/admin/apps/managedwebsite/{s.pk}/change/'),
                      channel=channel, recipient_name=name[:160],
                      recipient_phone=phone[:40], recipient_email=email)

        days = ssl_days_left(s.url) if up else None
        if days is not None and days <= SSL_WARN_DAYS:
            key = f'ibra:mlinzi:{s.pk}:ssl'
            ssl_seen.add(key)
            report['ssl'] += 1
            found(SLUG, key, f'Cheti cha SSL cha {s.name} kinaisha baada ya siku {max(days, 0)}',
                  priority=1 if days <= 3 else 2,
                  detail=f"{s.url}: cheti kinaisha baada ya siku {max(days, 0)}. "
                         "Kirefushe (mf. Let's Encrypt / hosting) kabla wateja hawajaona onyo la "
                         "'Not secure'.",
                  link=site(f'/admin/apps/managedwebsite/{s.pk}/change/'))
    # Tovuti zilizorudi / vyeti vilivyorefushwa: funga kazi zao
    checked_down = {f'ibra:mlinzi:{s.pk}:down' for s in sites}
    checked_ssl = {f'ibra:mlinzi:{s.pk}:ssl' for s in sites}
    _settle_keys(checked_down - down_seen, 'Tovuti imerudi hewani.')
    _settle_keys(checked_ssl - ssl_seen, 'Cheti cha SSL kimerefushwa.')
    return report


def _settle_keys(keys, result):
    from .models import Kazi
    for kazi in Kazi.objects.filter(key__in=list(keys), status__in=Kazi.LIVE):
        kazi.close(Kazi.DONE, result)


def run(now):
    return check(now)
