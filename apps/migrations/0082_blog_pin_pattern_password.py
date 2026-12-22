"""
Makala ya Kiswahili: "PIN, Pattern au Password: Ipi Salama Zaidi Kwenye Simu Yako?" (SEO),
iliyoombwa na mmiliki (22 Des 2026).

Inalinganisha PIN, pattern, password, fingerprint na face unlock kwa takwimu za tafiti
zilizochapishwa, kisha inatoa hatua za Android na iPhone. Takwimu zimehakikiwa kwenye vyanzo:
- Aviv et al. 2010 (smudge, USENIX WOOT): pattern 92% sehemu, 68% yote.
- Løge 2015 (NTNU, ~4,000 patterns): 44% zinaanzia kona ya juu kushoto, 77% kona yoyote.
- Aviv et al. 2017 (US Naval Academy + UMBC, ACSAC): mtazamo mmoja, pattern ya vitone 6
  yenye mistari 64.2%, bila mistari 35.3%, PIN ya tarakimu 6 10.8%.
- Markert et al. 2020 (IEEE S&P): PIN ya tarakimu 6 haiongezi usalama mwingi kuliko ya 4
  dhidi ya mtu mwenye majaribio machache, kwa sababu watu huchagua rahisi.
- Apple Platform Security: Face ID chini ya 1 kwa milioni 1, Touch ID chini ya 1 kwa 50,000;
  passcode inahitajika baada ya kuwasha upya au saa 48.
- Google (Nov 2024): Theft protection kwa Android 10 na kuendelea, android.com/lock.

Sehemu ya "Maswali yanayoulizwa mara kwa mara" (h2 + h3/p) inasomwa na apps/blog_seo.py
na kugeuzwa FAQPage schema. Picha kuu: static/images/blog/pin-pattern-au-password-ipi-salama-zaidi.webp.

Haifuti wala kubadilisha makala iliyopo: slug ikiwepo tayari, inarukwa.
"""
from django.db import migrations
from django.utils import timezone

EXT = 'target="_blank" rel="noopener"'

