"""
Dawati la Jamii — mada 3 za changamoto za watu wa Tanzania + rasimu 1 (Jumanne/Ijumaa).

    python manage.py dawati_jamii            # inafanya kazi tu kama leo ni siku yake
    python manage.py dawati_jamii --force    # sasa hivi, siku yoyote
    python manage.py dawati_jamii --ishara   # onyesha ishara tu (bila AI, bila rasimu)

Kwa kawaida inaendeshwa na cron ya /tasks/news/.
"""
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = 'Timu ya blog inatafuta changamoto za jamii na kuandaa mada 3 + rasimu 1'

    def add_arguments(self, parser):
        parser.add_argument('--force', action='store_true', help='Endesha hata kama leo si siku yake')
        parser.add_argument('--ishara', action='store_true', help='Onyesha ishara zilizokusanywa tu')

    def handle(self, *args, **opts):
        from apps import dawati_jamii as dj

        if opts['ishara']:
            for s in dj.gather_signals():
                self.stdout.write(f"[{s['source']}] {s['text']}")
            return
        result = dj.run(force=opts['force'])
        if result['skipped']:
            self.stdout.write(f"Imerukwa: {result['skipped']}")
        for i, t in enumerate(result['topics'], 1):
            self.stdout.write(f"{i}. {t.get('mada')} — {t.get('tatizo')}")
        if result['post']:
            self.stdout.write(self.style.SUCCESS(f"  Rasimu: {result['post'].title}"))
