"""
Makala ya iPhone (0077): kichwa na slug mpya, kwa ombi la mmiliki (16 Des 2026).

Kichwa: "Jinsi Ilivyokuwa Baada ya Kupoteza iPhone Yangu". Link ya zamani
/blog/find-my-iphone-on-au-off-jinsi-ya-kuangalia/ inapata 301 kwenda mpya
(apps/blog_views.py OLD_SLUGS). Maneno "Find My iPhone" yanabaki kwenye
meta title, meta description na mwanzo wa makala kwa ajili ya Google.
"""
from django.db import migrations

OLD = 'find-my-iphone-on-au-off-jinsi-ya-kuangalia'
NEW = 'jinsi-ilivyokuwa-baada-ya-kupoteza-iphone-yangu'


def forwards(apps, schema_editor):
    BlogPost = apps.get_model('apps', 'BlogPost')
    if BlogPost.objects.filter(slug=NEW).exists():
        return
    post = BlogPost.objects.filter(slug=OLD).first()
    if not post:
        return
    post.slug = NEW
    post.title = 'Jinsi Ilivyokuwa Baada ya Kupoteza iPhone Yangu'
    post.meta_title = 'Jinsi Ilivyokuwa Baada ya Kupoteza iPhone Yangu (Find My iPhone)'
    post.save()
    try:
        from django.core.cache import cache
        try:
            cache.incr('blog:ver')
        except ValueError:
            cache.set('blog:ver', 2, None)
    except Exception:
        pass


def backwards(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('apps', '0078_blog_whatsapp_imedukuliwa'),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
