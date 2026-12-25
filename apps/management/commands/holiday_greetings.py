"""Salamu za sikukuu (apps/greetings.py): andaa zinazokaribia + tuma kundi moja.

    python manage.py holiday_greetings            # kama ratiba (kila dakika 15)
    python manage.py holiday_greetings --dry      # wapokeaji kwa chanzo na salamu zilizopo, bila kutuma
"""
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = 'Andaa salamu za sikukuu zinazokaribia na tuma kundi moja la zilizokubaliwa'

    def add_arguments(self, parser):
        parser.add_argument('--dry', action='store_true', help='Onyesha tu, usitume')
        parser.add_argument('--quiet', action='store_true')

    def handle(self, *args, **opts):
        from apps import greetings
        from apps.models import HolidayGreeting
        if opts['dry']:
            people = greetings.recipients()
            self.stdout.write(f'Wapokeaji: {len(people)} {greetings.counts_by_source(people)}')
            for g in HolidayGreeting.objects.exclude(status__in=('done', 'skipped')):
                self.stdout.write(f'  {g.code}: {g.get_status_display()} ({g.date})')
            return
        made, sent = greetings.run()
        if not opts['quiet'] or made or sent:
            self.stdout.write(f'Salamu: {made} zimeandaliwa, {sent} zimetumwa')
