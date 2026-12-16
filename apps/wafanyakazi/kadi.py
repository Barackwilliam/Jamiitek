"""
Kadi ya alama ya timu: kila mfanyakazi wa AI anapimwa kwa siku 7 zilizopita.

  • rasimu      — kazi zenye rasimu alizoandaa
  • zimekubaliwa — ulizobonyeza Kubali/Tuma bila kubadilisha
  • zimerekebishwa — ulizobadilisha kabla ya kutuma (masomo mapya)
  • zimekataliwa — ulizoacha
  • ubora        — wastani wa alama za Mhakiki (1-10)
  • muda         — muda wa kati kutoka rasimu hadi uamuzi wako (saa)

Kadi inaingia kwenye muhtasari wa wiki wa William na kwenye panel ya timu.
"""
from datetime import timedelta
from statistics import median

from django.db.models import Avg

from .models import Kazi, Somo
from .team import ORDER, member


def scores(now, days=7):
    start = now - timedelta(days=days)
    rows = []
    for slug in ORDER:
        drafts = Kazi.objects.filter(worker=slug, created_at__gte=start).exclude(draft='')
        decided = Kazi.objects.filter(worker=slug, closed_at__gte=start).exclude(draft='')
        edited = Somo.objects.filter(worker=slug, created_at__gte=start).count()
        sent = decided.filter(status__in=[Kazi.SENT, Kazi.DONE]).count()
        dismissed = decided.filter(status=Kazi.DISMISSED).count()
        hours = [(k.closed_at - k.created_at).total_seconds() / 3600
                 for k in decided.only('created_at', 'closed_at') if k.closed_at and k.created_at]
        avg = drafts.filter(ubora__isnull=False).aggregate(a=Avg('ubora'))['a']
        rows.append({
            'slug': slug, 'name': member(slug)['name'],
            'rasimu': drafts.count(),
            'zimekubaliwa': max(sent - edited, 0),
            'zimerekebishwa': min(edited, sent) if sent else edited,
            'zimekataliwa': dismissed,
            'ubora': round(avg, 1) if avg is not None else None,
            'muda': round(median(hours), 1) if hours else None,
        })
    return rows


def _rate(row):
    total = row['zimekubaliwa'] + row['zimerekebishwa'] + row['zimekataliwa']
    return round(100 * row['zimekubaliwa'] / total) if total else None


def lines(now):
    rows = [r for r in scores(now) if r['rasimu'] or r['zimekubaliwa'] or r['zimekataliwa']]
    if not rows:
        return []
    out = ["🏅 *Kadi ya alama (siku 7)*"]
    for r in rows:
        parts = [f"rasimu {r['rasimu']}"]
        rate = _rate(r)
        if rate is not None:
            parts.append(f"{rate}% zimekubaliwa bila kubadilishwa")
        if r['zimerekebishwa']:
            parts.append(f"umerekebisha {r['zimerekebishwa']}")
        if r['zimekataliwa']:
            parts.append(f"umekataa {r['zimekataliwa']}")
        if r['ubora'] is not None:
            parts.append(f"ubora {r['ubora']}/10")
        if r['muda'] is not None:
            parts.append(f"uamuzi baada ya saa {r['muda']:g}")
        out.append(f"  • {r['name']}: " + ' · '.join(parts))
    return out
