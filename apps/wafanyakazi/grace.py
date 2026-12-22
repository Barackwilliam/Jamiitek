"""
Grace — Afisa masoko.

Kila siku (baada ya saa 1 asubuhi) anaandaa post MOJA ya mitandao ya kijamii
(Facebook, Instagram, LinkedIn, WhatsApp Status). Chanzo kinazunguka:

    makala mpya ya blog  →  template ya marketplace  →  huduma / JamiiBot

Post inaingia kwenye ripoti ya asubuhi ya William na "Mezani kwako". Facebook
ikiwa imeunganishwa (apps/wafanyakazi/facebook.py), ukiikubali inachapishwa
kwenye ukurasa wa JamiiTek moja kwa moja; bila hivyo unaichapisha mwenyewe na
kubonyeza "Nimeifanya".

Pia anasoma comments mpya za ukurasa wa Facebook na kuandaa rasimu ya jibu kwa
kila moja; jibu linawekwa tu baada ya wewe kulikubali.

Kila makala mpya ya blog (si habari za teknolojia) inapata pia KIONJO chake
(`_vionjo`): post fupi inayosimulia mwanzo wa kisa na kusimama kwenye swali,
kisha "Soma makala kamili". Ukiikubali inaenda Facebook (kadi ya link) na
Instagram (picha ya jalada la makala, bila link) — maneno ya William, 16 Des 2026.

Mara moja kwa wiki pia anafanya ukaguzi wa SEO kutoka Google Search Console
(apps/wafanyakazi/seo.py) na kuandaa vichwa vipya vya kurasa zinazopoteza mibofyo.
"""
from datetime import date, timedelta

import html as html_lib
import re

from . import ai
from .board import found, site
from .facebook import CTA_LINK_MARK
from .models import Kazi
from .team import member

SLUG = 'grace'
START_HOUR = 7
STALE_DAYS = 2


def _used(ref):
    return Kazi.objects.filter(worker=SLUG, ref=ref).exists()


def _blog(now):
    from apps.models import BlogPost

    for post in (BlogPost.objects.filter(status='published', published_at__gte=now - timedelta(days=4))
                 .order_by('-published_at')[:10]):
        ref = f'blog:{post.pk}'
        if _gets_teaser(post):
            continue     # makala hii ina kionjo chake (_vionjo)
        if not _used(ref):
            facts = f"Makala ya blog ya JamiiTek yenye kichwa \"{post.title}\". Inahusu: {post.excerpt}"
            fallback = (f"📖 {post.title}\n\n"
                        "Tumeandika makala mpya kwenye blog ya JamiiTek, kwa ajili ya "
                        "wafanyabiashara na wapenzi wa teknolojia Tanzania.\n\n"
                        "#JamiiTek #Teknolojia #Tanzania")
            return ref, f'Makala: {post.title}', facts, site(f'/blog/{post.slug}/'), 'elimu', fallback
    return None


def _short(text, limit=180):
    """Sentensi ya kwanza (au herufi `limit` za mwanzo) — kwa post isiyo na AI."""
    text = ' '.join((text or '').split())
    first = re.split(r'(?<=[.!?])\s', text, maxsplit=1)[0]
    return first if len(first) <= limit else first[:limit].rsplit(' ', 1)[0] + '…'


def _template(day):
    from apps.models import WebsiteTemplate

    items = list(WebsiteTemplate.objects.filter(is_active=True).order_by('order', 'pk'))
    if not items:
        return None
    t = items[day % len(items)]
    try:
        link = site(t.get_absolute_url())
    except Exception:
        link = site('/templates/')
    price = (f"Bei: TSh {t.price:,} (mara moja), unaijaribu bure kwanza." if t.for_sale
             else "Ni ya bure — unaijenga na kuiweka hewani bure.")
    facts = (f"Template ya tovuti '{t.name}' ({t.get_category_display()}) kwenye marketplace ya "
             f"JamiiTek. {t.description} {price}")
    fallback = (f"🌐 {t.name}: template ya tovuti kwa {t.get_category_display()}\n\n"
                + (f"{_short(t.description)}\n\n" if t.description else '')
                + (f"✅ Unaijaribu bure kwanza\n✅ Bei: TSh {t.price:,}, unalipa mara moja" if t.for_sale
                   else "✅ Ni ya bure\n✅ Unaijenga na kuiweka hewani mwenyewe")
                + "\n\n#JamiiTek #Website #Biashara #Tanzania")
    return f'template:{t.pk}:{day}', f'Template: {t.name}', facts, link, 'kuuza', fallback


