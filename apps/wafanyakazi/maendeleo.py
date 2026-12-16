"""
Miradi ya wateja: ripoti ya maendeleo kila Ijumaa, makabidhiano na kesi za mafanikio.

Mradi (model `Mradi`) unaundwa wenyewe proposal ikikubaliwa na mteja, au
unauongeza kwenye admin (Wafanyakazi → Miradi). Unasasisha mambo matatu tu:
asilimia, kilichofanyika na kinachofuata.

  • Kila Ijumaa (kuanzia saa 3 asubuhi):
      – mradi uliosasishwa ndani ya siku 7 → Ibrahimu anaandaa ripoti fupi ya
        maendeleo kwa mteja (inasubiri idhini yako)
      – mradi usiosasishwa → William anakukumbusha kuusasisha (dakika 1);
        hakuna ripoti inayoandikwa kutoka kwa taarifa za zamani
  • Ukiweka hali "Imekabidhiwa":
      – William: orodha ya makabidhiano (domain, SSL, Search Console, backup,
        mafunzo, nywila)
      – Ibrahimu: ujumbe wa shukrani + ombi la review ya Google + ruhusa ya
        kuonyesha kazi kwenye portfolio
      – Grace: kesi ya mafanikio (ukurasa wa portfolio + post 3)
"""
import logging
from datetime import timedelta
from urllib.parse import urlencode

from . import ai, ukweli
from .board import found, site
from .models import Alama, Mradi
from .team import member, signature

logger = logging.getLogger(__name__)

FRIDAY = 4
FRIDAY_HOUR = 9
STALE = timedelta(days=7)


def sync_from_proposals():
    """Proposal iliyokubaliwa → mradi mpya (mara moja tu)."""
    from apps.models import Proposal
    made = 0
    for p in Proposal.objects.filter(status='accepted', mradi__isnull=True)[:20]:
        Mradi.objects.create(
            jina=(p.project_name or p.title or 'Mradi')[:200],
            mteja=(p.client_name or p.client_company or 'Mteja')[:160],
            simu=(p.client_phone or '')[:40], email=p.client_email or '', proposal=p)
        made += 1
    return made


def _facts(m):
    lines = [f"Mradi: {m.jina}" + (f" ({m.aina})" if m.aina else ''),
             f"Mteja: {m.mteja}",
             f"Maendeleo: asilimia {m.asilimia}"]
    if m.kilichofanyika:
        lines.append(f"Kilichofanyika: {m.kilichofanyika}")
    if m.kinachofuata:
        lines.append(f"Kinachofuata: {m.kinachofuata}")
    if m.deadline:
        lines.append(f"Tarehe ya kukabidhi: {m.deadline:%d/%m/%Y}")
    if m.live_url:
        lines.append(f"Link: {m.live_url}")
    return '\n'.join(lines)


def _update_draft(m):
    lang = 'en' if m.email and not m.simu else 'sw'
    who = member('ibrahimu')
    body = ai.write(
        ai.persona(who['name'], who['role'], lang=lang),
        f"{_facts(m)}\n\nAndika ripoti fupi ya maendeleo ya wiki hii kwa mteja "
        f"({'email' if lang == 'en' else 'WhatsApp'}): salamu kwa jina, asilimia ya maendeleo, "
        "mambo yaliyofanyika (vitone 2-4), hatua inayofuata, na kama tarehe ya kukabidhi ipo "
        "itaje. Tumia taarifa hizi tu; usiongeze kitu.",
        max_tokens=380, temperature=0.3)
    if not body:
        if lang == 'en':
            body = (f"Hello {m.mteja},\n\nHere is this week's progress on {m.jina}: {m.asilimia}% complete."
                    + (f"\n\nDone this week:\n{m.kilichofanyika}" if m.kilichofanyika else '')
                    + (f"\n\nNext: {m.kinachofuata}" if m.kinachofuata else ''))
        else:
            body = (f"Habari {m.mteja}, haya ni maendeleo ya wiki hii ya {m.jina}: "
                    f"tumefika asilimia {m.asilimia}."
                    + (f"\n\nTulichofanya:\n{m.kilichofanyika}" if m.kilichofanyika else '')
                    + (f"\n\nKinachofuata: {m.kinachofuata}" if m.kinachofuata else ''))
    closing = f"\n\nThank you,\n{signature('ibrahimu', 'en')}" if lang == 'en' else \
        f"\n\n— {signature('ibrahimu').splitlines()[0]}, JamiiTek"
    text = body + closing
    if lang == 'en':
        return f"Weekly progress: {m.jina}", text
    return text


def weekly(now):
    if now.weekday() != FRIDAY or now.hour < FRIDAY_HOUR:
        return 0
    y, w, _ = now.isocalendar()
    week = f'{y}w{w}'
    count = 0
    for m in Mradi.objects.filter(status=Mradi.ACTIVE):
        admin = site(f'/admin/wafanyakazi/mradi/{m.pk}/change/')
        if now - m.updated_at > STALE:
            _, made = found('william', f'wm:mradi:{m.pk}:{week}',
                            f'Sasisha maendeleo ya {m.jina} ili mteja apate ripoti ya Ijumaa',
                            priority=2, link=admin,
                            detail='Jaza asilimia, kilichofanyika na kinachofuata (dakika 1). '
                                   'Ripoti haiandikwi kutoka kwa taarifa za zaidi ya siku 7.')
        else:
            channel = 'whatsapp' if m.simu else 'email' if m.email else 'none'
            if channel == 'none':
                continue
            _, made = found('ibrahimu', f'ibra:maendeleo:{m.pk}:{week}',
                            f'Ripoti ya maendeleo ya Ijumaa: {m.jina}',
                            draft=lambda m=m: _update_draft(m), priority=2, link=admin,
                            detail=_facts(m), channel=channel, recipient_name=m.mteja[:160],
                            recipient_phone=m.simu, recipient_email=m.email)
        count += made
    return count