BODY = f'''<blockquote><strong>Kwa ufupi:</strong> Password yenye herufi na namba ndiyo salama zaidi, ikifuatiwa na PIN ya tarakimu 6 au zaidi isiyo ya kawaida. Pattern ndiyo rahisi zaidi kuibiwa kwa macho. Njia bora kwa wengi: weka PIN ndefu au password, kisha tumia fingerprint kufungua kila siku.</blockquote>
<h2>Mtu aliye pembeni yako anaweza kuiona kwa sekunde moja</h2>
<p>Fikiria uko kwenye daladala, kwenye foleni ya benki au kwenye kikao. Unatoa simu, unachora pattern yako haraka, unaendelea na mambo yako. Hukujua kwamba mtu aliyekaa pembeni yako ameona mchoro ule. Na kwa mujibu wa utafiti, nafasi ya yeye kuukumbuka ni kubwa kuliko unavyodhani.</p>
<p>Simu yako leo si ya kupiga simu tu. Ndani yake kuna M-Pesa, Airtel Money, app ya benki, WhatsApp ya biashara, picha zako na email. Kufuli ya skrini ndiyo mlango wa kwanza wa vyote hivyo. Swali ni: kati ya PIN, pattern na password, ipi inafunga mlango huo vizuri zaidi?</p>
<h2>Pattern: rahisi kwako, rahisi pia kwa mwizi</h2>
<p>Kwa nadharia, pattern ina njia nyingi. Gridi ya vitone 9 ya Android inaruhusu takriban michoro 389,112 tofauti. Tatizo ni kwamba watu hawachagui kwa nadharia. Wanachagua kwa mazoea.</p>
<ul>
<li><strong>Watu wengi huanzia sehemu moja.</strong> Utafiti wa Marte Løge (Norwegian University of Science and Technology, 2015) uliochunguza karibu patterns 4,000 ulikuta 44% zinaanzia kitone cha juu kushoto, na 77% zinaanzia kwenye kona mojawapo. Wengi hutumia vitone vitano au pungufu, jambo linalopunguza sana idadi ya michoro inayowezekana.</li>
<li><strong>Inaonekana kwa urahisi.</strong> Watafiti wa US Naval Academy na University of Maryland, Baltimore County (2017) walikuta kwamba baada ya kuona mara moja tu, washiriki waliweza kurudia pattern ya vitone 6 yenye mistari inayoonekana mara 64.2%. Kwa PIN ya tarakimu 6, ni 10.8% tu.</li>
<li><strong>Inaacha alama kwenye skrini.</strong> Utafiti wa mwaka 2010 wa University of Pennsylvania ulionyesha kwamba alama za vidole (smudge) zilizoachwa kwenye skrini ziliweza kufichua pattern nzima mara 68%, na sehemu yake mara 92%, kwenye mazingira mazuri ya mwanga.</li>
</ul>
<p>Kwa maneno mengine, pattern inakulinda dhidi ya mtu asiyekujua kabisa, lakini si dhidi ya mtu aliye karibu nawe kila siku.</p>
<h2>PIN: salama zaidi, ila kama hukuchagua 1234</h2>
<p>PIN ya tarakimu 4 ina michanganyiko 10,000, na ya tarakimu 6 ina milioni moja. Inasikika vizuri, lakini kuna mtego. Utafiti wa Markert na wenzake (IEEE Symposium on Security and Privacy, 2020) ulikuta kwamba PIN ya tarakimu 6 haiongezi usalama mwingi kuliko ya tarakimu 4, kwa sababu watu huchagua namba rahisi kama 123456 au 111111. Simu nyingi zinakuruhusu majaribio machache tu kabla ya kukufungia, kwa hiyo mwizi atajaribu kwanza zile PIN maarufu.</p>
<p>PIN zinazoweza kukisiwa haraka ni kama:</p>
<ul>
<li>1234, 0000, 1111, 123456, 111111 na mfululizo wowote wa namba.</li>
<li>Mwaka wako wa kuzaliwa, au tarehe na mwezi wako wa kuzaliwa.</li>
<li>Tarakimu za mwisho za namba yako ya simu.</li>
<li>PIN ileile unayotumia kwenye M-Pesa, Airtel Money au ATM. Usizichanganye kamwe.</li>
</ul>
<p>Ukichagua tarakimu 6 au zaidi ambazo hazina mpangilio unaoeleweka na mtu mwingine, PIN inakuwa ngumu zaidi kukisiwa na ngumu zaidi kusomwa kwa macho kuliko pattern.</p>
<h2>Password ndiyo mshindi wa usalama</h2>
<p>Password inayochanganya herufi na namba ina michanganyiko mingi kuliko PIN na pattern kwa mbali, na ni ngumu kuisoma mtu akiwa anakuangalia ukiiandika. Hasara yake ni moja: inachukua muda kuiandika kila mara.</p>
<p>Ushauri: tumia sentensi fupi unayoikumbuka ukaichanganya na namba, kwa mfano maneno matatu yasiyohusiana yenye namba katikati. Usitumie jina lako, jina la mtoto au timu unayoshabikia peke yake.</p>
<h2>Na fingerprint au face unlock je?</h2>
<p>Hizi zinakupa urahisi bila kuonyesha mtu yeyote kitu. Kwa mujibu wa Apple, nafasi ya mtu mwingine kufungua iPhone kwa Face ID ni chini ya 1 kwa milioni 1, na kwa Touch ID ni chini ya 1 kwa 50,000.</p>
<p>Lakini kumbuka mambo mawili:</p>
<ol>
<li><strong>Fingerprint na uso havisimami peke yake.</strong> Simu bado inahitaji PIN, pattern au password kama njia ya akiba, na itakuuliza hiyo baada ya kuwashwa upya, baada ya majaribio kadhaa ya kidole yaliyoshindwa, au baada ya muda bila kuitumia (kwa iPhone, saa 48). Kwa hiyo usalama wa simu yako ni sawa na usalama wa njia hiyo ya akiba.</li>
<li><strong>Face unlock ya simu nyingi za Android si sawa na Face ID.</strong> Simu nyingi hutumia kamera ya mbele peke yake, na simu zenyewe huonya kwenye settings kwamba zinaweza kufunguliwa na mtu au kitu kinachofanana nawe. Kama simu yako ina fingerprint, itumie hiyo badala yake.</li>
</ol>
<h2>Ulinganisho kwa haraka</h2>
<table>
<thead>
<tr><th>Njia</th><th>Ugumu wa kukisiwa</th><th>Mtu akikuangalia</th><th>Urahisi kwako</th></tr>
</thead>
<tbody>
<tr><td>Pattern</td><td>Chini</td><td>Rahisi kuiona</td><td>Juu</td></tr>
<tr><td>PIN ya tarakimu 4</td><td>Wastani</td><td>Wastani</td><td>Juu</td></tr>
<tr><td>PIN ya tarakimu 6+ isiyo ya kawaida</td><td>Juu</td><td>Ngumu kiasi</td><td>Juu</td></tr>
<tr><td>Password (herufi + namba)</td><td>Juu sana</td><td>Ngumu</td><td>Chini</td></tr>
<tr><td>Fingerprint / Face ID + PIN imara</td><td>Juu (inategemea PIN)</td><td>Hakuna cha kuona</td><td>Juu sana</td></tr>
</tbody>
</table>
<p><strong>Jibu letu:</strong> kwa watu wengi, mchanganyiko bora ni PIN ya tarakimu 6 au zaidi isiyo ya kawaida, au password, pamoja na fingerprint kwa matumizi ya kila siku. Unapata usalama wa password na urahisi wa kidole.</p>
<h2>Jinsi ya kubadilisha kufuli kwenye Android</h2>
<ol>
<li>Fungua <strong>Settings</strong>, kisha <strong>Security</strong> au <strong>Lock screen</strong> (jina linatofautiana kati ya Samsung, Tecno, Infinix, Xiaomi na nyingine).</li>
<li>Gusa <strong>Screen lock</strong>, weka kufuli yako ya sasa, kisha chagua <strong>PIN</strong> au <strong>Password</strong>.</li>
<li>Kama bado unapenda pattern, angalau zima <strong>Make pattern visible</strong>. Utafiti ule wa 2017 ulionyesha kuwa bila mistari kuonekana, waliofanikiwa kuiona kwa mtazamo mmoja walishuka kutoka 64.2% hadi 35.3%.</li>
<li>Washa <strong>Theft protection</strong> kama simu yako inayo (Android 10 na kuendelea, kupitia Google Play services). Inaweza kufunga simu ikihisi imenyakuliwa, na unaweza kuifunga kwa mbali kupitia <a href="https://www.android.com/lock" {EXT}>android.com/lock</a>.</li>
</ol>
<h2>Jinsi ya kuweka passcode imara kwenye iPhone</h2>
<ol>
<li>Fungua <strong>Settings</strong>, kisha <strong>Face ID &amp; Passcode</strong> (au <strong>Touch ID &amp; Passcode</strong>).</li>
<li>Gusa <strong>Change Passcode</strong>, weka ya sasa, kisha gusa <strong>Passcode Options</strong>.</li>
<li>Chagua <strong>Custom Alphanumeric Code</strong> kwa password, au <strong>Custom Numeric Code</strong> kwa PIN ndefu zaidi ya tarakimu 6.</li>
<li>Washa <strong>Stolen Device Protection</strong> kwenye ukurasa huohuo. Simu ikiwa mbali na sehemu unazozifahamu kama nyumbani au kazini, mwizi anayeijua passcode yako bado hataweza kubadilisha mambo muhimu, kama password ya Apple ID, bila uso au kidole chako.</li>
</ol>
<h2>Hatua 5 za ziada zinazochukua dakika 2</h2>
<ul>
<li><strong>Ficha maudhui ya ujumbe kwenye lock screen.</strong> Code za WhatsApp, benki na M-Pesa zisionekane bila kufungua simu.</li>
<li><strong>Weka PIN ya laini (SIM PIN).</strong> Mwizi akihamisha laini yako kwenye simu nyingine, ataulizwa PIN kabla ya kupokea code zako.</li>
<li><strong>Funga app muhimu peke yake.</strong> WhatsApp na app za benki zina kufuli zao. Mtu akishika simu ikiwa wazi, hatafungua kila kitu.</li>
<li><strong>Futa skrini mara kwa mara.</strong> Ndiyo dawa rahisi ya alama za vidole.</li>
<li><strong>Usimwambie mtu yeyote kufuli yako</strong>, hata fundi wa simu. Ukiipeleka kutengenezwa, badilisha kufuli baadaye.</li>
</ul>
<p>Kama simu yako imeshaibiwa au WhatsApp imeshachukuliwa na mtu mwingine, soma pia <a href="/blog/jinsi-ilivyokuwa-baada-ya-kupoteza-iphone-yangu/">Jinsi Ilivyokuwa Baada ya Kupoteza iPhone Yangu</a> na <a href="/blog/whatsapp-imedukuliwa-jinsi-ya-kuirudisha/">WhatsApp Yangu Ilidukuliwa: Jinsi Nilivyoirudisha Hatua kwa Hatua</a>.</p>
<h2>Maswali yanayoulizwa mara kwa mara</h2>
<h3>Kati ya PIN, pattern na password, ipi ni salama zaidi kwenye simu?</h3>
<p>Password yenye herufi na namba ndiyo salama zaidi, ikifuatiwa na PIN ya tarakimu 6 au zaidi isiyo ya kawaida. Pattern ndiyo rahisi zaidi kuibiwa, kwa sababu inaonekana kwa urahisi na huacha alama kwenye skrini.</p>
<h3>Pattern ni salama kiasi gani?</h3>
<p>Ni bora kuliko kutokuwa na kufuli kabisa, lakini utafiti wa 2017 ulionyesha kuwa watu waliweza kurudia pattern ya vitone 6 baada ya kuiona mara moja tu katika 64.2% ya majaribio. Ukiitumia, zima "Make pattern visible" na tumia vitone vingi.</p>
<h3>PIN ya tarakimu 6 ni salama kuliko ya tarakimu 4?</h3>
<p>Ndiyo, kama hukuchagua namba rahisi. Utafiti wa 2020 ulikuta kwamba watu wengi huchagua PIN za tarakimu 6 rahisi kama 123456, na hapo faida inapotea. Chagua tarakimu zisizo na mpangilio unaoeleweka.</p>
<h3>Fingerprint ni salama kuliko PIN?</h3>
<p>Fingerprint ni salama dhidi ya mtu anayekuangalia, kwa sababu hakuna cha kuona. Lakini simu bado inategemea PIN au password kama akiba, kwa hiyo fingerprint ni salama tu kama PIN yako ya akiba ni imara.</p>
<h3>Face unlock ya Android inaweza kudanganywa?</h3>
<p>Kwenye simu nyingi zinazotumia kamera ya mbele peke yake, ndiyo inawezekana, na simu zenyewe huonya hivyo kwenye settings. Tumia fingerprint au PIN imara badala yake.</p>
<h3>Nimesahau pattern au PIN ya simu, nifanyeje?</h3>
<p>Kwa simu nyingi za sasa, njia ya uhakika ni kuirudisha simu kiwandani (factory reset), na data zisizo na backup zinapotea. Baada ya hapo simu itaomba akaunti ya Google au Apple ID iliyokuwa kwenye simu, kwa hiyo hakikisha unaijua.</p>
<h3>Simu yangu imeibiwa, nifanye nini kwanza?</h3>
<p>Ifunge kwa mbali haraka: Android kupitia android.com/lock au Find Hub, iPhone kupitia Find My. Kisha nenda kwa mtandao wako wa simu wazime laini, na wajulishe benki na huduma za pesa kwa simu unazotumia.</p>
<h2>Vyanzo vya takwimu</h2>
<ul>
<li>Aviv na wenzake, "Smudge Attacks on Smartphone Touch Screens", USENIX WOOT 2010.</li>
<li>Marte Løge, utafiti wa patterns za Android, Norwegian University of Science and Technology, 2015.</li>
<li>Aviv na wenzake, "Towards Baselines for Shoulder Surfing on Mobile Authentication", ACSAC 2017.</li>
<li>Markert na wenzake, <a href="https://this-pin-can-be-easily-guessed.github.io" {EXT}>"This PIN Can Be Easily Guessed"</a>, IEEE S&amp;P 2020.</li>
<li>Apple, <a href="https://support.apple.com/guide/security/sec9479035f1/web" {EXT}>Face ID, Touch ID, passcodes and passwords</a>.</li>
</ul>
<h2>Linda simu yako, linda biashara yako</h2>
<p>Makala hii imeandaliwa na <strong>JamiiTek</strong>, kampuni ya teknolojia ya Dar es Salaam inayotengeneza <a href="/sw/huduma/kutengeneza-website-tanzania/">websites</a>, <a href="/sw/huduma/kutengeneza-app-tanzania/">apps</a> na <a href="/sw/huduma/chatbot-ya-whatsapp-tanzania/">chatbot za WhatsApp</a> kwa biashara za Kitanzania. Umejifunza kitu? Itume makala hii kwa familia yako na kwenye magroup yako. Mtu mmoja akibadilisha pattern yake leo, anaweza kuokoa M-Pesa yake kesho.</p>'''

POST = {
    'title': 'PIN, Pattern au Password: Ipi Salama Zaidi Kwenye Simu Yako?',
    'slug': 'pin-pattern-au-password-ipi-salama-zaidi',
    'category_slug': 'tech-business',
    'category_name': 'Tech & Business',
    'excerpt': 'Mtu aliye pembeni yako anaweza kukumbuka pattern yako baada ya kuiona mara moja tu. '
               'Tafiti zinaonyesha ipi kati ya PIN, pattern, password na fingerprint inalinda simu yako '
               'kweli, na jinsi ya kuifunga vizuri kwa dakika 2.',
    'meta_title': 'PIN, Pattern au Password ya Simu: Ipi Salama Zaidi? | JamiiTek',
    'meta_description': 'Pattern inaweza kuonwa na mtu aliye pembeni yako kwa mtazamo mmoja. Linganisha PIN, '
                        'pattern, password na fingerprint, kisha funga simu yako vizuri.',
    'focus_keyword': 'PIN pattern au password ipi salama',
    'cover_image': 'https://www.jamiitek.com/static/images/blog/pin-pattern-au-password-ipi-salama-zaidi.webp',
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
        ('apps', '0081_blog_jamiibot_bure'),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