SERVICES = (
    ('jamiibot', 'JamiiBot',
     'JamiiBot — chatbot ya AI inayojibu wateja kwenye WhatsApp ya biashara yako saa 24, kwa '
     'Kiswahili na Kiingereza, inajua huduma na bei zako na inakuunganisha na mteja anapohitaji binadamu.',
     '/bot/',
     "🤖 Wateja wako wanaandika WhatsApp hata saa 5 usiku.\n\n"
     "JamiiBot inawajibu papo hapo, kwa Kiswahili na Kiingereza, ikijua huduma na bei zako.\n\n"
     "✅ Inajibu saa 24, siku 7\n✅ Inakuita pale mteja anapohitaji binadamu\n\n"
     "#JamiiBot #JamiiTek #WhatsApp #Biashara #Tanzania"),
    ('builder', 'Web builder',
     'JamiiTek web builder — tengeneza tovuti ya biashara yako mwenyewe kwa dakika chache, kwa '
     'msaada wa AI, bila kujua code. Unaweza kuunganisha domain yako.',
     '/get-started/',
     "🌐 Tovuti ya biashara yako, tayari kwa dakika chache.\n\n"
     "Ukiwa na JamiiTek web builder, AI inakusaidia kuijenga bila kujua code.\n\n"
     "✅ Unaanza mwenyewe leo\n✅ Unaunganisha domain yako\n\n"
     "#JamiiTek #Website #Biashara #Tanzania"),
    ('services', 'Huduma za JamiiTek',
     'JamiiTek inatengeneza tovuti za kitaalamu, mifumo, hosting, domain na email za biashara — '
     'Dar es Salaam, kwa wateja wa Tanzania nzima.',
     '/service/',
     "💼 Biashara yako inastahili kuonekana kitaalamu mtandaoni.\n\n"
     "JamiiTek inatengeneza tovuti, mifumo, hosting, domain na email za biashara, "
     "kutoka Dar es Salaam kwa Tanzania nzima.\n\n"
     "✅ Tovuti na mifumo ya kitaalamu\n✅ Hosting, domain na email mahali pamoja\n\n"
     "#JamiiTek #Website #Biashara #Tanzania"),
)


def _service(day):
    slug, label, facts, path, fallback = SERVICES[day % len(SERVICES)]
    return f'service:{slug}:{day}', label, facts, site(path), 'kuuza', fallback


WHATSAPP = 'https://wa.me/255750910158'

# Pembe ya post inazunguka kila siku ili ujumbe usijirudie: kila pembe ni
# sababu tofauti ya mteja kuchukua hatua leo.
ANGLES = (
    ('tatizo', 'Anza na TATIZO halisi la mfanyabiashara wa Tanzania (mfano: wateja wanakutafuta '
               'Google hawakupati, unajibu WhatsApp usiku kucha), kisha onyesha jinsi hiki kinavyolitatua.'),
    ('faida', 'Anza na MATOKEO ambayo mteja atapata (wateja zaidi, muda unaookolewa, kuaminika zaidi) — '
              'si orodha ya vipengele.'),
    ('swali', 'Anza kwa SWALI fupi linalomgusa msomaji moja kwa moja, kisha jibu kwa sentensi 2–3.'),
    ('hatua', 'Onyesha jinsi ilivyo RAHISI kuanza: hatua 3 fupi zenye namba (1️⃣ 2️⃣ 3️⃣).'),
    ('dhana', 'Anza kwa kuvunja DHANA potofu inayozuia watu (mfano: "website ni ghali", '
              '"chatbot ni kwa makampuni makubwa tu") — bila kubuni bei.'),
)


def _recent_openers(limit=6):
    """Mistari ya kwanza ya post za karibuni — Grace asirudie mwanzo uleule."""
    drafts = (Kazi.objects.filter(worker=SLUG, channel='social').exclude(draft='')
              .order_by('-created_at').values_list('draft', flat=True)[:limit])
    return [d.strip().splitlines()[0][:90] for d in drafts if d.strip()]


# Si kila post inamwambia mtu atuandikie WhatsApp (maneno ya William, 15 Des 2026):
# makala za blog zinamaliza kwa kumwelekeza msomaji kwenye makala, na post za
# kuuza zinatumia WhatsApp kwenye pembe za kuuza tu.
ENDINGS = {
    'whatsapp': '📲 Tuandikie WhatsApp: 0750 910 158',
    'makala': f'{CTA_LINK_MARK} Soma makala kamili kwenye link hapa chini',
    'link': f'{CTA_LINK_MARK} Soma zaidi kwenye link hapa chini',
    'swali': '💬 Tuambie jibu lako kwenye comments',
}


