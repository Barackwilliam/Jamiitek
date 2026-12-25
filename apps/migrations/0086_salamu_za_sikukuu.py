import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('apps', '0085_blog_jina_la_domain_na_seo'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='GreetingSettings',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('mode', models.CharField(choices=[('review', 'Nionyeshe kwanza (natuma nikikubali)'), ('auto', 'Tuma zenyewe siku ikifika')], default='review', max_length=10)),
                ('paused', models.BooleanField(default=False, help_text='Simamisha utumaji wote wa salamu')),
                ('daily_cap', models.PositiveIntegerField(default=200, help_text='Salamu za juu kwa siku (Brevo ya bure: 300 jumla)')),
                ('batch_size', models.PositiveIntegerField(default=30, help_text='Salamu kwa kila mzunguko wa dakika 15')),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={'verbose_name': 'Greeting settings', 'verbose_name_plural': 'Greeting settings'},
        ),
        migrations.CreateModel(
            name='GreetingOptOut',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('email', models.EmailField(max_length=254, unique=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={'verbose_name': 'Greeting opt-out', 'ordering': ['-created_at']},
        ),
        migrations.CreateModel(
            name='HolidayGreeting',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('code', models.CharField(max_length=60, unique=True)),
                ('occasion_key', models.CharField(max_length=40)),
                ('name', models.CharField(max_length=120)),
                ('kind', models.CharField(default='national', max_length=12)),
                ('date', models.DateField(db_index=True)),
                ('subject', models.CharField(max_length=160)),
                ('preheader', models.CharField(blank=True, max_length=200)),
                ('headline', models.CharField(max_length=80)),
                ('subline', models.CharField(blank=True, max_length=120)),
                ('body', models.TextField(help_text='Aya zinatenganishwa na mstari mtupu')),
                ('wish', models.CharField(blank=True, max_length=240)),
                ('copy_source', models.CharField(choices=[('ai', 'AI'), ('written', 'Imeandikwa'), ('edited', 'Imehaririwa')], default='written', max_length=10)),
                ('status', models.CharField(choices=[('draft', 'Inasubiri ukaguzi'), ('approved', 'Imekubaliwa'), ('sending', 'Inatumwa'), ('done', 'Imekamilika'), ('skipped', 'Imerukwa')], db_index=True, default='draft', max_length=10)),
                ('approved_at', models.DateTimeField(blank=True, null=True)),
                ('started_at', models.DateTimeField(blank=True, null=True)),
                ('finished_at', models.DateTimeField(blank=True, null=True)),
                ('sent_count', models.PositiveIntegerField(default=0)),
                ('failed_count', models.PositiveIntegerField(default=0)),
                ('note', models.CharField(blank=True, max_length=300)),
                ('owner_told', models.BooleanField(default=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('approved_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to=settings.AUTH_USER_MODEL)),
            ],
            options={'verbose_name': 'Holiday greeting', 'ordering': ['date']},
        ),
        migrations.CreateModel(
            name='GreetingDelivery',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('email', models.EmailField(max_length=254)),
                ('name', models.CharField(blank=True, help_text='Jina lililotumika kwenye "Dear ..."', max_length=60)),
                ('source', models.CharField(blank=True, max_length=40)),
                ('status', models.CharField(db_index=True, default='sent', max_length=8)),
                ('error', models.CharField(blank=True, max_length=500)),
                ('sent_at', models.DateTimeField(auto_now_add=True, db_index=True)),
                ('greeting', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='deliveries', to='apps.holidaygreeting')),
                ('email_log', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to='apps.emaillog')),
            ],
            options={'ordering': ['-sent_at']},
        ),
        migrations.AddConstraint(
            model_name='greetingdelivery',
            constraint=models.UniqueConstraint(fields=('greeting', 'email'), name='uniq_greeting_email'),
        ),
    ]
