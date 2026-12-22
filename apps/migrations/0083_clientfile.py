import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("apps", "0082_blog_pin_pattern_password"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="ClientFile",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=160)),
                ("kind", models.CharField(choices=[("utalii", "Picha za utalii"), ("logo", "Logo"), ("kazi", "Kazi / design"), ("picha", "Picha nyingine"), ("hati", "Hati / nyaraka"), ("nyingine", "Nyingine")], db_index=True, default="picha", max_length=12)),
                ("client_name", models.CharField(blank=True, db_index=True, max_length=120, verbose_name="Mteja")),
                ("tags", models.CharField(blank=True, max_length=200)),
                ("notes", models.TextField(blank=True)),
                ("path", models.CharField(max_length=255)),
                ("thumb_path", models.CharField(blank=True, max_length=255)),
                ("original_name", models.CharField(max_length=200)),
                ("content_type", models.CharField(max_length=100)),
                ("size", models.PositiveBigIntegerField(default=0)),
                ("original_size", models.PositiveBigIntegerField(default=0)),
                ("width", models.PositiveIntegerField(blank=True, null=True)),
                ("height", models.PositiveIntegerField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("uploaded_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to=settings.AUTH_USER_MODEL)),
            ],
            options={"verbose_name": "Client file", "ordering": ["-created_at", "-id"]},
        ),
    ]
