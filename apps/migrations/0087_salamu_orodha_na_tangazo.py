import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('apps', '0086_salamu_za_sikukuu'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='greetingsettings',
            name='promo',
            field=models.CharField(choices=[('rotate', 'JamiiBot na JamiiLite kwa zamu'), ('jamiibot', 'JamiiBot tu'), ('jamiilite', 'JamiiLite tu'), ('off', 'Bila tangazo')], default='rotate', help_text='Tangazo dogo chini ya salamu', max_length=10),
        ),
        migrations.CreateModel(
            name='GreetingContact',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('email', models.EmailField(max_length=254, unique=True)),
                ('name', models.CharField(blank=True, max_length=120)),
                ('is_active', models.BooleanField(default=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('added_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to=settings.AUTH_USER_MODEL)),
            ],
            options={'verbose_name': 'Greeting contact', 'ordering': ['-created_at']},
        ),
    ]