def ending(kind, angle):
    """Mwisho wa post: makala → link; post ya kuuza → WhatsApp, swali au link kufuatana na pembe."""
    if kind == 'elimu':
        return 'makala'
    return {'swali': 'swali', 'dhana': 'link'}.get(angle, 'whatsapp')


def _tidy(text, cta):
    """
    Panga post: maandishi, kisha mwisho (cta), kisha hashtags. Link na namba
    zilizoandikwa na AI zinaondolewa — mwisho na link vinawekwa na mfumo.
    """
    head, sep, tail = text.partition('———')
    body, tags = [], []
    for line in head.strip().splitlines():
        bare = line.strip()
        if 'http' in bare or 'wa.me' in bare or '0750' in bare or '255750' in bare:
            continue
        if bare.startswith('#'):
            tags.extend(w for w in bare.split() if w.startswith('#'))
        else:
            body.append(line.rstrip())
    body = re.sub(r'\n{3,}', '\n\n', '\n'.join(body)).strip()
    tags = list(dict.fromkeys(tags))[:5] or ['#JamiiTek', '#Tanzania']
    out = f"{body}\n\n{cta}\n\n{' '.join(tags)}"
    if sep:
        out += f"\n\n———\n{tail.strip()}"
    return out


def _caption(facts, link, day=0, kind='kuuza', fallback=''):
    who = member(SLUG)
    angle, how = ANGLES[day % len(ANGLES)]
    end = ending(kind, angle)
    recent = _recent_openers()
    avoid = ('\nPost za karibuni zilianza hivi — USIRUDIE mwanzo wala muundo huu:\n'
             + '\n'.join(f'- {r}' for r in recent)) if recent else ''
    if kind == 'elimu':
        how = ('Post hii inaelimisha: eleza kwa ufupi msomaji atajifunza nini kwenye makala na kwa nini '
               'ni muhimu kwake. Usiuze huduma.')
    question = '\n• Maliza maandishi kwa swali moja fupi kwa wasomaji.' if end == 'swali' else ''
    text = ai.write(
        ai.persona(who['name'], who['role']),
        f"UKWELI (tumia huu tu — usibuni bei, takwimu wala ahadi):\n{facts}\n\n"
        f"Andika post ya leo kwa Kiswahili fasaha. Kama ukweli uko kwa Kiingereza, uandike upya "
        f"kwa Kiswahili — usinakili Kiingereza. Pembe: {how}{avoid}\n\n"
        "Muundo wa Facebook/Instagram:\n"
        "• Mstari wa kwanza: sentensi moja fupi yenye nguvu, na emoji moja mwanzoni.\n"
        "• Kisha sentensi 2–3 fupi; ikifaa orodha ya ✅ ya mambo 2–3.\n"
        "• Usiandike 'Makala mpya ya blog', 'Muhtasari' wala vichwa vya aina hiyo.\n"
        "• Usiweke link, namba ya simu wala wito wa kutuandikia — mwisho wa post unaongezwa na mfumo."
        f"{question}\n"
        "• Mstari wa mwisho: hashtags 3–5 tu (mfano #JamiiTek #Tanzania #Biashara).\n"
        "Kisha mstari wenye '———' peke yake, halafu 'LinkedIn:' na toleo fupi la kitaalamu "
        "(sentensi 2–3, bila emoji nyingi, hashtags 2–3, bila link).",
        max_tokens=480, temperature=0.8)
    if not text:
        text = fallback or f"{_short(facts)}\n\n#JamiiTek #Tanzania #Biashara"
        if end == 'swali':   # post ya akiba haina swali la kujibu
            end = 'link'
    return f"{_tidy(text, ENDINGS[end])}\n\n🔗 {link}"


def run(now):
    from . import maelezo, seo
    result = _post(now)
    try:
        result['vionjo'] = _vionjo(now)
    except Exception as exc:
        result['vionjo'] = f'kosa: {type(exc).__name__}'
    try:
        result['comments'] = _comments(now)
    except Exception as exc:
        result['comments'] = f'kosa: {type(exc).__name__}'
    result.update(seo.run(now))      # ukaguzi wa SEO wa kila wiki (Search Console)
    try:
        result.update(maelezo.run(now))   # maelezo ya kipekee ya templates (rasimu 2 kwa siku)
    except Exception as exc:
        result['maelezo'] = f'kosa: {type(exc).__name__}'
    return result


