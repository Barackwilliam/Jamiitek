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

from django.db.models import Avg, Count

from .models import Kazi, Somo
from .team import ORDER, member


def scores(now, days=7):
    """Maswali 3 tu kwa timu nzima (panel inafunguka haraka hata DB ikiwa mbali)."""
    start = now - timedelta(days=days)
    made = {r['worker']: r for r in (Kazi.objects.filter(created_at__gte=start).exclude(draft='')
                                     .values('worker').annotate(n=Count('pk'), avg=Avg('ubora')))}
    edited = dict(Somo.objects.filter(created_at__gte=start)
                  .values_list('worker').annotate(n=Count('pk')))
    decided = {}
    for worker, status, created, closed in (Kazi.objects.filter(closed_at__gte=start).exclude(draft='')
                                            .values_list('worker', 'status', 'created_at', 'closed_at')):
        decided.setdefault(worker, []).append((status, created, closed))
    rows = []
    for slug in ORDER:
        mine = decided.get(slug, [])
        sent = sum(1 for st, _, _ in mine if st in (Kazi.SENT, Kazi.DONE))
        dismissed = sum(1 for st, _, _ in mine if st == Kazi.DISMISSED)
        hours = [(c2 - c1).total_seconds() / 3600 for _, c1, c2 in mine if c1 and c2]
        avg = made.get(slug, {}).get('avg')
        n_edited = edited.get(slug, 0)
        rows.append({
            'slug': slug, 'name': member(slug)['name'],
            'rasimu': made.get(slug, {}).get('n', 0),
            'zimekubaliwa': max(sent - n_edited, 0),
            'zimerekebishwa': min(n_edited, sent) if sent else n_edited,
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
