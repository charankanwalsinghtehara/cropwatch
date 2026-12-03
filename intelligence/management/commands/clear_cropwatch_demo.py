from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from intelligence.models import FarmerReport, Field, OutbreakCluster, Notification


class Command(BaseCommand):
    help = "Remove only synthetic CropWatch demo users and records."

    def handle(self, *args, **options):
        demo_users = list(User.objects.filter(username__startswith="demo-farmer-"))
        demo_users.extend(list(User.objects.filter(username="demo_officer")))
        demo_users.extend(list(User.objects.filter(farmer_profile__is_demo=True)))
        for user in set(demo_users):
            user.delete()
        Field.objects.filter(is_demo=True).delete()
        FarmerReport.objects.filter(is_demo=True).delete()
        OutbreakCluster.objects.filter(is_demo=True).delete()
        Notification.objects.filter(is_demo=True).delete()
        self.stdout.write(self.style.SUCCESS("Removed CropWatch DEMO records only."))
