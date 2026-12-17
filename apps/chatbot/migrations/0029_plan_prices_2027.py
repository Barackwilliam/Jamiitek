"""
Vifurushi vipya vya JamiiBot (Desemba 2026): Bure, 1,000, 5,000, 10,000.

Kama 0012: Render free haina Shell, kwa hiyo bei zinawekwa kwa data
migration inayojiendesha wakati wa deploy.

- `free` (mpya)     0/=      jumbe 250
- `mwanzo` (mpya)   1,000/=  jumbe 1,500
- `basic`           5,000/=  jumbe 7,000   (ilikuwa 5,000)
- `pro`             10,000/= jumbe 15,000  (ilikuwa 10,000)
Bei za dola kwa wateja wa nje ya Tanzania: Bure, $2, $5, $10.

- `enterprise`      15,000/= haiuzwi tena (is_active=False). Wateja walio nayo
                    wanaibaki nayo hadi wabadilishe wenyewe — bei yao na
                    jumbe zisizo na kikomo hazibadiliki.

Wateja wanaolipa 5,000 na 10,000 wanabaki na bei ile ile, ila wanapata
jumbe zaidi. Kila mteja aliyepo anapata msimbo wa rufaa.
"""
import secrets

from django.db import migrations


PLANS = [
    {'slug': 'free', 'price_usd': 0, 'name': 'Free', 'price_tzs': 0, 'msg_limit': 250, 'max_services': 5,
     'features': ['250 messages / month', 'Website chat', '1 bot, 1 agent',
                  'JamiiBot icon and "Powered by JamiiBot"'],
     'sort_order': 0, 'is_active': True},
    {'slug': 'mwanzo', 'price_usd': 2, 'name': 'Starter', 'price_tzs': 1000, 'msg_limit': 1500, 'max_services': 10,
     'features': ['1,500 messages / month', 'Your own icon or logo', 'Your colours',
                  'Remove "Powered by JamiiBot"', 'Tickets', 'Visitors'],
     'sort_order': 1, 'is_active': True},
    {'slug': 'basic', 'price_usd': 5, 'name': 'Business', 'price_tzs': 5000, 'msg_limit': 7000, 'max_services': 20,
     'features': ['7,000 messages / month', 'Everything in Starter', 'WhatsApp',
                  'One inbox for WhatsApp and website', 'Contacts and CSV', 'Tags', 'Quick replies',
                  'Product catalogue and orders'],
     'sort_order': 2, 'is_active': True},
    {'slug': 'pro', 'price_usd': 10, 'name': 'Pro', 'price_tzs': 10000, 'msg_limit': 15000, 'max_services': 50,
     'features': ['15,000 messages / month', 'Everything in Business', '3 bots', 'Many agents',
                  'Deals', 'Reports', 'Appointments with WhatsApp reminders'],
     'sort_order': 3, 'is_active': True},
]


def forwards(apps, schema_editor):
    Plan = apps.get_model('chatbot', 'SubscriptionPlan')
    for data in PLANS:
        Plan.objects.update_or_create(slug=data['slug'], defaults=data)
    Plan.objects.filter(slug='enterprise').update(is_active=False, sort_order=9)

    Client = apps.get_model('chatbot', 'ChatbotClient')
    used = set()
    for c in Client.objects.filter(referral_code=''):
        code = secrets.token_hex(4).upper()
        while code in used:
            code = secrets.token_hex(4).upper()
        used.add(code)
        c.referral_code = code
        c.save(update_fields=['referral_code'])


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('chatbot', '0028_plans_tiers'),
    ]

    operations = [
        migrations.RunPython(forwards, noop),
    ]
