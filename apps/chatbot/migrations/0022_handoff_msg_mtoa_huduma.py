"""
Ujumbe wa handoff unasema "mtoa huduma" badala ya "mtu wa kweli".

Bot ambazo bado zina ujumbe wa zamani wa default (mmiliki hakuubadilisha)
zinapata ujumbe mpya. Ujumbe ambao mmiliki aliuandika mwenyewe haubadilishwi.
"""
from django.db import migrations, models

OLD = "Nitakupeleka kwa mtu wa kweli sasa hivi. Subiri kidogo..."
NEW = "Nakuunganisha na mtoa huduma wetu sasa hivi. Subiri kidogo..."


def forward(apps, schema_editor):
    BotConfig = apps.get_model('chatbot', 'BotConfig')
    BotConfig.objects.filter(human_handoff_msg=OLD).update(human_handoff_msg=NEW)


def backward(apps, schema_editor):
    BotConfig = apps.get_model('chatbot', 'BotConfig')
    BotConfig.objects.filter(human_handoff_msg=NEW).update(human_handoff_msg=OLD)


class Migration(migrations.Migration):

    dependencies = [
        ('chatbot', '0021_bot_documents'),
    ]

    operations = [
        migrations.AlterField(
            model_name='botconfig',
            name='human_handoff_msg',
            field=models.TextField(
                default=NEW,
                help_text='Message when bot cannot handle and transfers to human'),
        ),
        migrations.RunPython(forward, backward),
    ]
