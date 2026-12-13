"""
Makala 3 za kwanza za Kiswahili za blog (SEO), zilizoombwa na mmiliki (Des 2026).

Mada zinajibu maswali halisi ya wateja na hazirudii makala zilizopo:
bei ya website Tanzania, chatbot ya WhatsApp ni nini, na jinsi ya kuanza
biashara ya WiFi hotspot. Bei zote zinatoka apps/profile_brochure.py,
apps/domain_checker.py na vifurushi vya JamiiBot (Des 2026).

Haifuti wala kubadilisha makala iliyopo: slug ikiwepo tayari, inarukwa.
Rasimu (Markdown) ziko kwenye folder ya project: jamiitek-seo/makala-za-kiswahili/.
"""
from django.db import migrations
from django.utils import timezone

POSTS = [{'body': '<p>"Website ni bei gani?" Hili ndilo swali la kwanza tunaloulizwa karibu kila siku. Jibu fupi ni '
          'kwamba inategemea aina ya website unayohitaji. Jibu refu ndilo lililo kwenye makala hii: bei '
          'halisi, gharama zinazojirudia kila mwaka, na mambo ya kuuliza kabla hujalipa mtu yeyote.</p>\n'
          '<p>Kama bado hujaamua jinsi ya kuanza, soma kwanza <a '
          'href="/blog/jinsi-ya-kutengeneza-website-tanzania-2026/">mwongozo wetu wa kutengeneza website '
          'Tanzania</a>. Makala hii inahusu pesa tu.</p>\n'
          '<h2>Aina tatu za website na bei zake</h2>\n'
          '<h3>1. Website ya template: kuanzia TZS 180,000</h3>\n'
          '<p>Hii ni website yenye muundo wa kitaalamu ulio tayari. Tunaweka jina la biashara yako, picha, '
          'huduma na bei zako, na inakuwa hewani ndani ya siku chache.</p>\n'
          '<ul>\n'
          '<li><strong>Malipo:</strong> TZS 180,000 mara moja.</li>\n'
          '<li><strong>Hosting:</strong> bure mwaka wa kwanza, kisha TZS 15,000 kwa mwezi ukiendelea kuihost '
          'kwetu.</li>\n'
          '<li><strong>Ukihost kwingine:</strong> ukinunua template na kuipeleka kwenye hosting yako '
          'mwenyewe, hulipi ada ya hosting kwetu.</li>\n'
          '</ul>\n'
          '<p>Inafaa duka, saluni, mgahawa, fundi au mtu yeyote anayetaka kuonekana Google haraka bila '
          'gharama kubwa. Unaweza kupanda kwenda website kamili wakati wowote.</p>\n'
          '<h3>2. Website kamili (custom): kuanzia TZS 450,000</h3>\n'
          '<p>Hii inabuniwa kwa ajili ya brand yako peke yake. Inafaa simu, inaweza kuwa kwa Kiswahili na '
          'Kiingereza, imeandaliwa kwa Google (SEO), na inakuja na dashboard ya kubadilisha maandishi, picha '
          'na bei wewe mwenyewe.</p>\n'
          '<p>Inachukua wiki mbili hadi nne, kutegemea idadi ya kurasa na vitu unavyotaka.</p>\n'
          '<h3>3. Mfumo maalum: kuanzia TZS 500,000</h3>\n'
          '<p>Hapa hatuzungumzii website ya kujitangaza tu, bali mfumo unaofanya kazi yako: mfumo wa shule, '
          'mikopo, stoo au booking, wenye dashboards, ripoti, ankara na malipo ya simu. Unachukua wiki mbili '
          'hadi sita. Mifumo mikubwa zaidi tunaipangia bei baada ya mazungumzo mafupi.</p>\n'
          '<h2>Gharama zinazojirudia kila mwaka</h2>\n'
          '<p>Watu wengi wanaangalia bei ya kutengeneza tu, kisha wanashangaa mwaka wa pili. Kila website '
          'ina gharama mbili za kudumu:</p>\n'
          '<ul>\n'
          '<li><strong>Domain (jina la website):</strong> .co.tz na .tz ni TZS 22,000 kwa mwaka, na .com ni '
          'TZS 36,000 kwa mwaka. Unaweza kuangalia kama jina unalotaka liko wazi kwenye <a '
          'href="/domain-check/">ukurasa wetu wa kuangalia domain</a>.</li>\n'
          '<li><strong>Hosting (mahali website inapokaa):</strong> kwa website ya template iliyohostiwa '
          'kwetu ni bure mwaka wa kwanza, kisha TZS 15,000 kwa mwezi.</li>\n'
          '</ul>\n'
          '<h3>Mfano wa hesabu: website ya template yenye .co.tz</h3>\n'
          '<table>\n'
          '<thead>\n'
          '<tr>\n'
          '<th></th>\n'
          '<th>Mwaka wa kwanza</th>\n'
          '<th>Mwaka wa pili</th>\n'
          '</tr>\n'
          '</thead>\n'
          '<tbody>\n'
          '<tr>\n'
          '<td>Website ya template</td>\n'
          '<td>180,000</td>\n'
          '<td>0</td>\n'
          '</tr>\n'
          '<tr>\n'
          '<td>Hosting</td>\n'
          '<td>0 (bure)</td>\n'
          '<td>180,000 (15,000 × 12)</td>\n'
          '</tr>\n'
          '<tr>\n'
          '<td>Domain .co.tz</td>\n'
          '<td>22,000</td>\n'
          '<td>22,000</td>\n'
          '</tr>\n'
          '<tr>\n'
          '<td><strong>Jumla</strong></td>\n'
          '<td><strong>TZS 202,000</strong></td>\n'
          '<td><strong>TZS 202,000</strong></td>\n'
          '</tr>\n'
          '</tbody>\n'
          '</table>\n'
          '<p>Kwa hiyo website ya template yenye domain yako mwenyewe inagharimu takriban TZS 17,000 kwa '
          'mwezi ukigawanya kwa mwaka mzima.</p>\n'
          '<h2>Kwa nini bei zinatofautiana sana sokoni?</h2>\n'
          '<p>Utakuta mtu mmoja anasema website ni 100,000 na mwingine milioni tatu. Tofauti huwa inatokana '
          'na mambo haya:</p>\n'
          '<ul>\n'
          '<li><strong>Idadi ya kurasa</strong> na kama kila ukurasa unabuniwa upya au unatumia muundo ulio '
          'tayari.</li>\n'
          '<li><strong>Lugha mbili.</strong> Website ya Kiswahili na Kiingereza ni kazi zaidi ya lugha '
          'moja.</li>\n'
          '<li><strong>Malipo mtandaoni</strong> kwa M-Pesa, Tigo Pesa, Airtel Money au kadi.</li>\n'
          '<li><strong>Dashboard</strong> ya kubadilisha maudhui mwenyewe bila kumpigia fundi.</li>\n'
          '<li><strong>Nani anahost na kwa muda gani.</strong> Bei ndogo sana mara nyingi haina hosting ya '
          'uhakika, na website inazimika baada ya miezi michache.</li>\n'
          '</ul>\n'
          '<h2>Maswali 5 ya kuuliza kabla hujalipa</h2>\n'
          '<ol>\n'
          '<li><strong>Domain itasajiliwa kwa jina la nani?</strong> Inapaswa kuwa jina la biashara yako, si '
          'la fundi.</li>\n'
          '<li><strong>Nitalipa kiasi gani mwaka wa pili?</strong> Uliza bei ya hosting na domain baada ya '
          'mwaka wa kwanza.</li>\n'
          '<li><strong>Website itafanya kazi vizuri kwenye simu?</strong> Wateja wako wengi wataiona kwenye '
          'simu.</li>\n'
          '<li><strong>Nitaweza kubadilisha bei na picha mwenyewe?</strong></li>\n'
          '<li><strong>Itakuwa hewani lini?</strong> Pata tarehe kabla ya kulipa.</li>\n'
          '</ol>\n'
          '<h2>Ipi ikufae?</h2>\n'
          '<ul>\n'
          '<li><strong>Unaanza au bajeti ni ndogo:</strong> website ya template.</li>\n'
          '<li><strong>Unataka kuonekana tofauti na washindani:</strong> website kamili.</li>\n'
          '<li><strong>Unataka kupunguza kazi za karatasi au Excel:</strong> mfumo maalum.</li>\n'
          '</ul>\n'
          '<p>Ukitaka bei kamili ya website yako, angalia <a '
          'href="/sw/huduma/kutengeneza-website-tanzania/">huduma yetu ya kutengeneza website Tanzania</a> '
          'au tuandikie WhatsApp kwa 0750 910 158. Tutakueleza gharama zote, za mwaka wa kwanza na wa pili, '
          'kabla hujalipa chochote.</p>',
  'category_name': 'Web Development',
  'category_slug': 'web-development',
  'excerpt': 'Website inagharimu kiasi gani Tanzania mwaka 2026? Tunaeleza bei halisi za website ya '
             'template, website kamili na mifumo maalum, gharama za domain na hosting, na unacholipia kila '
             'mwaka.',
  'focus_keyword': 'bei ya website Tanzania',
  'meta_description': 'Website inagharimu kiasi gani Tanzania? Bei za template, website kamili na mifumo, '
                      'gharama za domain na hosting, na maswali ya kuuliza kabla ya kulipa.',
  'meta_title': 'Bei ya Website Tanzania 2026: Gharama Halisi | JamiiTek',
  'slug': 'bei-ya-website-tanzania-2026',
  'title': 'Bei ya Website Tanzania 2026: Gharama Halisi na Unacholipia'},
 {'body': '<p>Kama una biashara, unajua hali hii: simu inalia saa nne usiku, mteja anauliza "bei gani?", na '
          'wewe umechoka au umelala. Asubuhi unamjibu, lakini ameshanunua kwingine. Chatbot ya WhatsApp '
          'imetengenezwa kutatua tatizo hili hasa.</p>\n'
          '<h2>Chatbot ya WhatsApp ni nini?</h2>\n'
          '<p>Ni programu iliyounganishwa na namba yako ya WhatsApp inayowajibu wateja yenyewe, kwa kutumia '
          'taarifa za biashara yako. Mteja anaandika kama anavyoandika kawaida, na bot inamjibu papo hapo, '
          'hata usiku wa manane au siku ya sikukuu.</p>\n'
          '<p>Haibadilishi namba yako. Wateja wanaendelea kukuandikia kwenye namba ileile wanayoijua.</p>\n'
          '<h2>Inafanyaje kazi?</h2>\n'
          '<ol>\n'
          '<li><strong>Unaipa taarifa za biashara yako:</strong> huduma, bidhaa, bei, saa za kazi na maswali '
          'ambayo wateja huuliza mara kwa mara.</li>\n'
          '<li><strong>Mteja anaandika WhatsApp:</strong> kwa Kiswahili, Kiingereza au mchanganyiko, kama '
          'wengi wanavyoandika.</li>\n'
          '<li><strong>Bot inajibu kutoka kwenye taarifa ulizoweka:</strong> inaeleza bei, inapendekeza '
          'huduma, inatoa maelekezo.</li>\n'
          '<li><strong>Mteja akihitaji mtu, mazungumzo yanakuja kwako:</strong> unaweza kuchukua mazungumzo '
          'yoyote na kujibu mwenyewe wakati wowote.</li>\n'
          '</ol>\n'
          '<p>Kwa hiyo bot haichukui nafasi yako. Inashughulikia maswali yanayojirudia, wewe unashughulikia '
          'wateja walio tayari kununua.</p>\n'
          '<h2>Biashara gani zinafaidika zaidi?</h2>\n'
          '<p>Biashara yoyote inayopokea maswali mengi yanayofanana WhatsApp, kwa mfano:</p>\n'
          '<ul>\n'
          '<li><strong>Maduka na wauzaji wa mtandaoni:</strong> "Mna size gani? Mnaleta mpaka wapi?"</li>\n'
          '<li><strong>Hoteli, lodge na kampuni za utalii:</strong> "Chumba ni bei gani? Safari ya siku tatu '
          'inagharimu kiasi gani?"</li>\n'
          '<li><strong>Shule na vyuo:</strong> "Ada ni kiasi gani? Usajili unafunguliwa lini?"</li>\n'
          '<li><strong>Saluni, kliniki na huduma za miadi:</strong> "Mnafungua saa ngapi? Naweza kuja '
          'kesho?"</li>\n'
          '</ul>\n'
          '<h2>Jinsi ya kuweka JamiiBot (takriban dakika 9)</h2>\n'
          '<p><a href="/bot/">JamiiBot</a> ni chatbot ya WhatsApp iliyotengenezwa Tanzania, inayoelewa na '
          'kujibu kwa Kiswahili na Kiingereza. Kuiweka ni hatua nne:</p>\n'
          '<ol>\n'
          '<li><strong>Fungua akaunti</strong> kwa dakika mbili. Hakuna kadi wala M-Pesa inayohitajika kwa '
          'majaribio.</li>\n'
          '<li><strong>Ieleze bot biashara yako:</strong> ipe jina, orodhesha unachouza, bei zako na maswali '
          'ya kawaida ya wateja.</li>\n'
          '<li><strong>Unganisha WhatsApp kwa QR code:</strong> fungua WhatsApp kwenye simu ya biashara, '
          'nenda Linked devices, kisha scan QR code inayoonekana kwenye kifaa kingine. Huhitaji akaunti ya '
          'Meta wala kusubiri idhini.</li>\n'
          '<li><strong>Iko hewani:</strong> bot inaanza kujibu wateja, na kila mazungumzo yanaonekana kwenye '
          'dashboard yako.</li>\n'
          '</ol>\n'
          '<p>Kumbuka tu kwamba simu yako ya biashara inapaswa kuwa hewani angalau mara moja kila siku 14, '
          'ili WhatsApp isiondoe muunganisho.</p>\n'
          '<h2>Bei za JamiiBot</h2>\n'
          '<table>\n'
          '<thead>\n'
          '<tr>\n'
          '<th>Kifurushi</th>\n'
          '<th>Bei kwa mwezi</th>\n'
          '<th>Ujumbe kwa mwezi</th>\n'
          '</tr>\n'
          '</thead>\n'
          '<tbody>\n'
          '<tr>\n'
          '<td>Starter</td>\n'
          '<td>TZS 5,000</td>\n'
          '<td>5,000</td>\n'
          '</tr>\n'
          '<tr>\n'
          '<td>Business</td>\n'
          '<td>TZS 10,000</td>\n'
          '<td>10,000</td>\n'
          '</tr>\n'
          '<tr>\n'
          '<td>Enterprise</td>\n'
          '<td>TZS 15,000</td>\n'
          '<td>Bila kikomo</td>\n'
          '</tr>\n'
          '</tbody>\n'
          '</table>\n'
          '<p>Kila bot mpya inapata <strong>siku 7 za majaribio bure</strong>, na inafanya kazi kikamilifu '
          'katika kipindi hicho. Siku 7 zikiisha unachagua kifurushi au unaacha. Hakuna pesa inayokatwa '
          'yenyewe. Unaweza kulipa kwa M-Pesa, Tigo Pesa, Airtel Money au benki.</p>\n'
          '<h2>Maswali yanayoulizwa mara kwa mara</h2>\n'
          '<p><strong>Bot itajibu vibaya na kuniharibia wateja?</strong>\n'
          'Bot inajibu kutoka kwenye taarifa ulizoiwekea. Ndiyo maana ni muhimu kuweka bei na maelezo sahihi '
          'tangu mwanzo. Tumeandika pia kuhusu <a '
          'href="/blog/5-common-whatsapp-bot-mistakes-how-jamiitek-fixes-them/">makosa 5 ya kawaida ya bot '
          'za WhatsApp na jinsi tunavyoyaepuka</a>.</p>\n'
          '<p><strong>Nitaweza kujibu mwenyewe pia?</strong>\n'
          'Ndiyo. Unaweza kuchukua mazungumzo yoyote, na bot inakuachia pale mteja anapohitaji mtu.</p>\n'
          '<p><strong>Inaelewa Kiswahili cha mtaani?</strong>\n'
          'Ndiyo. JamiiBot inasoma na kujibu kwa Kiswahili na Kiingereza, jinsi wateja wanavyoandika '
          'kawaida.</p>\n'
          '<h2>Anza leo</h2>\n'
          '<p>Kama unapoteza wateja kwa sababu hukuwahi kuwajibu kwa wakati, chatbot ya WhatsApp ni njia '
          'rahisi na nafuu ya kuziba pengo hilo. Soma zaidi kuhusu <a '
          'href="/sw/huduma/chatbot-ya-whatsapp-tanzania/">chatbot ya WhatsApp kwa biashara Tanzania</a>, au '
          '<a href="/bot/">anza majaribio ya siku 7 bure</a> leo.</p>',
  'category_name': 'Chatbots',
  'category_slug': 'chatbots',
  'excerpt': 'Chatbot ya WhatsApp ni nini na inafanyaje kazi kwa biashara ndogo Tanzania? Tunaeleza kwa '
             'lugha rahisi jinsi inavyowajibu wateja kwa Kiswahili, jinsi ya kuiweka, na bei za kila mwezi.',
  'focus_keyword': 'chatbot ya WhatsApp',
  'meta_description': 'Chatbot ya WhatsApp inawajibu wateja wako kwa Kiswahili mchana na usiku. Jifunze '
                      'inavyofanya kazi, jinsi ya kuiweka kwa dakika chache, na bei zake.',
  'meta_title': 'Chatbot ya WhatsApp ni Nini? Inavyofanya Kazi | JamiiTek',
  'slug': 'chatbot-ya-whatsapp-ni-nini',
  'title': 'Chatbot ya WhatsApp ni Nini? Jinsi Inavyofanya Kazi na Bei Yake Tanzania'},
 {'body': '<p>Watu wengi mtaani wanahitaji intaneti ya uhakika lakini hawawezi kununua bando kubwa kila '
          'siku. Ukiwa na intaneti nzuri na eneo lenye watu, unaweza kuwauzia WiFi kwa muda mfupi, kama saa '
          'moja au siku moja. Hii ndiyo biashara ya WiFi hotspot.</p>\n'
          '<p>Makala hii inaeleza jinsi ya kuianza hatua kwa hatua. Kama tayari una WiFi na unataka kuona '
          'sekta zinazofaidika zaidi, soma pia <a '
          'href="/blog/turn-your-mikrotik-wifi-into-revenue-across-5-industries/">makala yetu kuhusu '
          'biashara 5 zinazopata kipato kwa WiFi ya MikroTik</a> (kwa Kiingereza).</p>\n'
          '<h2>Biashara ya WiFi hotspot ni nini?</h2>\n'
          '<p>Unanunua intaneti kubwa ya uhakika, kisha unaigawa kwa wateja wengi kwa vifurushi vidogo. '
          'Mteja analipa, anapata vocha, na anaunganishwa kwa muda aliolipia tu. Muda ukiisha, anakatwa '
          'mwenyewe.</p>\n'
          '<h2>Hatua 1: Chagua eneo lenye watu wanaokaa muda mrefu</h2>\n'
          '<p>Wateja bora wa WiFi ni watu wanaokaa sehemu moja kwa muda: wanafunzi kwenye hosteli, wapangaji '
          'kwenye nyumba za kupanga, wateja kwenye migahawa na vijiwe, wafanyabiashara sokoni, na wageni '
          'kwenye lodge. Anza na eneo moja unalolijua vizuri.</p>\n'
          '<h2>Hatua 2: Pata vifaa sahihi</h2>\n'
          '<ul>\n'
          '<li><strong>Chanzo cha intaneti cha uhakika:</strong> hiki ndicho kiini cha biashara yako. '
          'Intaneti ikikatika mara kwa mara, wateja wataacha kununua.</li>\n'
          '<li><strong>Router ya MikroTik:</strong> inasimamia wateja wote, vocha na muda wa kila '
          'mmoja.</li>\n'
          '<li><strong>Access points (antena):</strong> zinapeleka mtandao mbali zaidi, kufikia vyumba au '
          'nyumba za jirani.</li>\n'
          '<li><strong>Mfumo wa kuuza (billing):</strong> unaopokea malipo, kutoa vocha na kumkata mteja '
          'muda ukiisha.</li>\n'
          '</ul>\n'
          '<h2>Hatua 3: Panga vifurushi vinavyoeleweka</h2>\n'
          '<p>Wateja wanapenda kuchagua haraka. Anza na vifurushi vitatu au vinne tu, kwa mfano saa moja, '
          'siku moja, wiki moja na mwezi mmoja. Kifurushi kidogo cha bei rahisi kinamsaidia mteja mpya '
          'kujaribu bila hofu, na wengi hurudi kununua vikubwa zaidi.</p>\n'
          '<p>Weka pia kikomo cha kasi kwa kila kifurushi, ili mtu mmoja anayepakua video asimalize intaneti '
          'ya wote.</p>\n'
          '<h2>Hatua 4: Ondoa usumbufu wa pesa taslimu na password</h2>\n'
          '<p>Hapa ndipo biashara nyingi za WiFi zinapokwama. Kukaa kaunta ukiuza vocha za karatasi '
          'kunachosha, na password moja ikishirikiwa, watu kumi wanatumia kifurushi cha mtu mmoja.</p>\n'
          '<p><a href="/sw/huduma/mfumo-wa-wifi-hotspot-tanzania/">JamiiLite 5G</a> imetengenezwa kwa ajili '
          'ya wenye router za MikroTik kutatua hili:</p>\n'
          '<ul>\n'
          '<li><strong>Malipo kwa simu:</strong> mteja anachagua kifurushi na kulipa kwa simu yake. Hakuna '
          'haja ya mtu kukaa kaunta.</li>\n'
          '<li><strong>Vocha zinatoka zenyewe:</strong> vocha inatengenezwa malipo yakiingia tu, na muda na '
          'kasi yake.</li>\n'
          '<li><strong>Hakuna kushirikiana password:</strong> kila vocha inafanya kazi kwenye idadi ya vifaa '
          'unayoruhusu tu.</li>\n'
          '<li><strong>Kukatwa muda ukiisha:</strong> hakuna anayetumia zaidi ya alicholipia.</li>\n'
          '<li><strong>Ona na washa upya router ukiwa mbali:</strong> unaangalia router zipi ziko hewani '
          'kupitia dashboard.</li>\n'
          '</ul>\n'
          '<h2>Makosa 4 ya kuepuka</h2>\n'
          '<ol>\n'
          '<li><strong>Kuuza zaidi ya uwezo wa intaneti yako.</strong> Wateja wakiwa wengi kuliko intaneti '
          'inavyoweza kubeba, kila mtu anapata mtandao wa polepole na analalamika.</li>\n'
          '<li><strong>Kutoweka kikomo cha kasi</strong> kwa kila kifurushi.</li>\n'
          '<li><strong>Kutoa password moja kwa wote.</strong> Unapoteza mapato bila kujua.</li>\n'
          '<li><strong>Kutoangalia router zako.</strong> Router ikizimika usiku na hujui, unapoteza mauzo ya '
          'usiku mzima.</li>\n'
          '</ol>\n'
          '<p>Kabla ya kupanua biashara kwenda maeneo mengi, ni vizuri pia kuuliza TCRA kama biashara yako '
          'inahitaji leseni.</p>\n'
          '<h2>Anza bila hatari</h2>\n'
          '<p>Huna haja ya kulipa chochote ili kujaribu. Unaweza kufungua akaunti ya JamiiLite 5G na '
          'kuitumia <strong>bure kwa siku 14</strong>, uone jinsi wateja wako wanavyonunua kabla ya kuamua. '
          'Soma zaidi kuhusu <a href="/sw/huduma/mfumo-wa-wifi-hotspot-tanzania/">mfumo wa kuuza WiFi kwa '
          'MikroTik</a> au tuandikie WhatsApp kwa 0750 910 158.</p>',
  'category_name': 'WiFi Hotspot',
  'category_slug': 'wifi-hotspot',
  'excerpt': 'Unataka kuuza WiFi mtaani kwako kwa saa, siku au wiki? Mwongozo huu unaeleza vifaa '
             'unavyohitaji, jinsi ya kupanga vifurushi, jinsi wateja wanavyolipa kwa simu na makosa ya '
             'kuepuka.',
  'focus_keyword': 'biashara ya WiFi hotspot',
  'meta_description': 'Mwongozo wa kuanza biashara ya kuuza WiFi kwa vocha Tanzania: vifaa unavyohitaji, '
                      'kupanga vifurushi, malipo kwa simu na makosa ya kuepuka.',
  'meta_title': 'Jinsi ya Kuanza Biashara ya WiFi Hotspot Tanzania | JamiiTek',
  'slug': 'jinsi-ya-kuanza-biashara-ya-wifi-hotspot-tanzania',
  'title': 'Jinsi ya Kuanza Biashara ya Kuuza WiFi (Hotspot) Tanzania kwa Vocha'}]


