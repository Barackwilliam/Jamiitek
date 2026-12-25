from django.db import migrations, models


def both(apps, schema_editor):
    apps.get_model('apps', 'GreetingSettings').objects.filter(promo='rotate').update(promo='both')


class Migration(migrations.Migration):

    dependencies = [('apps', '0087_salamu_orodha_na_tangazo')]

    operations = [
        migrations.AlterField(
            model_name='greetingsettings',
            name='promo',
            field=models.CharField(choices=[('both', 'JamiiBot kwanza, kisha JamiiLite'), ('jamiibot', 'JamiiBot tu'), ('jamiilite', 'JamiiLite tu'), ('off', 'Bila tangazo')], default='both', help_text='Tangazo dogo chini ya salamu', max_length=10),
        ),
        migrations.RunPython(both, migrations.RunPython.noop),
    ]