def _post(now):
    # Post za zamani ambazo hazikuchapishwa zinaondoka zenyewe (si rasimu za SEO —
    # hizo zinasubiri uamuzi wako hata wiki nzima)
    old = Kazi.objects.filter(worker=SLUG, status__in=Kazi.LIVE, channel='social',
                              created_at__lt=now - timedelta(days=STALE_DAYS))
    expired = 0
    for kazi in old:
        kazi.close(Kazi.DISMISSED, 'Muda wa post hii umepita.')
        expired += 1

    if now.hour < START_HOUR:
        return {'post': 'bado mapema', 'expired': expired}
    key = f'grace:post:{now.date().isoformat()}'
    if Kazi.objects.filter(key=key).exists():
        return {'post': 'tayari ipo', 'expired': expired}

    day = now.date().toordinal()
    order = {0: (_blog, _template, _service), 1: (_template, _blog, _service),
             2: (_service, _blog, _template)}[day % 3]
    pick = None
    for source in order:
        pick = source(now) if source is _blog else source(day)
        if pick:
            break
    if not pick:
        return {'post': 'hakuna chanzo', 'expired': expired}

    ref, label, facts, link, kind, fallback = pick
    found(SLUG, key, f'Post ya leo: {label}',
          draft=lambda: _caption(facts, link, day, kind, fallback),
          ref=ref, priority=2, detail=facts[:600], link=link, channel='social')
    return {'post': label, 'expired': expired}


# ── Vionjo vya makala ──────────────────────────────────────────────────────────
# Makala zilizochapishwa kuanzia tarehe hii zinapata kionjo chake. Makala mbili za
# kwanza (WhatsApp na iPhone, 16 Des 2026) vionjo vyake vilichapishwa Facebook kwa
# mkono siku hiyo, kwa hiyo hazipati kionjo kingine wala post ya kila siku.
VIONJO_FROM = date(2026, 12, 16)
SHARED_BY_HAND = {'whatsapp-imedukuliwa-jinsi-ya-kuirudisha',
                  'jinsi-ilivyokuwa-baada-ya-kupoteza-iphone-yangu',
                  'pin-pattern-au-password-ipi-salama-zaidi'}
VIONJO_LOOKBACK_DAYS = 4
VIONJO_PER_RUN = 2
BODY_FOR_AI = 3500


def _gets_teaser(post):
    """Makala za jamii/elimu (si habari za teknolojia) zilizochapishwa tangu VIONJO_FROM."""
    if post.is_news or not post.published_at:
        return False
    from django.utils import timezone
    return timezone.localtime(post.published_at).date() >= VIONJO_FROM


def _plain(html, limit=BODY_FOR_AI):
    """Maandishi ya makala bila HTML — AI inasoma kisa chenyewe, si muhtasari tu."""
    text = re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', html or '', flags=re.S | re.I)
    text = re.sub(r'<br\s*/?>|</p>|</h[1-6]>|</li>', '\n', text, flags=re.I)
    text = re.sub(r'<[^>]+>', ' ', text)
    text = html_lib.unescape(text).replace('\xa0', ' ')
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\n\s*\n+', '\n', text).strip()
    return text[:limit]


def _teaser_fallback(post):
    """Kionjo kisicho na AI: muhtasari wa makala, na swali la kumvuta msomaji."""
    hook = _short(post.excerpt or _plain(post.body, 400), 220)
    return (f"📖 {post.title}\n\n{hook}\n\n"
            "Je, ungejua cha kufanya ingekuwa wewe?\n\n"
            "#JamiiTek #Tanzania #Teknolojia")


