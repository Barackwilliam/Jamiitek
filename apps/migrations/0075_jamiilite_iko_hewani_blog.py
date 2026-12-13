"""JamiiLite 5G iko hewani: makala za blog zilizosema "upcoming" / "coming soon"
zinabadilishwa kusema iko hewani na jaribio la bure siku 14.

Inagusa tu makala zenye neno "JamiiLite", na misemo hiyo tu. Haifuti chochote,
na rollback haibadilishi kitu (maandishi ya zamani hayakuwa sahihi tena).
"""
import re

from django.db import migrations

# Nafasi kati ya maneno inaweza kuwa space, mstari mpya au &nbsp;. Tags za HTML
# haziguswi, ili kila tag iliyofunguliwa ibaki na ya kuifunga.
GAP = r'(?:\s|&nbsp;)+'


def _p(phrase):
    return re.compile(GAP.join(re.escape(w) for w in phrase.split()), re.IGNORECASE)


REPLACEMENTS = [
    (_p('register your interest and be notified as soon as JamiiLite 5G launches'),
     'start your free 14-day trial of JamiiLite 5G'),
    (_p('is an upcoming automated'), 'is a live automated'),
    (_p('is coming soon to help'), 'is now live, helping'),
    (_p('5G is coming soon'), '5G is now live'),
]

FIELDS = ['title', 'excerpt', 'body', 'meta_title', 'meta_description']


def fix_text(text):
    for pattern, new in REPLACEMENTS:
        text = pattern.sub(new, text)
    return text


def forwards(apps, schema_editor):
    BlogPost = apps.get_model('apps', 'BlogPost')
    changed = 0
    for post in BlogPost.objects.filter(body__icontains='jamiilite'):
        touched = []
        for f in FIELDS:
            old = getattr(post, f) or ''
            new = fix_text(old)
            if new != old:
                setattr(post, f, new)
                touched.append(f)
        if touched:
            post.save(update_fields=touched + ['updated_at'])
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
        ('apps', '0074_makala_za_kiswahili'),
    ]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
