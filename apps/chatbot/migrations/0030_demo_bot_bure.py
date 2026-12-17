"""
Bot ya demo ya JamiiBot: hakuna tena majaribio ya siku 7 (mmiliki, Des 17 2026).

Bot ya demo (iliyojazwa na demo_seed) ina sentensi mbili zinazosema "siku 7".
Bila hii, bot ingeendelea kuwaambia wageni kuhusu majaribio yasiyokuwepo hadi
mtu aijaze upya (kitendo kinachofuta mazungumzo yake). Inabadilisha maandishi
hayo hayo tu; bot nyingine na maandishi yaliyohaririwa hayaguswi.
"""
from django.db import migrations

DESC_OLD = 'au weka kwenye website kwa mstari mmoja wa code — majaribio ya bure siku 7. '
DESC_NEW = 'au weka kwenye website kwa mstari mmoja wa code — kifurushi cha Bure ni bure, anaboresha akihitaji zaidi. '
FAQ_OLD = 'Kila akaunti mpya inapata siku 7 za Business bure — hakuna kadi inayohitajika.'
FAQ_NEW = ('Kila akaunti mpya inaanza kwenye kifurushi cha Bure, bila kadi, na unaboresha ukihitaji '
           'WhatsApp au jumbe zaidi.')


def forwards(apps, schema_editor):
    BotConfig = apps.get_model('chatbot', 'BotConfig')
    BotFAQ = apps.get_model('chatbot', 'BotFAQ')
    for bot in BotConfig.objects.filter(description__contains=DESC_OLD).only('pk', 'description'):
        BotConfig.objects.filter(pk=bot.pk).update(description=bot.description.replace(DESC_OLD, DESC_NEW))
    for faq in BotFAQ.objects.filter(answer__contains=FAQ_OLD).only('pk', 'answer'):
        BotFAQ.objects.filter(pk=faq.pk).update(answer=faq.answer.replace(FAQ_OLD, FAQ_NEW))


class Migration(migrations.Migration):
    dependencies = [
        ('chatbot', '0029_plan_prices_2027'),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