def _teaser(post, link):
    """
    Kionjo cha makala: mwanzo wa kisa (watu, mahali, wakati, hatari), kisha
    kusimama kwenye swali kabla ya suluhisho. Hakuna hatua wala jibu — hizo
    ziko kwenye makala. Mwisho ni "Soma makala kamili" na link (bila WhatsApp).
    """
    who = member(SLUG)
    text = ai.write(
        ai.persona(who['name'], who['role']),
        f"MAKALA (tumia ukweli wa humu tu — usibuni majina, namba, bei wala matukio):\n"
        f"Kichwa: {post.title}\nMuhtasari: {post.excerpt}\n\n{_plain(post.body)}\n\n"
        "Andika KIONJO cha makala hii kwa Facebook na Instagram, kwa Kiswahili fasaha.\n"
        "Lengo: msomaji ahisi kisa kinamhusu na atake kujua kilichoendelea, kisha abonyeze kusoma.\n"
        "• Mstari wa kwanza: wakati wenye mvutano kutoka kwenye kisa (ujumbe, sauti, tukio), "
        "na emoji moja mwanzoni.\n"
        "• Kisha sentensi 2–4 fupi: nani, wapi, nini kilikuwa hatarini — kama kilivyo kwenye makala.\n"
        "• Simama kabla ya suluhisho: usitoe hatua, ushauri wala jibu. Maliza maandishi kwa swali "
        "moja linalomgusa msomaji mwenyewe.\n"
        "• Kama makala inasema kisa ni cha mfano, sema hivyo kwa sentensi moja fupi.\n"
        "• Usiweke link, namba ya simu wala wito wa kutuandikia — mwisho unaongezwa na mfumo.\n"
        "• Mstari wa mwisho: hashtags 3–5 tu (mfano #JamiiTek #Tanzania).\n"
        "Usiandike LinkedIn wala '———'.",
        max_tokens=420, temperature=0.8)
    text = text.split('———')[0] if text else _teaser_fallback(post)
    return f"{_tidy(text, ENDINGS['makala'])}\n\n🔗 {link}"


def _vionjo(now):
    """Kionjo kimoja kwa kila makala mpya ya jamii/elimu — kinasubiri ukikubali."""
    from apps.models import BlogPost

    made = 0
    recent = (BlogPost.objects.filter(status='published', is_news=False,
                                      published_at__gte=now - timedelta(days=VIONJO_LOOKBACK_DAYS))
              .order_by('published_at'))
    for post in recent:
        if made >= VIONJO_PER_RUN:
            break
        if not _gets_teaser(post) or post.slug in SHARED_BY_HAND:
            continue
        key = f'grace:kionjo:{post.pk}'
        if Kazi.objects.filter(key=key).exists():
            continue
        link = site(f'/blog/{post.slug}/')
        found(SLUG, key, f'Kionjo cha makala: {post.title}'[:200],
              draft=lambda p=post, l=link: _teaser(p, l),
              ref=f'blog:{post.pk}', priority=2, channel='social', link=link,
              detail=(f'Kionjo cha makala "{post.title}" kwa Facebook na Instagram. '
                      'Ukikubali, Facebook inaonyesha kadi ya makala, na Instagram inapata '
                      'jalada la makala kama picha (kama hukuweka picha yako).')[:600])
        made += 1
    return made


COMMENT_LOOKBACK = timedelta(days=3)
COMMENTS_PER_RUN = 5


def _comment_reply(comment):
    who = member(SLUG)
    text = ai.write(
        ai.persona(who['name'], who['role']),
        "Mtu ame-comment kwenye post ya ukurasa wa Facebook wa JamiiTek.\n"
        f"Post: {comment['post_message'] or '(picha au video)'}\n"
        f"Comment ya {comment['name'] or 'mteja'}: {comment['message']}\n\n"
        "Andika jibu fupi la heshima kwa lugha aliyoandika (kawaida Kiswahili), sentensi 1-3. "
        "Usibuni bei, takwimu wala ahadi. Akiuliza bei au huduma, mkaribishe WhatsApp "
        "0750 910 158. Emoji moja kwa juu kabisa.",
        max_tokens=160, temperature=0.5)
    if not text:
        text = 'Asante sana! Tuandikie WhatsApp 0750 910 158 tukusaidie zaidi.'
    return text.strip()


def _comments(now):
    from . import facebook

    if not facebook.is_configured():
        return 'facebook haijaunganishwa'
    made = 0
    for comment in facebook.new_comments(now - COMMENT_LOOKBACK):
        key = f"grace:fbc:{comment['id']}"[:120]
        if Kazi.objects.filter(key=key).exists():
            continue
        if made >= COMMENTS_PER_RUN:
            break
        found(SLUG, key, f"Comment ya {comment['name'] or 'mtu'} Facebook",
              draft=lambda c=comment: _comment_reply(c),
              ref=f"fbc:{comment['id']}"[:60], priority=2, channel='fbcomment',
              recipient_name=comment['name'][:160],
              detail=f"{comment['message']}\n\nKwenye post: {comment['post_message']}"[:600],
              link=f"https://www.facebook.com/{comment['id']}")
        made += 1
    return made
