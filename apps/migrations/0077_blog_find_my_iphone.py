"""
Makala ya Kiswahili: "Find My iPhone ON au OFF?" (SEO), iliyoombwa na mmiliki (16 Des 2026).

Inajibu maswali ya watu waliopoteza iPhone: jinsi ya kujua kama Find My iko ON bila simu,
maana ya Offline, hatua za kwanza, IMEI bila simu, matapeli wa "kuondoa iCloud" na
kununua iPhone used. Hatua zote zimehakikiwa kwenye kurasa za Apple (support.apple.com
101593, 120837, 118258, 102648, 108037, HT201365, HT213680). Hadithi ya Neema ni mfano
na makala inasema hivyo wazi. Haipendekezi huduma yoyote ya "iCloud unlock".

Sehemu ya "Maswali yanayoulizwa mara kwa mara" (h2 + h3/p) inasomwa na apps/blog_seo.py
na kugeuzwa FAQPage schema. Picha kuu: static/images/blog/find-my-iphone-on-au-off.webp.

Haifuti wala kubadilisha makala iliyopo: slug ikiwepo tayari, inarukwa.
"""
from django.db import migrations
from django.utils import timezone

APPLE_FIND = 'https://support.apple.com/101593'
EXT = 'target="_blank" rel="noopener"'

