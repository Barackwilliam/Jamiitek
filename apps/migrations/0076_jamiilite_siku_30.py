"""JamiiLite 5G: majaribio bure ni siku 30 (kama wifi.jamiitek.co.tz inavyosema), kisha
TZS 10,000 kwa mwezi. Huduma ya JamiiLite na makala za blog zilisema siku 14.

Inabadilisha misemo hiyo tu kwenye huduma ya JamiiLite na makala zenye neno
"JamiiLite", na kuweka link ya kujisajili kwenye makala. Rollback haibadilishi kitu.
"""
import re

from django.db import migrations

SIGNUP = 'https://wifi.jamiitek.co.tz/jisajili/'
GAP = r'(?:\s|&nbsp;)+'


def _p(phrase):
    return re.compile(GAP.join(re.escape(w) for w in phrase.split()), re.IGNORECASE)


SERVICE_FIXES = [
    (_p('start free for 14 days'), 'start free for 30 days'),
    (_p('try it free for 14 days'), 'try it free for 30 days, then it costs TZS 10,000 a month'),
]

BLOG_FIXES = [
    # Makala ya Kiingereza ya MikroTik WiFi (migration 0075)
    (_p('to start your free 14-day trial of JamiiLite 5G.'),
     f'to <a href="{SIGNUP}" target="_blank" rel="noopener">start your free 30-day trial of JamiiLite 5G</a>.'),
    # Makala ya Kiswahili ya biashara ya WiFi (migration 0074)
    (_p('kuitumia <strong>bure kwa siku 14</strong>, uone jinsi wateja wako wanavyonunua kabla ya kuamua.'),
     'kuitumia <strong>bure kwa siku 30</strong>, uone jinsi wateja wako wanavyonunua kabla ya kuamua. '
     f'Baada ya hapo ni TZS 10,000 kwa mwezi. <a href="{SIGNUP}" target="_blank" rel="noopener">'
     'Jisajili hapa</a>.'),
]


def fix(text, fixes):
    for pattern, new in fixes:
        text = pattern.sub(new, text)
    return text


def forwards(apps, schema_editor):
    Service = apps.get_model('apps', 'Service')
    for svc in Service.objects.filter(service_type__icontains='jamiilite'):
        touched = []
        for f in ('summary', 'description'):
            old = getattr(svc, f) or ''
            new = fix(old, SERVICE_FIXES)
            if new != old:
                setattr(svc, f, new)
                touched.append(f)
        if touched:
            svc.save(update_fields=touched)

    BlogPost = apps.get_model('apps', 'BlogPost')
    changed = 0
    for post in BlogPost.objects.filter(body__icontains='jamiilite'):
        new = fix(post.body, BLOG_FIXES)
        if new != post.body:
            post.body = new
            post.save(update_fields=['body', 'updated_at'])
            changed += 1
    if changed:
        try:
            from django.core.cache import cache
            try:
                cache.incr('blog:ver')
            except ValueError:
                cache.set('blog:ver', 2, None)
        except Exception:
            pass


class Migration(migrations.Migration):

    dependencies = [
        ('apps', '0075_jamiilite_iko_hewani_blog'),
    ]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
