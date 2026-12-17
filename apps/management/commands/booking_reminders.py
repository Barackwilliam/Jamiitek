"""
Kumbusho za miadi za JamiiBot (apps/chatbot/appointments.send_reminders).

    Ndani ya saa 24 kabla ya miadi, mteja wa WhatsApp anapata kumbusho moja.
    Hakuna kumbusho usiku (21:00–08:00); mzunguko unaofuata utalituma.
"""
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Kumbusha wateja kuhusu miadi yao ya kesho/leo"

    def add_arguments(self, parser):
        parser.add_argument('--quiet', action='store_true')

    def handle(self, *args, **opts):
        from apps.chatbot.appointments import send_reminders
        sent = send_reminders()
        if not opts['quiet']:
            self.stdout.write(f"Kumbusho za miadi: {sent}")
