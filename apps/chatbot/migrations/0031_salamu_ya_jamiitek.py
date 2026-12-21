"""
Salamu ya bot ya JamiiTek kwenye jamiitek.com (mmiliki, Des 21 2026).

Salamu ya zamani ("Nipo tayari kukusaidia kuhudumia wateja wako 24/7. Unapenda
kujua kuhusu nini?") ilimwongelesha kila mgeni kama mmiliki wa biashara, wakati
wageni wengi wanataka website, app, mfumo au WiFi. Inabadilisha salamu ya bot ya
JamiiTek yenye maneno hayo tu; bot za wateja na salamu zilizohaririwa hazijaguswa.
"""
from django.db import migrations

OLD_WORDS = 'kuhudumia wateja wako'
NEW = ('Karibu JamiiTek! 👋 Mimi ni *JamiiBot*, msaidizi wa JamiiTek. Tunatengeneza websites, '
       'apps za simu, mifumo ya biashara, chatbot za WhatsApp na WiFi ya JamiiLite. '
       'Nikusaidie nini leo?')


def forwards(apps, schema_editor):
    BotConfig = apps.get_model('chatbot', 'BotConfig')
    BotConfig.objects.filter(business_name__icontains='jamiitek',
                             greeting_msg__icontains=OLD_WORDS).update(greeting_msg=NEW)


class Migration(migrations.Migration):
    dependencies = [
        ('chatbot', '0030_demo_bot_bure'),
    ]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
