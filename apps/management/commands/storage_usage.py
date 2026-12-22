"""Pima nafasi ya Supabase Storage na tuma tahadhari ikifika STORAGE_ALERT_PERCENT (80%)."""
from django.core.management.base import BaseCommand

from apps import storage_usage


class Command(BaseCommand):
    help = 'Pima Supabase Storage (bucket zote) na tuma tahadhari ikifika 80%'

    def add_arguments(self, parser):
        parser.add_argument('--no-alert', action='store_true', help='Pima tu, usitume taarifa')
        parser.add_argument('--quiet', action='store_true', help='Bila maandishi')

    def handle(self, *args, **opts):
        data = storage_usage.measure()
        if not data:
            if not opts['quiet']:
                self.stdout.write('Storage haijasanidiwa au haikupimika.')
            return
        level = None if opts['no_alert'] else storage_usage.check_and_alert(data)
        if opts['quiet']:
            return
        self.stdout.write(f"{storage_usage.percent(data)}% · {data['bytes']} bytes · "
                          f"faili {data['files']} · tahadhari: {level or 'hapana'}")