BODY = f'''<p><em>Hadithi hii ni mfano uliotungwa kutokana na maswali halisi ambayo watu waliopoteza iPhone huuliza kila siku. Hatua zote zimehakikiwa kwenye kurasa rasmi za Apple.</em></p>
<blockquote><strong>Kwa ufupi:</strong> Ingia <a href="https://www.icloud.com/find" {EXT}>icloud.com/find</a> kwa Apple ID yako na ufungue All Devices. Simu ikionekana, Find My iPhone iko ON. Ikiandikwa Offline, bado iko ON ila simu imezimwa au haina intaneti. Isipoonekana kabisa, huenda Find My ilikuwa OFF.</blockquote>
<h2>Siku niliyopoteza iPhone yangu kwenye daladala</h2>
<p>Naitwa Neema, nakaa Mbezi. Ilikuwa Ijumaa jioni, nimepanda daladala ya Posta kwenda Mbezi, kumejaa watu balaa. Nilipofika Kimara nikaingiza mkono mfukoni kuangalia saa. Simu haipo.</p>
<p>Nilihisi kama moyo umesimama. Ni iPhone niliyoinunua kwa mkopo wa miezi sita, ndani kuna picha za mtoto wangu, namba za wateja wangu wote, na laini yangu ya M-Pesa. Nikaanza kujiuliza swali moja tu: hivi Find My iPhone niliiwasha au sikuiwasha?</p>
<p>Nilipofika nyumbani nikachukua simu ya mdogo wangu, nikaingia Google nikaandika "check Find My iPhone ON OFF status". Nikakutana na tovuti nyingi za Kiingereza, nyingine zikitaka nilipie, nyingine zikiahidi "kuondoa iCloud". Hapo ndipo nilipogundua kuna mengi watu hawayajui. Ndiyo maana nimeamua kuandika haya.</p>
<h2>Jinsi ya kujua kama Find My iPhone iko ON wakati simu haipo mkononi</h2>
<p>Hii ndiyo njia iliyonisaidia, na ni ya bure kabisa. Unahitaji tu simu yoyote au kompyuta yenye intaneti, pamoja na Apple ID (Apple Account) na password uliyotumia kwenye iPhone iliyopotea.</p>
<ol>
<li>Fungua browser (Chrome, Safari au yoyote) na uende <a href="https://www.icloud.com/find" {EXT}><strong>icloud.com/find</strong></a>.</li>
<li>Ingia kwa Apple ID na password yako ileile ya iPhone.</li>
<li>Ukiombwa code ya uthibitisho na huna simu ya kuipokea, bonyeza kitufe cha <strong>Find Devices</strong>. Apple wanasema kutafuta simu kupitia icloud.com/find hakuhitaji code hiyo.</li>
<li>Fungua <strong>All Devices</strong> (Vifaa Vyote) na utafute jina la iPhone yako.</li>
</ol>
<p>Sasa angalia matokeo:</p>
<table>
<thead><tr><th>Unachokiona</th><th>Maana yake</th></tr></thead>
<tbody>
<tr><td>Simu inaonekana kwenye orodha na kwenye ramani</td><td><strong>Find My iPhone iko ON.</strong> Unaweza kuona ilipo sasa hivi.</td></tr>
<tr><td>Simu inaonekana lakini imeandikwa Offline au No location available</td><td><strong>Find My ilikuwa ON</strong>, ila simu sasa hivi imezimwa, betri imeisha, au haina intaneti.</td></tr>
<tr><td>Simu haionekani kabisa kwenye orodha</td><td>Kuna uwezekano mkubwa <strong>Find My haikuwa imewashwa</strong>, au uliingia kwa Apple ID tofauti. Jaribu tena kama una Apple ID zaidi ya moja.</td></tr>
</tbody>
</table>
<p>Kwangu, simu ilionekana na maandishi ya Offline. Nilipumua kidogo, kwa sababu nilijua angalau Find My ilikuwa ON.</p>
<h3>Njia ya pili: tumia kifaa kingine cha Apple au cha mtu wa familia</h3>
<p>Kama una iPad, Mac au iPhone nyingine iliyoingia kwa Apple ID ileile, fungua app ya <strong>Find My</strong>, kisha nenda <strong>Devices</strong>. Kama mko kwenye Family Sharing, mtu wa familia anaweza kuiona simu yako kwenye app yake ya Find My pia.</p>
<h2>Find My iPhone inasema Offline: maana yake nini?</h2>
<p>Wengi hukata tamaa wakiona neno Offline. Kwa mujibu wa Apple, simu huonekana Offline kwa sababu hizi:</p>
<ul>
<li>Imezimwa au betri imeisha.</li>
<li>Haijaunganishwa na Wi-Fi wala data.</li>
<li>Kama Send Last Location ilikuwa imewashwa, zimepita zaidi ya saa 24 tangu iunganishwe na intaneti mara ya mwisho.</li>
</ul>
<p>Habari njema ni kwamba amri unazotuma, kama Lost Mode au kufuta data, zinaifikia simu pale tu itakapowashwa na kupata intaneti. Kwa hiyo usiache kufuatilia. Pia, kama ulikuwa umewasha <strong>Find My network</strong>, Apple wanasema inasaidia kupata kifaa hata kikiwa kimezimwa au hakina mtandao.</p>
<h2>Hatua nilizochukua ndani ya saa ya kwanza</h2>
<p>Hapa ndipo watu wengi hukosea kwa kuchelewa. Nilifanya haya mara moja:</p>
<ol>
<li><strong>Niliwasha Lost Mode (Mark As Lost).</strong> Ndani ya icloud.com/find au app ya Find My, chagua simu yako kisha washa Lost Mode. Simu inafungwa kwa passcode yako na Apple Pay inasimamishwa. Unaweza kuweka namba ya simu na ujumbe mfupi ili atakayeiokota akupigie.</li>
<li><strong>Kama simu imeibiwa, usiweke namba yako.</strong> Apple wenyewe wanashauri usiweke maelezo yako ya mawasiliano kama simu imeibiwa. Mimi niliweka namba ya kaka yangu kwa sababu sikuwa na uhakika kama nimeidondosha au nimeibiwa.</li>
<li><strong>Nilibadilisha password ya Apple ID.</strong> Ni muhimu zaidi kama Find My haikuwa ON. Pia angalia <a href="https://account.apple.com/" {EXT}>account.apple.com</a> kama kuna mabadiliko usiyoyafanya.</li>
<li><strong>Nilienda mtandao wangu wa simu kufunga laini.</strong> Ofisi ya Vodacom, Airtel, Yas au Halotel wanaweza kufunga laini yako na kukupa laini mpya yenye namba ileile. Hii inalinda pesa zako za simu na akaunti zako za WhatsApp na benki.</li>
<li><strong>Nilitoa taarifa polisi.</strong> Nilipata namba ya taarifa (RB). Polisi wanaweza kuomba serial number au IMEI ya simu, na hizi unaweza kuzipata hata kama simu haipo (nimeeleza hapa chini).</li>
</ol>
<blockquote>Usifute data ya simu (Erase) mapema. Apple wanashauri ufanye hivyo baada ya kujaribu kila njia nyingine, kwa sababu kufuta hakurudishwi. Na hata ukifuta, <strong>usiiondoe simu kwenye Find My wala kwenye akaunti yako</strong>, kwa sababu kufanya hivyo kunaondoa Activation Lock, kinga inayozuia mtu mwingine kuitumia simu yako.</blockquote>
<p>Siku ya tatu, simu yangu iliwashwa. Ujumbe wa Lost Mode ulionekana kwenye skrini, na kijana aliyeiokota kwenye daladala alimpigia kaka yangu. Niliipata Ubungo. Sio kila mtu hupata bahati hiyo, lakini nina uhakika bila Find My na Lost Mode nisingeiona tena.</p>
<h2>Je, kama Find My iPhone ilikuwa OFF, bado naweza kuipata?</h2>
<p>Nitakuwa mkweli kwako: kama Find My haikuwa imewashwa kabla simu haijapotea, simu haitaonekana kwenye icloud.com/find wala kwenye app ya Find My. Huwezi kuiwekea Lost Mode wala kuifuta ukiwa mbali. Apple pia hawana njia nyingine ya kuitafuta kwa ajili yako.</p>
<p>Kitu unachoweza kufanya ni kujilinda:</p>
<ul>
<li>Badilisha password ya Apple ID mara moja.</li>
<li>Badilisha password za email, mitandao ya kijamii na benki ulizokuwa umeingia nazo kwenye simu.</li>
<li>Funga laini kwenye ofisi ya mtandao wako na uombe laini mpya yenye namba ileile.</li>
<li>Toa taarifa polisi ukiwa na serial number au IMEI ya simu.</li>
</ul>
<h2>Jinsi ya kupata IMEI au serial number ya iPhone bila simu kuwa mkononi</h2>
<p>Polisi na mtandao wa simu wanaweza kukuomba namba hizi. Unaweza kuzipata kwa njia hizi:</p>
<ul>
<li><strong>Kwenye tovuti ya Apple:</strong> Ingia <a href="https://account.apple.com/" {EXT}>account.apple.com</a>, nenda sehemu ya <strong>Devices</strong>, kisha chagua simu yako. Utaona serial number na IMEI.</li>
<li><strong>Kwenye kifaa kingine cha Apple chenye Apple ID ileile:</strong> Fungua Settings, gusa jina lako, shuka chini kwenye orodha ya vifaa, kisha gusa jina la simu iliyopotea.</li>
<li><strong>Kwenye boksi la simu:</strong> Serial number na IMEI zipo kwenye barcode ya boksi halisi. Ndiyo maana ni vizuri kutunza boksi.</li>
</ul>
<h2>Tahadhari: matapeli wa "FMI OFF" na "kuondoa iCloud"</h2>
<p>Ukitafuta mtandaoni, utakutana na watu na tovuti zinazodai wanaweza "kuzima Find My" au "kuondoa iCloud lock" kwa malipo. Kuwa makini sana:</p>
<ul>
<li>Wengi wao ni matapeli. Wanakula pesa yako na hakuna kinachofanyika.</li>
<li>Wengine wanatumika kufungua simu zilizoibiwa. Kujihusisha nao kunaweza kukuingiza kwenye matatizo ya kisheria.</li>
<li>Mtu akikupigia au kukutumia SMS akisema "simu yako imepatikana, bonyeza link hii", usibonyeze. Apple wanasema wazi kwamba hawatakupigia kukuambia simu yako imepatikana. Mara nyingi huo ni mtego wa kuiba password yako ya Apple ID.</li>
</ul>
<p>Njia salama pekee ya kuzima Find My ni mwenye simu mwenyewe kuingiza password yake ya Apple ID.</p>
<h2>Unanunua iPhone used? Angalia hili kwanza</h2>
<p>Swali la "Find My iPhone ON au OFF" pia huulizwa sana na watu wanaonunua simu used Kariakoo, Instagram au Jiji. Kwa mujibu wa Apple:</p>
<ul>
<li>Washa simu. Ukiona skrini inayosema <strong>iPhone Locked to Owner</strong>, simu bado imefungwa kwenye akaunti ya mwenye simu wa awali.</li>
<li>Ukianza ku-setup simu na ikakuomba Apple ID na password ya mtu mwingine, simu bado iko kwenye akaunti yake.</li>
<li>Kama muuzaji yupo, mwambie aingize password yake kuzima Activation Lock, au aiondoe simu kwenye akaunti yake mbele yako.</li>
<li>Kama Activation Lock bado iko ON, <strong>usinunue simu hiyo.</strong> Kama uliinunua mtandaoni na ukakuta imefungwa, irudishe.</li>
</ul>
<h2>Washa Find My leo, kabla hujaihitaji</h2>
<p>Baada ya kilichonitokea, jambo la kwanza nilimfundisha kila mtu nyumbani ni hili. Inachukua dakika moja tu:</p>
<ol>
<li>Fungua <strong>Settings</strong>, gusa jina lako juu kabisa, kisha chagua <strong>Find My</strong>.</li>
<li>Gusa <strong>Find My iPhone</strong> na uiwashe.</li>
<li>Washa <strong>Find My network</strong> ili simu iweze kupatikana hata ikiwa imezimwa au haina mtandao.</li>
<li>Washa <strong>Send Last Location</strong> ili mahali simu ilipo kutumwa kwa Apple betri ikikaribia kuisha.</li>
</ol>
<p>Pia piga picha ya boksi lako la simu ukiwa na IMEI na serial number, na uandike Apple ID yako mahali salama. Siku mbaya ikifika, hutahangaika kama nilivyohangaika mimi.</p>
<p>Ukitaka kusoma maelekezo ya Apple yenyewe kwa Kiingereza, yapo hapa: <a href="{APPLE_FIND}" {EXT}>How to find your lost iPhone or iPad</a>.</p>
<h2>Maswali yanayoulizwa mara kwa mara</h2>
<h3>Nitajuaje kama Find My iPhone iko ON bila kuwa na simu?</h3>
<p>Ingia icloud.com/find kwa Apple ID yako, kisha fungua All Devices. Simu ikionekana, Find My ilikuwa ON. Isipoonekana kabisa, huenda haikuwa imewashwa.</p>
<h3>Find My iPhone ikisema Offline inamaanisha nini?</h3>
<p>Inamaanisha Find My iko ON, lakini simu imezimwa, betri imeisha au haina intaneti. Ukiwasha Lost Mode, amri itaifikia simu pale itakapopata mtandao.</p>
<h3>Naweza kuangalia Find My iPhone ON au OFF kwa kutumia IMEI?</h3>
<p>Apple hawana tovuti ya wazi ya kuangalia hali ya Find My kwa IMEI. Kuna tovuti za watu wengine zinazodai kufanya hivyo, nyingi kwa malipo. Kwa simu yako mwenyewe, njia sahihi ni icloud.com/find.</p>
<h3>Kama Find My ilikuwa OFF, polisi au Apple wanaweza kuitafuta simu yangu?</h3>
<p>Apple hawawezi kuionyesha kwenye Find My kama haikuwa imewashwa. Toa taarifa polisi ukiwa na serial number au IMEI, funga laini yako, na badilisha password zako zote.</p>
<h3>Naweza kuwasha Find My nikiwa mbali baada ya simu kupotea?</h3>
<p>Hapana. Find My inawashwa kwenye simu yenyewe tu, kupitia Settings.</p>
<h3>Nifute data ya simu yangu iliyopotea mara moja?</h3>
<p>Hapana, kwanza jaribu kuitafuta na kuwasha Lost Mode. Kufuta hakurudishwi. Ukifuta, usiiondoe simu kwenye Find My, ili Activation Lock ibaki.</p>
<h3>Kuna mtu anasema anaweza kuondoa iCloud kwa pesa, ni kweli?</h3>
<p>Kuwa makini. Mara nyingi ni utapeli, na huduma hizo hutumika pia kufungua simu za wizi. Njia halali pekee ni mwenye simu kuingiza password yake ya Apple ID.</p>
<h3>Nimepigiwa simu kwamba iPhone yangu imepatikana, nifanyeje?</h3>
<p>Usibonyeze link yoyote wala kutoa password. Apple wanasema hawatakupigia kukuambia simu yako imepatikana. Angalia hali ya simu mwenyewe kwenye icloud.com/find.</p>
<h3>Nitajuaje kama iPhone used ninayotaka kununua ina iCloud lock?</h3>
<p>Washa simu. Ukiona "iPhone Locked to Owner" au ikakuomba Apple ID ya mtu mwingine, simu bado imefungwa. Usinunue mpaka muuzaji aingize password yake na kuzima Activation Lock.</p>
<h2>Unahitaji msaada zaidi?</h2>
<p>Makala hii imeandaliwa na <strong>JamiiTek</strong>, kampuni ya teknolojia ya Dar es Salaam inayotengeneza <a href="/sw/huduma/kutengeneza-website-tanzania/">websites</a>, <a href="/sw/huduma/kutengeneza-app-tanzania/">apps</a> na <a href="/sw/huduma/chatbot-ya-whatsapp-tanzania/">chatbot za WhatsApp</a> kwa biashara za Kitanzania. Kama una swali la teknolojia au unahitaji kuelekezwa hatua kwa hatua, tuandikie WhatsApp <strong>0750 910 158</strong>. Tusaidiane kuzilinda simu zetu: shiriki makala hii na mtu ambaye bado hajawasha Find My.</p>'''

