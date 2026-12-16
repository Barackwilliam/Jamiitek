"""
Makala ya Kiswahili: "WhatsApp imedukuliwa? Jinsi ya kuirudisha" (SEO), iliyoombwa na mmiliki (16 Des 2026).

Inajibu maswali ya watu waliodukuliwa WhatsApp: kurudisha kwa code ya SMS, PIN ya two-step
usiyoijua (Verify another way, siku 7, Reset account), kupunguza madhara, laini iliyoibiwa au
SIM swap, ukweli kuhusu "tuma email WhatsApp wakuzimie", kufunga milango baada ya kuirudisha
na utapeli wa "nimekutumia code kimakosa". Hatua zote zimehakikiwa kwenye kurasa za msaada za
WhatsApp (faq.whatsapp.com 1131652977717250, 1007324800132703, 506595211487528,
2183055648554771, 1920866721452534, 1428782138011916, 1095301557782068). Hadithi ya Juma ni
mfano na makala inasema hivyo wazi.

Sehemu ya "Maswali yanayoulizwa mara kwa mara" (h2 + h3/p) inasomwa na apps/blog_seo.py
na kugeuzwa FAQPage schema. Picha kuu: static/images/blog/whatsapp-imedukuliwa-jinsi-ya-kuirudisha.webp.

Haifuti wala kubadilisha makala iliyopo: slug ikiwepo tayari, inarukwa.
"""
from django.db import migrations
from django.utils import timezone

WA_HACKED = 'https://faq.whatsapp.com/1131652977717250'
EXT = 'target="_blank" rel="noopener"'