HANDOVER = (
    "Orodha ya makabidhiano:\n"
    "☐ Domain na DNS ziko kwa jina la mteja (au zimeandikwa kwenye renewals)\n"
    "☐ SSL (https) inafanya kazi\n"
    "☐ Google Search Console + sitemap zimewekwa\n"
    "☐ Backup ya kwanza imechukuliwa\n"
    "☐ Mteja amefundishwa kutumia admin (video fupi au kikao)\n"
    "☐ Nywila zimekabidhiwa kwa njia salama na zimebadilishwa\n"
    "☐ Invoice ya mwisho imelipwa"
)


def _review_draft(m):
    review, feedback = ukweli.get('review'), ukweli.get('feedback')
    if m.email and not m.simu:
        text = (f"Hello {m.mteja},\n\nThank you for choosing JamiiTek for {m.jina}. It was a pleasure "
                "working with you.\n\nIf you are happy with the work, a short Google review would help "
                f"us a lot: {review}\n\nWe would also love to show this project in our portfolio. "
                "Would that be okay with you?\n\n"
                f"Thank you,\n{signature('ibrahimu', 'en')}")
        return f"Thank you: {m.jina}", text
    return (f"Habari {m.mteja}, asante sana kwa kuchagua JamiiTek kwa {m.jina}. Ilikuwa furaha "
            "kufanya kazi pamoja.\n\nKama umeridhika na kazi, review fupi ya Google itatusaidia sana: "
            f"{review}\n\nMaoni yako pia yanakaribishwa hapa: {feedback}\n\n"
            "Je, tunaweza kuonyesha mradi huu kwenye portfolio yetu?\n\n"
            f"— {signature('ibrahimu').splitlines()[0]}, JamiiTek")


def _case_study(m):
    who = member('grace')
    text = ai.write(
        ai.persona(who['name'], who['role']),
        f"{_facts(m)}\n\nAndika kesi ya mafanikio ya mradi huu kwa portfolio ya JamiiTek:\n"
        "1. Kichwa kifupi\n2. Muhtasari wa sentensi moja (si zaidi ya herufi 190)\n"
        "3. Changamoto, Suluhisho, Matokeo (sentensi 1-2 kila moja)\n"
        "4. Mawazo 3 ya post fupi za mitandao kuhusu mradi huu.\n"
        "Tumia taarifa hizi tu. Usibuni takwimu wala maneno ya mteja.",
        max_tokens=700, temperature=0.5)
    return text or (f"{m.jina}\n\nMuhtasari: {m.aina or 'Mradi'} kwa {m.mteja}, umekabidhiwa."
                    f"\n\n{_facts(m)}")


def _portfolio_link(m):
    query = urlencode({'title': m.jina[:120], 'client': m.mteja[:120],
                       'category': (m.aina or '')[:60], 'live_url': m.live_url or ''})
    return site(f'/admin/apps/portfolioitem/add/?{query}')


def handover(now):
    count = 0
    for m in Mradi.objects.filter(status=Mradi.HANDED):
        mark = f'mradi:handed:{m.pk}'
        if Alama.get(mark):
            continue
        if not m.handed_at:
            m.handed_at = now
            m.save(update_fields=['handed_at', 'updated_at'])
        admin = site(f'/admin/wafanyakazi/mradi/{m.pk}/change/')
        found('william', f'wm:makabidhiano:{m.pk}', f'Kabidhi {m.jina} kwa {m.mteja}',
              priority=1, link=admin, detail=HANDOVER)
        channel = 'whatsapp' if m.simu else 'email' if m.email else 'none'
        if channel != 'none':
            found('ibrahimu', f'ibra:review:{m.pk}', f'Shukrani na ombi la review: {m.mteja}',
                  draft=lambda m=m: _review_draft(m), priority=2, link=admin, channel=channel,
                  recipient_name=m.mteja[:160], recipient_phone=m.simu, recipient_email=m.email,
                  detail='Tuma baada ya kuona mteja ameridhika. Ukipata ruhusa yake, Grace ana kesi '
                         'ya mafanikio tayari.')
        found('grace', f'grace:kesi:{m.pk}', f'Kesi ya mafanikio: {m.jina}',
              draft=lambda m=m: _case_study(m), priority=3, link=_portfolio_link(m),
              detail='Subiri ruhusa ya mteja kwanza. Link inafungua fomu ya portfolio ikiwa '
                     'imejazwa jina, mteja na link; ongeza screenshot na muhtasari kutoka rasimu hii.')
        Alama.put(mark, now.isoformat(timespec='seconds'))
        count += 1
    return count


def run(now):
    return {'from_proposals': sync_from_proposals(), 'weekly': weekly(now),
            'handover': handover(now)}
