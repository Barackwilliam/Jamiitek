"""
python manage.py seed_plans

Inaweka vifurushi 4 vya JamiiBot (Bure, Starter, Business, Pro) kwenye database.
Orodha ni ile ile ya migration 0029 — chanzo kimoja cha bei, ili seed hii
isirudishe bei za zamani (5,000 / 10,000 / 15,000) juu ya mpya.
"""
import importlib

from django.core.management.base import BaseCommand
from apps.chatbot.models import SubscriptionPlan


PLANS = importlib.import_module('apps.chatbot.migrations.0029_plan_prices_2027').PLANS


class Command(BaseCommand):
    help = 'Seed subscription plans into the database'

    def handle(self, *args, **options):
        self.stdout.write('Seeding subscription plans...\n')
        created = 0
        updated = 0
        for data in PLANS:
            obj, is_new = SubscriptionPlan.objects.update_or_create(
                slug=data['slug'],
                defaults=data,
            )
            if is_new:
                created += 1
                self.stdout.write(self.style.SUCCESS(f'  ✅ Created: {obj.name} — TZS {obj.price_tzs:,}/month'))
            else:
                updated += 1
                self.stdout.write(f'  ↺  Updated: {obj.name}')

        self.stdout.write(self.style.SUCCESS(
            f'\nDone — {created} created, {updated} updated.'
        ))
        self.stdout.write('\nCurrent plans:')
        SubscriptionPlan.objects.filter(slug='enterprise').update(is_active=False)
        for p in SubscriptionPlan.objects.order_by('sort_order'):
            limit = 'Unlimited' if p.is_unlimited else f'{p.msg_limit:,} msgs'
            self.stdout.write(f'  {p.sort_order}. {p.name:12} TZS {p.price_tzs:>8,}  {limit}')