"""
Makala ya Kiswahili: "Jina la Domain Linaathiri SEO? Ukweli Kuhusu .co.tz, .com na Google"
(SEO), iliyoombwa na mmiliki (24 Des 2026), kwa mada ya picha aliyotuma.

Ni tofauti na makala ya "5 Domain Registration Mistakes" (Kiingereza): hii inaeleza nini
Google inaangalia kwenye domain na nini haiangalii. Mambo yamehakikiwa kwenye vyanzo:
- Google Search Central, "Managing multi-regional sites": ccTLD ni ishara imara kwa watumiaji
  na injini za utafutaji kwamba tovuti ni ya nchi fulani; .tv/.me huchukuliwa kama gTLD.
- Google (John Mueller): hakuna bonasi maalum kwa neno kuu kwenye TLD / domain.
- Google, Sep 2012: sasisho la "exact match domain" lilipunguza domain za neno kuu zenye ubora duni.
- John Mueller, Apr 2017: umri wa domain hauathiri ranking ("no").
- Google spam policies (Mar 2024): "Expired domain abuse".
- Google, Ago 2014: HTTPS kama ishara ndogo ya ranking.
- Google Search Central, "Site moves with URL changes": 301/308, redirect angalau mwaka 1,
  Change of Address tool, mabadiliko ya muda ya ranking, wiki chache kwa tovuti ndogo.
Bei za domain kutoka homepage (23 Des 2026): .co.tz na .tz 22,000, .com 36,000, .org na .net 30,000.

Sehemu ya "Maswali yanayoulizwa mara kwa mara" (h2 + h3/p) inasomwa na apps/blog_seo.py
na kugeuzwa FAQPage schema. Picha kuu: static/images/blog/jina-la-domain-na-seo.webp
(picha ya mmiliki, imepanuliwa pembeni hadi 1200x675).

Haifuti wala kubadilisha makala iliyopo: slug ikiwepo tayari, inarukwa.
"""
from django.db import migrations
from django.utils import timezone

EXT = 'target="_blank" rel="noopener"'

