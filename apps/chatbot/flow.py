"""
Mtiririko wa mazungumzo: bot inazungumza kama mhudumu mzuri wa wateja.

Zamani: salamu (yenye swali) ikifuatiwa mara moja na "nikuite nani?" —
mgeni aliulizwa maswali mawili kabla hajajibu, na jina lilikuwa "lango"
la kupita kabla ya kusaidiwa.

Sasa:
1. Ujumbe wa kwanza ni salamu ya mmiliki peke yake (swali moja tu).
2. AI inajibu kwanza alichouliza mgeni. Jina linaulizwa MARA MOJA, kwa
   upole, wakati unaofaa (si kwenye jibu la swali lake la kwanza, na si
   kwenye ujumbe wenye swali jingine). Akiruka, haulizwi tena.
3. Jina au namba alizotoa (wakati wowote: "naitwa Asha", "0712 345 678")
   zinakumbukwa, na hazitaulizwa tena.
4. AI inaambiwa inachojua kuhusu mgeni huyu kila jibu (kupitia
   `context_text`), ili ielewe anachotaka na imwongoze hatua inayofuata.

Mipangilio ya mmiliki `collect_name` / `collect_phone` bado inaamua kama
jina/namba vinaombwa kabisa.
"""
import re

# "Naitwa Asha", "jina langu ni Asha Juma, nataka website", "my name is John"
_INTRO = re.compile(
    r"(?:\bnaitwa|\bjina\s+langu\s+ni|\bjina\s+langu\s+ni\s+mimi|\bmy\s+name\s+is|\bi\s+am\s+called|\bcall\s+me)"
    r"\s+([^\W\d_][\w'’-]*(?:\s+[^\W\d_][\w'’-]*)?)",
    re.IGNORECASE)

# Maneno yanayoweza kufuata jina kwenye sentensi moja ("naitwa Asha na nataka...")
_AFTER_NAME = {'na', 'nataka', 'nahitaji', 'ninataka', 'ninahitaji', 'naomba', 'kutoka', 'wa', 'ni',
               'and', 'from', 'i', 'want', 'need', 'kwa', 'hapa', 'ninapatikana', 'napatikana'}

# Namba ya simu: tarakimu 9–13 (0712 345 678, +255 712 345 678, 255712345678)
_PHONE = re.compile(r"(?<!\d)(\+?\d[\d\s-]{7,16}\d)(?!\d)")

# Jibu la bot linauliza jina / namba?
ASKS_NAME = re.compile(r"jina\s+lako|nikuite\s+nani|jina\s+gani|your\s+name|may\s+i\s+have\s+your\s+name",
                       re.IGNORECASE)
ASKS_PHONE = re.compile(r"namba\s+(?:yako\s+)?ya\s+simu|namba\s+yako|phone\s+number|your\s+number",
                        re.IGNORECASE)


def _meta(conv):
    meta = conv.metadata if isinstance(conv.metadata, dict) else {}
    return meta


def _clean_name(raw):
    words = []
    for w in (raw or '').split():
        lw = w.lower().strip(".,!?;:'’-")
        if not lw or lw in _AFTER_NAME:
            break
        words.append(w.strip(".,!?;:"))
    name = ' '.join(words[:2]).strip()
    if not name or len(name) > 40:
        return ''
    return ' '.join(p[:1].upper() + p[1:] for p in name.split())


def phone_in(text):
    """Namba ya simu iliyo ndani ya ujumbe, au '' (tarakimu 9–13)."""
    for m in _PHONE.finditer(text or ''):
        digits = re.sub(r'\D', '', m.group(1))
        if 9 <= len(digits) <= 13:
            return m.group(1).strip()
    return ''


def name_in(text, asked=False):
    """Jina ambalo mgeni amejitambulisha nalo, au ''.

    `asked`: bot ilimuuliza jina kwenye ujumbe uliopita, kwa hiyo jibu fupi
    kama "Asha" linakubalika. Vinginevyo tunakubali tu kujitambulisha wazi
    ("naitwa Asha") — "Mambo" au "Nataka website" si jina.
    """
    m = _INTRO.search(text or '')
    if m:
        name = _clean_name(m.group(1))
        if name:
            return name
    if asked:
        from .views import _extract_name
        name = _extract_name(text)
        if name:
            return _clean_name(name) or name
    return ''


