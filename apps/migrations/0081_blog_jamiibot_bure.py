"""
Makala "chatbot-ya-whatsapp-ni-nini": hakuna tena majaribio ya siku 7 (mmiliki, Des 17 2026).

Usajili mpya unaanza kwenye kifurushi cha Bure moja kwa moja, na mteja anaboresha
akihitaji WhatsApp au jumbe zaidi. Makala pia ilikuwa na bei za zamani (5,000 /
10,000 / 15,000) — sasa ni Bure / 1,000 / 5,000 / 10,000 (chatbot 0029).

Inabadilisha maandishi yale yale tu ya migration 0074. Kama mmiliki ameshaihariri
makala na maandishi hayo hayapo, sehemu hiyo inarukwa bila kugusa chochote.
"""
import re

from django.db import migrations

SLUG = 'chatbot-ya-whatsapp-ni-nini'

STEP_OLD = ('<li><strong>Fungua akaunti</strong> kwa dakika mbili. Hakuna kadi wala M-Pesa inayohitajika kwa '
            'majaribio.</li>')
STEP_NEW = ('<li><strong>Fungua akaunti</strong> kwa dakika mbili. Kifurushi cha Bure hakihitaji kadi wala '
            'M-Pesa.</li>')

PRICES_NEW = (
    '<h2>Bei za JamiiBot</h2>\n'
    '<table>\n<thead>\n<tr>\n<th>Kifurushi</th>\n<th>Bei kwa mwezi</th>\n<th>Jumbe kwa mwezi</th>\n</tr>\n</thead>\n'
    '<tbody>\n'
    '<tr>\n<td>Bure</td>\n<td>TZS 0</td>\n<td>250 (chat ya website)</td>\n</tr>\n'
    '<tr>\n<td>Starter</td>\n<td>TZS 1,000</td>\n<td>1,500</td>\n</tr>\n'
    '<tr>\n<td>Business</td>\n<td>TZS 5,000</td>\n<td>7,000 (pamoja na WhatsApp)</td>\n</tr>\n'
    '<tr>\n<td>Pro</td>\n<td>TZS 10,000</td>\n<td>15,000</td>\n</tr>\n'
    '</tbody>\n</table>\n'
    '<p>Kila akaunti mpya inaanza kwenye <strong>kifurushi cha Bure</strong>, bila kadi wala M-Pesa, na '
    'kinabaki bure. Ukihitaji WhatsApp au jumbe zaidi, unaboresha wakati wowote. Hakuna pesa inayokatwa '
    'yenyewe. Unaweza kulipa kwa M-Pesa, Tigo Pesa, Airtel Money, benki au kadi.</p>\n'
)
PRICES_RE = re.compile(r'<h2>Bei za JamiiBot</h2>\n.*?Hakuna pesa inayokatwa '
                       r'yenyewe\. Unaweza kulipa kwa M-Pesa, Tigo Pesa, Airtel Money au benki\.</p>\n', re.S)

CTA_OLD = '<a href="/bot/">anza majaribio ya siku 7 bure</a> leo.</p>'
CTA_NEW = '<a href="/bot/">anza bure</a> leo.</p>'


def forwards(apps, schema_editor):
    BlogPost = apps.get_model('apps', 'BlogPost')
    post = BlogPost.objects.filter(slug=SLUG).first()
    if not post:
        return
    body = post.body
    body = body.replace(STEP_OLD, STEP_NEW)
    body = PRICES_RE.sub(lambda m: PRICES_NEW, body, count=1)
    body = body.replace(CTA_OLD, CTA_NEW)
    if body != post.body:
        BlogPost.objects.filter(pk=post.pk).update(body=body)


class Migration(migrations.Migration):
    dependencies = [
        ('apps', '0080_alter_pesapaltransaction_purpose'),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
