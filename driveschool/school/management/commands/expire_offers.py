"""Expire overdue 15-minute waitlist offers and roll the slot to the next student."""
from django.core.management.base import BaseCommand

from common.clock import now as clock_now
from school import flow as services


class Command(BaseCommand):
    help = "Expire overdue waitlist offers and pass each slot to the next waiting student."

    def handle(self, *args, **options):
        expired = services.sweep_expired_offers(clock_now())
        self.stdout.write(f"expired={len(expired)} ids={[e.id for e in expired]}")