def learn(bot, conv, text):
    """Kabla ya AI kujibu: kumbuka jina/namba ambayo mgeni ametoa sasa hivi."""
    meta = _meta(conv)
    fields = set()
    meta.pop('name_just_given', None)

    if not conv.customer_name:
        name = name_in(text, asked=bool(meta.get('name_asked')) and not meta.get('name_answered'))
        if meta.get('name_asked'):
            meta['name_answered'] = True    # jibu lake la swali la jina limepita (jina au la)
        if name:
            conv.customer_name = name
            meta['name_just_given'] = True
            fields.add('customer_name')

    if not meta.get('phone_collected'):
        phone = phone_in(text)
        if phone:
            meta['provided_phone'] = re.sub(r'[^\d+]', '', phone)
            meta['phone_collected'] = True

    conv.metadata = meta
    fields.add('metadata')
    conv.save(update_fields=sorted(fields))


def after_reply(conv, reply):
    """Baada ya jibu la AI: kumbuka kama imeshauliza jina/namba (ili isiulize tena)."""
    meta = _meta(conv)
    changed = False
    if not conv.customer_name and not meta.get('name_asked') and ASKS_NAME.search(reply or ''):
        meta['name_asked'] = True
        changed = True
    if not meta.get('phone_collected') and not meta.get('phone_asked') and ASKS_PHONE.search(reply or ''):
        meta['phone_asked'] = True
        changed = True
    if changed:
        conv.metadata = meta
        conv.save(update_fields=['metadata'])


def context_text(bot, conv):
    """Maelekezo ya mtiririko kwa AI, kulingana na tunachojua kuhusu mgeni huyu."""
    meta = _meta(conv)
    # Swali lake la kwanza la kweli? (salamu tupu kama "Habari" hazihesabiwi;
    # ujumbe wa sasa umeshahifadhiwa kabla ya AI kuitwa)
    from .views import _is_bare_greeting
    asked = [t for t in conv.messages.filter(role='user').values_list('content', flat=True)[:20]
             if not _is_bare_greeting(t)]
    first_turn = len(asked) <= 1
    name = (conv.customer_name or '').strip()

    lines = ['MGENI HUYU NA MTIRIRIKO WA MAZUNGUMZO (kutoka mfumo):']

    # Jina
    if name and meta.get('name_just_given'):
        lines.append(f'- Amejitambulisha sasa hivi kama "{name}". Mshukuru kwa jina lake kwa ufupi '
                     '(mf. "Asante, ' + name + '!"), kisha endelea pale mlipoachia. Usiulize jina tena.')
    elif name:
        lines.append(f'- Jina lake: {name}. Litumie mara chache tu (si kila ujumbe). Usiulize jina tena.')
    elif bot.collect_name and meta.get('name_asked'):
        lines.append('- Umeshamuuliza jina lake. USIULIZE tena — endelea kumsaidia bila jina.')
    elif bot.collect_name and first_turn:
        lines.append('- Bado hujui jina lake, lakini huu ni ujumbe wake wa kwanza: USIULIZE jina sasa. '
                     'Mjibu kwanza alichouliza.')
    elif bot.collect_name:
        lines.append('- Bado hujui jina lake. Unaweza kumuuliza jina MARA MOJA tu, kwa upole '
                     '(mf. "Naomba nikufahamu, jina lako nani?"), lakini tu kwenye ujumbe ambao '
                     'hauna swali jingine, na baada ya kumjibu alichouliza. Kama una swali jingine '
                     'muhimu zaidi sasa, acha jina kwa sasa.')

    # Namba ya simu
    if meta.get('phone_collected'):
        lines.append('- Ameshatoa namba yake ya simu. Usimwombe tena.')
    elif bot.collect_phone and meta.get('phone_asked'):
        lines.append('- Umeshamwomba namba ya simu. Usiombe tena; akiitoa mwenyewe, sawa.')
    elif bot.collect_phone and not first_turn:
        lines.append('- Akionyesha nia ya kununua, kuagiza au kupata bei kamili, mwombe namba yake ya '
                     'simu MARA MOJA ili timu imfuatilie — kwenye ujumbe usio na swali jingine.')

    lines += [
        '- Swali MOJA tu kwa kila ujumbe. Kama tayari umeuliza swali, usiongeze jingine.',
        '- Usimuulize kitu ambacho ameshakisema (jina, anachotaka, namba, mahali).',
        '- Elewa anachotaka kutokana na maneno yake (huduma au bidhaa ipi), mjibu hilo moja kwa moja, '
        'kisha mwonyeshe hatua moja inayofuata.',
    ]
    return '\n'.join(lines)