BODY = f'''<p><em>Hadithi hii ni mfano uliotungwa kutokana na visa halisi ambavyo Watanzania wengi hupitia kila siku. Hatua zote zimehakikiwa kwenye kurasa rasmi za msaada za WhatsApp.</em></p>
<blockquote><strong>Kwa ufupi:</strong> Fungua WhatsApp, ingia kwa namba yako na uweke code ya tarakimu 6 utakayoipata kwa SMS. Hiyo inamtoa kila aliyeingia kwenye akaunti yako. Ukiombwa PIN usiyoijua, jaribu <strong>Verify another way</strong> au subiri siku 7. Code ya WhatsApp usimpe mtu yeyote, hata rafiki.</blockquote>
<h2>Usiku ule nilipomtumia "rafiki" code</h2>
<p>Naitwa Juma, nauza nguo Kariakoo. WhatsApp kwangu sio ya kuchati tu, ndiyo duka langu la pili. Wateja wangu wote wako huko, na kila siku napokea oda kupitia WhatsApp.</p>
<p>Ilikuwa Jumamosi usiku. Nikapokea SMS yenye code ya WhatsApp ya tarakimu sita. Sikuielewa, nikaipotezea. Dakika mbili baadaye, Mama Asha wa kikundi chetu cha kikoba akaniandikia WhatsApp: "Samahani ndugu yangu, nimekutumia code yangu kimakosa. Naomba unitumie haraka, ni dharura."</p>
<p>Nilimwamini, ni mtu ninayemfahamu miaka mingi. Nikamtumia. Baada ya dakika tano WhatsApp yangu ikajitoa yenyewe, na skrini ikasema namba yangu imesajiliwa kwenye kifaa kingine.</p>
<p>Saa moja baadaye dada yangu akanipigia: "Juma, umeniomba elfu hamsini kwa M-Pesa? Nimeshakutumia." Hapo ndipo nilipoelewa. Akaunti ya Mama Asha ilikuwa imeshadukuliwa kwanza, na tapeli alikuwa akitumia namba yake kuwanasa watu wake. Sasa alikuwa ndani ya WhatsApp yangu, akiwaomba wateja na ndugu zangu pesa kwa jina langu.</p>
<p>Siku saba zilizofuata nilijifunza mengi kuhusu WhatsApp kuliko miaka yote niliyoitumia. Ndiyo sababu nimeandika haya.</p>
<h2>Dalili kwamba WhatsApp yako imedukuliwa</h2>
<ul>
<li>WhatsApp inajitoa yenyewe na kuonyesha ujumbe kama <strong>"Your phone number was registered with WhatsApp on a new device"</strong> au "You have been logged out".</li>
<li>Unapokea SMS yenye code ya WhatsApp ambayo hukuiomba.</li>
<li>Marafiki wanakuambia umewatumia ujumbe ambao hukuuandika, hasa wa kuomba pesa.</li>
<li>Ukiangalia <strong>Linked Devices</strong> unaona kompyuta au kivinjari usichokijua.</li>
</ul>
<h2>Hatua ya kwanza: irudishe WhatsApp kwa code ya SMS</h2>
<p>Hii ndiyo njia pekee ya kumtoa mtu aliyeingia kwenye akaunti yako. WhatsApp wenyewe wanasema kubadilisha password hakumtoi mtu aliyekwisha ingia. Unahitaji simu yenye laini yenye namba yako ileile ya WhatsApp.</p>
<ol>
<li>Fungua WhatsApp. Kama imekutoa, gusa <strong>Log back in</strong>, kisha <strong>Continue</strong>. Kama umeifuta, ipakue upya na uanze kujisajili.</li>
<li>Ukiombwa, andika namba yako kamili ukianza na +255, kisha gusa <strong>Next</strong> na <strong>OK</strong>.</li>
<li>Andika code ya tarakimu 6 utakayoipata kwa SMS au kwa simu ya sauti.</li>
</ol>
<p>Ukiweka code hiyo, kila kifaa kilichokuwa ndani ya WhatsApp yako kinatolewa mara moja, pamoja na simu ya tapeli. Na hata ukiombwa PIN usiyoijua (nimeeleza hapa chini), WhatsApp wanasema mtu aliye ndani anatolewa pale pale unapoweka code ya SMS.</p>
<p>Kitu kimoja kilinipa amani: WhatsApp wanasema ujumbe huhifadhiwa kwenye simu yako na umesimbwa (end-to-end encrypted), kwa hiyo mtu anayejisajili kwa namba yako kwenye simu nyingine hawezi kusoma mazungumzo yako ya zamani.</p>
<h2>Ukiombwa PIN au password ya two-step ambayo hujawahi kuweka</h2>
<p>Hiki ndicho kilichonitokea. Nilipoweka code ya SMS, WhatsApp ikaniomba PIN ya tarakimu sita. Mimi sikuwahi kuweka PIN. Tapeli ndiye aliyeiweka ili nisirudi haraka.</p>
<p>Usiogope. Hivi ndivyo WhatsApp wanavyoshauri:</p>
<ul>
<li><strong>Jaribu njia nyingine ya kuthibitisha.</strong> Kwenye skrini ya PIN au password gusa <strong>Verify another way</strong>, chagua email, SMS au simu ya sauti, kisha weka code utakayopokea. Hii inasaidia zaidi kama email yako ilikuwa imeunganishwa na WhatsApp kabla.</li>
<li><strong>Kama huna PIN, subiri siku 7 kisha ujaribu tena.</strong> Kwangu hii ndiyo iliyofanya kazi. Siku ya saba niliingia tena kwa code ya SMS, na WhatsApp ikaniruhusu bila PIN.</li>
<li><strong>Reset account.</strong> Baada ya siku chache, kitufe cha kuweka upya akaunti hufunguka kupitia <strong>Verify another way</strong> kisha <strong>See more</strong>. Fahamu kwamba hatua hii haiwezi kurudishwa. Kama ni chini ya siku 30 tangu ulipoingia WhatsApp mara ya mwisho, utapoteza ujumbe uliokuja tangu hapo, ila profile inabaki. Kama ni zaidi ya siku 30, ujumbe na profile vinafutwa kabisa.</li>
</ul>
<p>Kumbuka pia kwamba WhatsApp inahamia kutoka PIN ya tarakimu 6 kwenda password. Kwa hiyo unaweza kuona neno "password" badala ya "PIN". Ni kitu kilekile.</p>
<h2>Wakati unasubiri: punguza madhara</h2>
<p>Siku hizo saba ndizo hatari zaidi, kwa sababu watu wako bado wanaweza kudanganywa. Haya ndiyo niliyofanya:</p>
<ol>
<li><strong>Niliwaonya watu kwa njia nyingine.</strong> SMS, simu, Facebook na Instagram: "WhatsApp yangu imedukuliwa, msitume pesa yoyote kwa ujumbe unaodai ni mimi." Niliwaomba marafiki waandike hivyo kwenye magroup ninayoshiriki. WhatsApp wenyewe wanashauri kuwaambia familia na marafiki kwa sababu tapeli anaweza kukuiga kwenye chats na magroup.</li>
<li><strong>Sikuripoti akaunti yangu kwa WhatsApp mapema.</strong> Inashangaza, lakini WhatsApp wanasema ukiripoti akaunti uliyodukuliwa unayotaka kuirudisha, wanaweza kuifungia kwa kuvunja masharti, na ukapoteza akaunti au data zako. Wanashauri ujaribu kuirudisha kwanza.</li>
<li><strong>Dada yangu alitoa taarifa polisi</strong> na kwa mtandao wake wa simu kuhusu pesa aliyotuma, akiwa na namba iliyopokea pesa na muda wa muamala. Kama pesa imetumwa, fanya hivyo haraka iwezekanavyo.</li>
</ol>
<h2>Kama simu au laini yako imeibiwa (au SIM swap)</h2>
<p>Kama hata SMS ya code haikufikii kwa sababu simu au laini haipo, tatizo ni laini kwanza:</p>
<ol>
<li>Nenda ofisi ya mtandao wako (Vodacom, Airtel, Yas au Halotel) haraka, waombe wafunge laini yako.</li>
<li>Omba laini mpya yenye namba ileile, iwashe na uiweke kwenye simu.</li>
<li>Fungua WhatsApp na ujisajili upya kwa code ya SMS. Simu iliyoibiwa inatolewa kwenye akaunti yako moja kwa moja.</li>
</ol>
<p>WhatsApp wanasema haiwezekani kurudisha akaunti bila laini yenye namba ileile. Kuna akaunti chache zinazoweza kuthibitishwa kwa email iliyokuwa imeshathibitishwa kabla. Pia kufunga laini peke yake hakuitoi WhatsApp kwenye vifaa vingine. Lazima ujisajili upya.</p>
<p>Kama laini yako ilikufa ghafla bila sababu na baadaye WhatsApp ikakutoa, huenda kuna mtu alifanya SIM swap kwa jina lako. Nenda kwa mtandao wako mara moja.</p>
<h2>Ukweli kuhusu "tuma email WhatsApp wakuzimie akaunti"</h2>
<p>Makala nyingi mtandaoni, za Kiswahili na Kiingereza, bado zinashauri kutuma email kwa WhatsApp ili wakuzimie akaunti. Kurasa za sasa za msaada za WhatsApp zinasema wazi kwamba <strong>WhatsApp hawawezi kukuzimia akaunti</strong> kwa sababu hawana njia ya kuthibitisha kuwa wewe ndiye mwenye namba. Pia hawawezi kukuambia nani aliingia kwenye akaunti yako, saa ngapi au akiwa wapi.</p>
<p>Kwa hiyo usipoteze muda ukisubiri jibu la email. Njia inayofanya kazi ni kujisajili upya kwa code ya SMS kama nilivyoeleza juu.</p>
<h2>Baada ya kuirudisha: funga milango yote</h2>
<p>Nilipoirudisha siku ya saba, kabla ya kumjibu mteja yeyote nilifanya haya:</p>
<ol>
<li><strong>Niliwasha two-step verification.</strong> Kwenye Android: vitone vitatu juu, kisha <strong>Settings &gt; Account &gt; Two-step verification</strong>, washa, tengeneza password imara, weka email unayoitumia. Kwenye iPhone, iko pia ndani ya <strong>Settings &gt; Account</strong>.</li>
<li><strong>Niliongeza email kwenye akaunti.</strong> WhatsApp wanasema email inakusaidia kurudisha akaunti hata bila SMS au simu ya sauti.</li>
<li><strong>Niliangalia Linked Devices.</strong> Vitone vitatu, kisha <strong>Linked Devices</strong>. Kila kifaa usichokijua, kiguse kisha <strong>Log Out</strong>.</li>
<li><strong>Niliwasha app lock na chat lock</strong> kwa chats muhimu, ili mtu akishika simu yangu asifungue kila kitu.</li>
<li><strong>Niliweka password ya voicemail</strong> kwenye laini yangu. WhatsApp wanashauri hivi kwa sababu code ya simu ya sauti inaweza kuishia kwenye voicemail.</li>
</ol>
<blockquote>Muhimu kuliko yote: <strong>code ya WhatsApp na password yako usimpe mtu yeyote</strong>, hata ndugu, hata anayesema ni wa WhatsApp au wa mtandao wa simu.</blockquote>
<h2>Utapeli wa WhatsApp unaotumika sana Tanzania</h2>
<ul>
<li><strong>"Nimekutumia code kimakosa."</strong> Ndiyo iliyonipata mimi. Mara nyingi inatoka kwa namba ya mtu unayemjua, kwa sababu yeye amedukuliwa tayari. Hakuna mtu anayeweza kukutumia code yake kimakosa. Code ikija kwako, ni ya akaunti yako.</li>
<li><strong>"Mimi ni wa WhatsApp" au "wa Vodacom/Airtel".</strong> Wanakuambia akaunti yako itafungwa usipothibitisha code. Ni uongo.</li>
<li><strong>"Nitumie haraka, nina dharura."</strong> Rafiki akikuomba pesa WhatsApp ghafla, mpigie simu ya kawaida kwanza usikie sauti yake.</li>
<li><strong>Link za zawadi na ofa.</strong> "Umeshinda simu", "bando la bure". Usibonyeze. Zinaweza kukupeleka kwenye ukurasa wa kuiba taarifa zako.</li>
<li><strong>Simu yako mikononi mwa mtu mwingine.</strong> Mtu akishika simu yako dakika moja anaweza kuscan QR ya WhatsApp Web akasoma chats zako kwenye kompyuta yake. Ndiyo maana Linked Devices ni ya kuangalia mara kwa mara.</li>
</ul>
<p>Ukitaka kusoma maelekezo ya WhatsApp yenyewe kwa Kiingereza, yapo hapa: <a href="{WA_HACKED}" {EXT}>How to recover a compromised account</a>.</p>
<h2>Maswali yanayoulizwa mara kwa mara</h2>
<h3>WhatsApp yangu imedukuliwa, nifanye nini kwanza?</h3>
<p>Fungua WhatsApp, ingia kwa namba yako na uweke code ya tarakimu 6 utakayoipata kwa SMS. Hii inatoa kila kifaa kilichokuwa ndani ya akaunti yako, pamoja na cha aliyekudukua. Kisha waonye watu wako kwa SMS au simu wasitume pesa.</p>
<h3>Nimeombwa PIN ya two-step ambayo sijawahi kuweka, nifanyeje?</h3>
<p>Huenda aliyekudukua ndiye aliyeiweka. Jaribu Verify another way (email, SMS au simu ya sauti). Kama haifanyi kazi, subiri siku 7 kisha ujaribu tena. Hata kabla ya hapo, aliyeingia anatolewa ukiweka code ya SMS.</p>
<h3>Itachukua muda gani kurudisha WhatsApp iliyodukuliwa?</h3>
<p>Kama hakuna PIN, dakika chache tu baada ya kupata code ya SMS. Kama tapeli aliweka PIN, unaweza kusubiri hadi siku 7.</p>
<h3>Aliyedukua WhatsApp yangu anaweza kusoma chats zangu za zamani?</h3>
<p>Kwa mujibu wa WhatsApp, hapana. Ujumbe wa zamani umehifadhiwa kwenye simu yako na umesimbwa, kwa hiyo mtu anayejisajili kwa namba yako kwenye simu nyingine hauoni.</p>
<h3>Naweza kurudisha WhatsApp bila laini yangu?</h3>
<p>Kwa kawaida hapana. Unahitaji laini yenye namba ileile. Nenda ofisi ya mtandao wako waifunge laini ya zamani na wakupe mpya yenye namba ileile. Akaunti chache zilizokuwa na email iliyothibitishwa zinaweza kuthibitishwa kwa email.</p>
<h3>Nikituma email WhatsApp watazima akaunti yangu?</h3>
<p>WhatsApp wanasema hawawezi kukuzimia akaunti kwa sababu hawawezi kuthibitisha kuwa wewe ndiye mwenye namba. Njia inayofanya kazi ni kujisajili upya kwa code ya SMS.</p>
<h3>Nimepokea code ya WhatsApp bila kuiomba, nifanyeje?</h3>
<p>Usimpe mtu yeyote wala usibonyeze link yoyote. Mtu anajaribu kusajili namba yako. Washa two-step verification mara moja ili asiweze kuingia hata akiipata code.</p>
<h3>Rafiki ameniandikia kuwa amenitumia code kimakosa, ni kweli?</h3>
<p>Karibu kila mara ni utapeli, na mara nyingi rafiki huyo amedukuliwa tayari. Code ikija kwenye simu yako ni ya akaunti yako. Mpigie simu ya kawaida umwambie WhatsApp yake imedukuliwa.</p>
<h3>Nitajuaje kama kuna mtu anatumia WhatsApp yangu kupitia WhatsApp Web?</h3>
<p>Gusa vitone vitatu, kisha Linked Devices. Ukiona kompyuta au kivinjari usichokijua, kiguse kisha Log Out.</p>
<h3>Ujumbe "Your phone number was registered with WhatsApp on a new device" una maana gani?</h3>
<p>Kuna mtu amesajili namba yako kwenye simu nyingine. Kama si wewe, fuata hatua zinazoonekana kwenye skrini na ujisajili upya kwa code ya SMS mara moja.</p>
<h2>Unahitaji msaada zaidi?</h2>
<p>Makala hii imeandaliwa na <strong>JamiiTek</strong>, kampuni ya teknolojia ya Dar es Salaam inayotengeneza <a href="/sw/huduma/kutengeneza-website-tanzania/">websites</a>, <a href="/sw/huduma/kutengeneza-app-tanzania/">apps</a> na <a href="/sw/huduma/chatbot-ya-whatsapp-tanzania/">chatbot za WhatsApp</a> kwa biashara za Kitanzania. Kama biashara yako inategemea WhatsApp kama ya Juma, soma pia <a href="/blog/chatbot-ya-whatsapp-ni-nini/">Chatbot ya WhatsApp ni Nini? Jinsi Inavyofanya Kazi na Bei Yake Tanzania</a>, au jaribu <a href="/bot/">JamiiBot</a>, inayowajibu wateja wako WhatsApp mchana na usiku. Una swali au unahitaji kuelekezwa hatua kwa hatua? Tuandikie WhatsApp <strong>0750 910 158</strong> au email <strong>info@jamiitek.com</strong>. Shiriki makala hii kwenye magroup yako: mtu mmoja akiijua mapema, wengi wanaokolewa.</p>'''