POST = {
    'title': 'Find My iPhone ON au OFF? Jinsi Ilivyokuwa Baada ya Kupoteza iPhone Yangu',
    'slug': 'find-my-iphone-on-au-off-jinsi-ya-kuangalia',
    'category_slug': 'tech-business',
    'category_name': 'Tech & Business',
    'excerpt': 'Umepoteza iPhone? Hadithi ya mfano inayoeleza jinsi ya kujua kama Find My iPhone iko '
               'ON au OFF bila simu kuwa mkononi, maana ya Offline, hatua za kwanza za kuchukua, na '
               'jinsi ya kujikinga na matapeli wa "kuondoa iCloud".',
    'meta_title': 'Find My iPhone ON au OFF? Jinsi ya Kujua Simu Ikipotea',
    'meta_description': 'Umepoteza iPhone? Jua kama Find My iPhone iko ON au OFF bila simu kuwa mkononi, '
                        'hatua za kwanza za kuchukua, na jinsi ya kujikinga na matapeli wa iCloud.',
    'focus_keyword': 'Find My iPhone ON au OFF',
    'cover_image': 'https://www.jamiitek.com/static/images/blog/find-my-iphone-on-au-off.webp',
    'body': BODY,
}


def forwards(apps, schema_editor):
    BlogPost = apps.get_model('apps', 'BlogPost')
    BlogCategory = apps.get_model('apps', 'BlogCategory')
    BlogAuthor = apps.get_model('apps', 'BlogAuthor')
    p = POST
    if BlogPost.objects.filter(slug=p['slug']).exists():
        return
    author = BlogAuthor.objects.filter(slug='william-chipindi').first()
    cat, _ = BlogCategory.objects.get_or_create(
        slug=p['category_slug'], defaults={'name': p['category_name']})
    BlogPost.objects.create(
        title=p['title'], slug=p['slug'], category=cat, excerpt=p['excerpt'],
        body=p['body'], cover_image=p['cover_image'], meta_title=p['meta_title'],
        meta_description=p['meta_description'], focus_keyword=p['focus_keyword'],
        author=author, author_name=author.name if author else 'JamiiTek',
        status='published', published_at=timezone.now())
    # Orodha ya blog iko kwenye cache: ongeza toleo ili makala mpya ionekane papo hapo.
    try:
        from django.core.cache import cache
        try:
            cache.incr('blog:ver')
        except ValueError:
            cache.set('blog:ver', 2, None)
    except Exception:
        pass


def backwards(apps, schema_editor):
    # Hatufuti makala (huenda imehaririwa admin). Ifute kwa mkono ukitaka.
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('apps', '0076_jamiilite_siku_30'),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
