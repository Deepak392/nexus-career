from django.core.management.base import BaseCommand
from django.utils import timezone
from zoneinfo import ZoneInfo
from apps.opportunities import radar
from apps.opportunities.models import RadarListing


class Command(BaseCommand):
    help = "Refresh authorized 2027 RSS drafts, expire jobs and deliver opted-in alerts."

    def handle(self, *args, **options):
        now = timezone.now()
        RadarListing.objects.filter(status="PUBLISHED", deadline__lte=now).update(status="ARCHIVED")
        radar.notify(radar.active(), digest=6 <= now.astimezone(ZoneInfo("Asia/Kolkata")).hour < 12)
        if radar.enabled():
            self.stdout.write(f"Imported {radar.sync()} drafts")
        else:
            self.stdout.write("RSS disabled pending permission")
