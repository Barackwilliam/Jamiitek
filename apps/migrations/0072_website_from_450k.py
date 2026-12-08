"""
Bei ya kuanzia ya website kamili sasa ni TZS 450,000 (mmiliki, Des 2026).

Maandishi yaliyo kwenye database (kadi za Services, hero slides, vifurushi
vya company profile) yalikuwa na bei za zamani; yanabadilishwa hapa ili
yaendane na `WEBSITE_FROM` (apps/profile_brochure.py). Pia JamiiBot "from
TZS 15,000/month" → 5,000 (bei ya kuanzia iliyothibitishwa).
"""
from django.db import migrations

WEBSITE_OLD = ('TZS 150,000', 'Tsh 150,000', 'TSh 150,000', 'TZS 350,000', 'Tsh 350,000', 'TSh 350,000')
BOT_OLD = ('TZS 15,000/month', 'TZS 15,000/mwezi', 'Tsh 15,000/month')


def _fix(text):
    if not text:
        return text
    for old in WEBSITE_OLD:
        text = text.replace(old, old.split(' ')[0] + ' 450,000')
    for old in BOT_OLD:
        text = text.replace(old, old.replace('15,000', '5,000'))
    return text


def forwards(apps, schema_editor):
    Service = apps.get_model('apps', 'Service')
    for s in Service.objects.all():
        changed = False
        for f in ('summary', 'description'):
            old = getattr(s, f, None)
            new = _fix(old)
            if new != old:
                setattr(s, f, new)
                changed = True
        if changed:
            s.save()

    HeroSlide = apps.get_model('apps', 'HeroSlide')
    for h in HeroSlide.objects.all():
        changed = False
        for f in ('eyebrow', 'headline', 'subheadline'):
            old = getattr(h, f)
            new = _fix(old)
            if new != old:
                setattr(h, f, new)
                changed = True
        if changed:
            h.save()

    CompanyProfile = apps.get_model('apps', 'CompanyProfile')
    for p in CompanyProfile.objects.all():
        pk = p.packages or []
        changed = False
        for item in pk:
            if isinstance(item, dict) and str(item.get('name', '')).lower().startswith('custom website') \
                    and str(item.get('price')) in ('350000', '150000'):
                item['price'] = 450000
                changed = True
        if changed:
            p.packages = pk
            p.save(update_fields=['packages'])


class Migration(migrations.Migration):
    dependencies = [('apps', '0071_credentials_vault')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