POST = {
    'title': 'WhatsApp Yangu Ilidukuliwa: Jinsi Nilivyoirudisha Hatua kwa Hatua',
    'slug': 'whatsapp-imedukuliwa-jinsi-ya-kuirudisha',
    'category_slug': 'tech-business',
    'category_name': 'Tech & Business',
    'excerpt': 'WhatsApp yako imedukuliwa? Hadithi ya mfano inayoeleza jinsi ya kuirudisha kwa code ya SMS, '
               'cha kufanya ukiombwa PIN usiyoijua, kulinda watu wako wasitapeliwe, na jinsi ya kujikinga '
               'na utapeli wa "nimekutumia code kimakosa".',
    'meta_title': 'WhatsApp Imedukuliwa? Jinsi ya Kuirudisha Hatua kwa Hatua',
    'meta_description': 'WhatsApp yako imedukuliwa? Irudishe kwa code ya SMS, jua cha kufanya ukiombwa PIN '
                        'usiyoijua, na jikinge na utapeli wa "nimekutumia code kimakosa".',
    'focus_keyword': 'WhatsApp imedukuliwa',
    'cover_image': 'https://www.jamiitek.com/static/images/blog/whatsapp-imedukuliwa-jinsi-ya-kuirudisha.webp',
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
        ('apps', '0077_blog_find_my_iphone'),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