def forwards(apps, schema_editor):
    BlogPost = apps.get_model('apps', 'BlogPost')
    BlogCategory = apps.get_model('apps', 'BlogCategory')
    BlogAuthor = apps.get_model('apps', 'BlogAuthor')
    author = BlogAuthor.objects.filter(slug='william-chipindi').first()
    now = timezone.now()
    created = False
    for p in POSTS:
        if BlogPost.objects.filter(slug=p['slug']).exists():
            continue
        cat, _ = BlogCategory.objects.get_or_create(
            slug=p['category_slug'], defaults={'name': p['category_name']})
        BlogPost.objects.create(
            title=p['title'], slug=p['slug'], category=cat, excerpt=p['excerpt'],
            body=p['body'], meta_title=p['meta_title'], meta_description=p['meta_description'],
            focus_keyword=p['focus_keyword'], author=author,
            author_name=author.name if author else 'JamiiTek',
            status='published', published_at=now)
        created = True
    if created:
        # Orodha ya blog iko kwenye cache: ongeza toleo ili makala mpya zionekane papo hapo.
        try:
            from django.core.cache import cache
            try:
                cache.incr('blog:ver')
            except ValueError:
                cache.set('blog:ver', 2, None)
        except Exception:
            pass


def backwards(apps, schema_editor):
    # Hatufuti makala (huenda zimehaririwa admin). Zifute kwa mkono ukitaka.
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('apps', '0073_client_feedback'),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