BODY = f'''<blockquote><strong>Kwa ufupi:</strong> Jina la domain halikupandishi juu Google kwa sababu tu lina neno kama "website" au "Dar". Kinachosaidia ni domain inayoonyesha wateja wako walipo (.co.tz au .tz kwa Tanzania), HTTPS, na kulinda domain yako ile ile kwa miaka bila kuibadilisha ovyo. Jina zuri ni lile la brand yako, fupi na rahisi kukumbuka.</blockquote>
<h2>Swali ambalo wafanyabiashara wengi huuliza</h2>
<p>Unapofungua biashara ya kuuza vifaa vya ujenzi Mbezi, unaweza kujiuliza: nichukue <strong>vifaavyaujenzidar.co.tz</strong> ili Google inione haraka, au nichukue jina la biashara yangu kama <strong>kilelehardware.co.tz</strong>? Wengine husikia kwamba domain ya zamani inapanda haraka, au kwamba .com ni bora kuliko .co.tz kwa Google.</p>
<p>Mengi kati ya hayo ni hadithi za zamani. Hapa chini tunaeleza kwa lugha rahisi kile ambacho Google yenyewe imesema kuhusu domain na SEO (Search Engine Optimization, yaani kuifanya tovuti yako ionekane juu kwenye matokeo ya utafutaji).</p>
<h2>Je, Google inaliangalia jina la domain?</h2>
<p>Ndiyo, lakini si kwa namna watu wengi wanavyodhani. Google haiipi tovuti alama za ziada kwa sababu jina lake lina neno fulani. Inaangalia zaidi mambo haya matatu yanayohusiana na domain:</p>
<ul>
<li><strong>Nchi ambayo tovuti inailenga</strong>, ambayo kiendelezi (extension) kama .co.tz kinaieleza wazi.</li>
<li><strong>Usalama wa tovuti</strong>, yaani kama inafunguka kwa HTTPS (kufuli ya kijani au kijivu kwenye browser).</li>
<li><strong>Historia na uthabiti wa domain</strong>: kama ilitumika vibaya zamani, au kama umehamisha tovuti bila kuelekeza (redirect) kurasa za zamani.</li>
</ul>
<p>Juu ya hayo, kuna mambo yasiyo ya moja kwa moja. Jina fupi, la kuaminika na rahisi kukumbuka linawafanya watu wabonyeze tovuti yako, waikumbuke na waitafute kwa jina lako. Hilo linaisaidia biashara yako kwenye Google kwa muda mrefu.</p>
<h2>Hadithi ya kwanza: neno kuu kwenye domain linakupandisha juu</h2>
<p>Zamani, karibu mwaka 2010, domain kama <em>cheaphotelsdar.com</em> zilikuwa zikipanda haraka kwa sababu tu zilikuwa na maneno ambayo watu wanatafuta. Mwaka 2012 Google ilitoa sasisho maalum (linalojulikana kama "exact match domain update") lililopunguza nafasi ya tovuti dhaifu zilizotegemea neno kuu kwenye jina peke yake.</p>
<p>Leo Google imesema wazi, kupitia John Mueller wa timu ya Google Search, kwamba hakuna "bonasi maalum" kwa kuwa na neno kuu kwenye domain au kwenye kiendelezi kama .jobs au .shop. Tovuti inapanda kwa sababu ya maudhui yake, kasi yake, uaminifu wake na jinsi inavyojibu kile mtu anachotafuta.</p>
<p>Kwa hiyo, ushauri wetu ni huu: <strong>chagua jina la brand yako</strong>. Jina kama <em>kilelehardware.co.tz</em> unaweza kulitumia kwenye bango, kwenye gari, kwenye email na kwenye Google Business Profile. Domain ndefu iliyojazwa maneno ni ngumu kukumbuka, inaonekana kama tangazo, na haikupi faida yoyote ya ziada kwenye Google.</p>
<h2>.co.tz, .tz au .com: ipi bora kwa SEO ya Tanzania?</h2>
<p>Hapa ndipo kiendelezi kinapoleta tofauti ya kweli. Kwa mujibu wa mwongozo wa Google Search Central, domain ya nchi (ccTLD, kama .co.tz au .tz) ni <strong>ishara imara kwa watumiaji na kwa injini za utafutaji</strong> kwamba tovuti imelengwa kwa nchi hiyo. Kwa maneno mengine, mtu akitafuta huduma akiwa Tanzania, Google inaelewa kwamba tovuti ya .co.tz ni ya soko la Tanzania.</p>
<p>Domain za jumla kama .com, .org na .net hazihusishwi na nchi yoyote. Hazina tatizo kwa SEO, lakini Google haijui moja kwa moja kwamba unalenga Tanzania. Utahitaji kuieleza kwa njia nyingine, kama anwani ya biashara, Google Business Profile na maudhui yanayotaja maeneo unayohudumia. Kumbuka pia kwamba baadhi ya viendelezi vya nchi, kama .tv na .me, Google huvichukulia kama vya jumla, kwa sababu watu wengi huvitumia hivyo.</p>
<table>
<thead>
<tr><th>Biashara yako</th><th>Domain tunayoshauri</th><th>Kwa nini</th></tr>
</thead>
<tbody>
<tr><td>Duka, mgahawa, shule, ofisi ya huduma Tanzania</td><td>.co.tz au .tz</td><td>Google na wateja wanajua uko Tanzania</td></tr>
<tr><td>Utalii, usafirishaji nje, wateja wengi wa nje</td><td>.com</td><td>Haikufungi kwenye nchi moja</td></tr>
<tr><td>Taasisi, NGO, chama</td><td>.or.tz au .org</td><td>Inaonyesha si biashara ya kuuza</td></tr>
<tr><td>Brand inayolenga Tanzania na nje</td><td>.co.tz na .com zote</td><td>Moja iwe kuu, nyingine ielekeze (redirect) kwenye kuu</td></tr>
</tbody>
</table>
<p>Ukisajili zaidi ya domain moja, usiweke tovuti ileile kwenye domain mbili. Chagua moja iwe kuu, na nyingine zielekeze kwenye hiyo kwa redirect ya kudumu (301). Hivyo Google inajua ipi ni tovuti halisi na nguvu ya SEO haigawanyiki.</p>
<h2>Hadithi ya pili: domain ya zamani inapanda haraka</h2>
<p>Watu wengi hununua domain ya zamani wakiamini umri wake utawasaidia. John Mueller wa Google aliulizwa mwaka 2017 kama umri wa domain unaathiri ranking, na jibu lake lilikuwa neno moja: hapana.</p>
<p>Kinachojalisha zaidi ni <strong>historia</strong> ya domain. Tangu Machi 2024, sera za Google dhidi ya spam zinataja wazi "expired domain abuse": kununua domain iliyoisha muda na kuitumia hasa kwa ajili ya kudanganya matokeo ya utafutaji, kwa mfano kuweka maudhui ya biashara kwenye domain iliyokuwa ya shirika au shule. Tovuti za aina hiyo zinaweza kushushwa.</p>
<p>Kabla ya kununua domain iliyowahi kutumika, fanya haya:</p>
<ol>
<li>Itazame kwenye <a href="https://web.archive.org" {EXT}>Wayback Machine</a> uone ilikuwa na maudhui gani zamani.</li>
<li>Andika <strong>site:jinalako.co.tz</strong> kwenye Google uone kama bado kuna kurasa zake na ni za aina gani.</li>
<li>Ukikuta ilitumika kwa kamari, maudhui ya watu wazima au spam, iache.</li>
</ol>
<p>Domain mpya kabisa haina ubaya wowote. Inaanza safi, na unaijenga kwa maudhui mazuri.</p>
<h2>HTTPS: kufuli ndogo yenye maana kubwa</h2>
<p>Mwaka 2014 Google ilitangaza kwamba HTTPS ni ishara ya ranking. Ni ishara ndogo, lakini ina faida mbili kubwa zaidi ya hapo. Kwanza, browser kama Chrome huandika "Not secure" kwenye tovuti zisizo na HTTPS, jambo linalowafukuza wateja. Pili, fomu za mawasiliano na malipo zinalindwa.</p>
<p>Hakikisha tovuti yako inafunguka kwa <strong>https://</strong> peke yake, na kwamba toleo la http:// linaelekeza (redirect) moja kwa moja kwenye https://. Kwenye JamiiTek, kila mpango wa hosting unakuja na SSL ya bure.</p>
<h2>www au bila www?</h2>
<p>Kwa Google, <em>www.jinalako.co.tz</em> na <em>jinalako.co.tz</em> ni anwani mbili tofauti. Hakuna moja iliyo bora kwa SEO kuliko nyingine. Kosa ni kuziacha zote mbili zifunguke tovuti ileile bila mpangilio. Chagua moja, kisha nyingine ielekeze kwenye uliyochagua. Tumia anwani hiyo hiyo kila mahali: kwenye Google Business Profile, Facebook, Instagram na kadi za biashara.</p>
<h2>Ukitaka kubadilisha domain, usipoteze ulichojenga</h2>
<p>Wakati mwingine kubadilisha domain hakuepukiki, kwa mfano umebadilisha jina la biashara au unahama kutoka subdomain ya bure kwenda domain yako. Mwongozo wa Google kuhusu kuhamisha tovuti unashauri:</p>
<ol>
<li><strong>Weka redirect za kudumu (301)</strong> kutoka kila ukurasa wa zamani kwenda ukurasa unaolingana kwenye domain mpya. Google inasema redirect za kudumu hazipotezi nguvu ya ukurasa (PageRank).</li>
<li><strong>Ziache redirect hizo kwa muda mrefu</strong>, kwa kawaida angalau mwaka mmoja.</li>
<li><strong>Tumia Change of Address tool</strong> ndani ya Google Search Console kwa domain ya zamani.</li>
<li><strong>Badilisha links zako</strong> kwenye Google Business Profile, mitandao ya kijamii, email signature na saraka (directories) ulizosajili.</li>
<li><strong>Usiiache domain ya zamani iishe muda.</strong> Ikiisha, redirect zinakufa, na mtu mwingine anaweza kuisajili.</li>
</ol>
<p>Tegemea ranking kubadilika kwa muda wakati Google inasoma upya tovuti. Kwa tovuti ndogo au ya wastani, Google inasema kurasa nyingi huhamia ndani ya wiki chache.</p>
<h2>Sifa za jina zuri la domain kwa biashara yako</h2>
<ul>
<li><strong>Fupi na rahisi kutamka.</strong> Mtu akisikia kwenye redio au simu, aweze kuliandika bila kukuuliza tena.</li>
<li><strong>Linafanana na jina la biashara</strong> lililo kwenye Google Business Profile na mitandao yako.</li>
<li><strong>Halina herufi za kuchanganya</strong>, kama namba badala ya maneno au vistari (-) vingi.</li>
<li><strong>Kiendelezi kinaendana na wateja wako</strong>: .co.tz kwa soko la Tanzania, .com kwa wateja wa nje.</li>
<li><strong>Limesajiliwa kwa jina la biashara yako</strong>, na unajua tarehe yake ya kuisha.</li>
</ul>
<p>Kwa makosa mengine ya kuepuka wakati wa kusajili domain, kama kusahau kuirenew au kuiacha kwenye jina la fundi, soma <a href="/blog/domain-registration-mistakes-tanzania/">5 Domain Registration Mistakes Tanzanian Businesses Make</a>. Kama bado huna tovuti, <a href="/blog/jinsi-ya-kutengeneza-website-tanzania-2026/">Jinsi ya Kutengeneza Website Tanzania 2026</a> inaeleza hatua zote.</p>
<h2>Muhtasari: kipi kinaathiri SEO na kipi hakiathiri</h2>
<table>
<thead>
<tr><th>Jambo</th><th>Linaathiri SEO?</th><th>Ushauri</th></tr>
</thead>
<tbody>
<tr><td>Neno kuu ndani ya domain</td><td>Hapana, hakuna bonasi maalum</td><td>Chagua jina la brand</td></tr>
<tr><td>.co.tz / .tz</td><td>Ndiyo, inaonyesha unalenga Tanzania</td><td>Bora kwa soko la ndani</td></tr>
<tr><td>Umri wa domain</td><td>Hapana</td><td>Usinunue domain kwa sababu ya umri</td></tr>
<tr><td>Historia mbaya ya domain</td><td>Ndiyo, inaweza kukushusha</td><td>Kagua kabla ya kununua iliyotumika</td></tr>
<tr><td>HTTPS</td><td>Ndiyo, ishara ndogo</td><td>Lazima kwa kila tovuti</td></tr>
<tr><td>Kubadilisha domain bila redirect</td><td>Ndiyo, unapoteza nafasi ulizojenga</td><td>Weka 301 kwa angalau mwaka 1</td></tr>
</tbody>
</table>
<h2>Maswali yanayoulizwa mara kwa mara</h2>
<h3>Je, jina la domain linaathiri SEO?</h3>
<p>Kwa kiasi kidogo. Neno kuu ndani ya jina halikupi alama za ziada Google. Kinachosaidia ni kiendelezi kinachoonyesha nchi unayoilenga, HTTPS, historia safi ya domain, na kutumia domain ile ile kwa muda mrefu.</p>
<h3>.co.tz au .com, ipi bora kwa Google Tanzania?</h3>
<p>Kama wateja wako wengi wako Tanzania, .co.tz au .tz ni bora, kwa sababu Google inaichukulia domain ya nchi kama ishara imara kwamba tovuti ni ya Tanzania. Kama unalenga wateja wa nje, kama kwenye utalii, chagua .com.</p>
<h3>Kuna tofauti gani kati ya .tz na .co.tz kwa SEO?</h3>
<p>Zote mbili ni domain za Tanzania, kwa hiyo zote zinaonyesha soko la Tanzania. Tofauti ni zaidi ya mwonekano: .tz ni fupi zaidi, .co.tz inaonyesha wazi kwamba ni kampuni. Chagua moja iwe kuu, nyingine ielekeze kwenye hiyo ukiamua kuzisajili zote.</p>
<h3>Je, nikinunua domain ya zamani nitapanda haraka Google?</h3>
<p>Hapana. Google imesema umri wa domain hauathiri ranking. Domain iliyotumika vibaya zamani inaweza hata kukuletea hasara, kwa hiyo ikague kwanza kwenye Wayback Machine.</p>
<h3>Nikibadilisha domain nitapoteza nafasi yangu Google?</h3>
<p>Si lazima. Ukiweka redirect za kudumu (301) kutoka kila ukurasa wa zamani, ukazitunza kwa angalau mwaka mmoja na kutumia Change of Address tool ya Search Console, nafasi zako nyingi huhamia kwenye domain mpya ndani ya wiki chache.</p>
<h3>Je, vistari (-) kwenye domain vinaharibu SEO?</h3>
<p>Google haijatangaza adhabu kwa vistari. Tatizo lake ni kwa watu: ni vigumu kuitamka na watu husahau kistari. Kama unaweza kupata jina lisilo na kistari, ni bora zaidi.</p>
<h2>Vyanzo</h2>
<ul>
<li>Google Search Central, <a href="https://developers.google.com/search/docs/specialty/international/managing-multi-regional-sites" {EXT}>Managing multi-regional and multilingual sites</a>.</li>
<li>Google Search Central, <a href="https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes" {EXT}>Site moves with URL changes</a>.</li>
<li>Google Search Central, <a href="https://developers.google.com/search/docs/essentials/spam-policies" {EXT}>Spam policies for Google web search</a> (expired domain abuse).</li>
<li>Google Search Central Blog, <a href="https://developers.google.com/search/blog/2014/08/https-as-ranking-signal" {EXT}>HTTPS as a ranking signal</a> (2014).</li>
<li>Search Engine Land, <a href="https://searchengineland.com/keywords-in-generic-top-level-domains-wont-help-you-rank-better-340647" {EXT}>Keywords in generic top-level domains won't help you rank better</a>.</li>
</ul>
<h2>Sajili domain yako na JamiiTek</h2>
<p>Makala hii imeandaliwa na <strong>JamiiTek</strong>, kampuni ya teknolojia ya Dar es Salaam inayosajili domain, kutoa hosting na kutengeneza <a href="/sw/huduma/kutengeneza-website-tanzania/">websites</a> kwa biashara za Kitanzania. Bei zetu za domain kwa mwaka:</p>
<ul>
<li><strong>.co.tz</strong> na <strong>.tz</strong>: TZS 22,000</li>
<li><strong>.com</strong>: TZS 36,000</li>
<li><strong>.org</strong> na <strong>.net</strong>: TZS 30,000</li>
</ul>
<p>Tunaweza pia kukuwekea redirect, SSL, email ya biashara na <a href="/#hosting">hosting</a> kwenye domain hiyo hiyo. <a href="/#domains">Angalia kama jina lako bado lipo</a>, au tuandikie WhatsApp 0750 910 158 tukusaidie kuchagua jina linalofaa.</p>'''

POST = {
    'title': 'Jina la Domain Linaathiri SEO? Ukweli Kuhusu .co.tz, .com na Google',
    'slug': 'jina-la-domain-linaathiri-seo',
    'category_slug': 'tech-business',
    'category_name': 'Tech & Business',
    'excerpt': 'Je, neno kuu kwenye domain linakupandisha Google? .co.tz au .com, ipi bora kwa Tanzania? '
               'Haya ndiyo Google imesema kuhusu jina la domain, umri wake, HTTPS na kubadilisha domain bila '
               'kupoteza nafasi yako.',
    'meta_title': 'Jina la Domain na SEO: .co.tz au .com?',
    'meta_description': 'Je, jina la domain linaathiri SEO? Jua kama .co.tz au .com ni bora kwa Google '
                        'Tanzania, kama umri wa domain unasaidia, na jinsi ya kuhamisha domain salama.',
    'focus_keyword': 'jina la domain na SEO',
    'cover_image': 'https://www.jamiitek.com/static/images/blog/jina-la-domain-na-seo.webp',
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
        ('apps', '0084_clientalbum'),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
