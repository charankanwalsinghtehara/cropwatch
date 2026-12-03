from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta

from intelligence.models import (
    FarmerProfile, Field, FarmerReport, OutbreakCluster, Notification, CropGuidance,
)


class Command(BaseCommand):
    help = "Seed or reseed the clearly marked CropWatch wheat yellow rust demo scenario."

    def handle(self, *args, **options):
        now = timezone.now()
        demo_users = list(User.objects.filter(farmer_profile__is_demo=True))
        demo_users.extend(list(User.objects.filter(username="demo_officer")))
        for user in User.objects.filter(username__startswith="demo-farmer-"):
            if user not in demo_users:
                demo_users.append(user)
        for user in set(demo_users):
            user.delete()
        Field.objects.filter(is_demo=True).delete()
        FarmerReport.objects.filter(is_demo=True).delete()
        OutbreakCluster.objects.filter(is_demo=True).delete()
        Notification.objects.filter(is_demo=True).delete()

        officer, _ = User.objects.get_or_create(username="demo_officer")
        officer.set_password("demo-officer")
        officer.is_staff = True
        officer.save()

        base_lat, base_lon = 30.7049, 76.7189
        offsets = [
            (-0.0040, -0.0050), (-0.0032, -0.0020), (-0.0024, 0.0008),
            (-0.0015, 0.0042), (-0.0004, -0.0048), (0.0005, -0.0012),
            (0.0014, 0.0032), (0.0022, 0.0002), (0.0031, -0.0038),
            (0.0038, 0.0028), (0.0047, -0.0014), (0.0052, 0.0042),
        ]
        reports = []
        for index, (lat_offset, lon_offset) in enumerate(offsets, start=1):
            user = User.objects.create_user(
                username=f"demo-farmer-{index:02d}",
                password="demo-farmer",
            )
            profile = FarmerProfile.objects.create(
                user=user,
                farmer_name=f"Demo Farmer {index:02d}",
                mobile_number=f"900000{index:04d}",
                preferred_language="Punjabi",
                state="Punjab",
                district="Demo District",
                block="Greenfield Block",
                village="Greenfield Agriculture Village",
                is_demo=True,
            )
            lat = base_lat + lat_offset
            lon = base_lon + lon_offset
            ring = [
                [lon - 0.0012, lat - 0.0010],
                [lon + 0.0012, lat - 0.0010],
                [lon + 0.0012, lat + 0.0010],
                [lon - 0.0012, lat + 0.0010],
                [lon - 0.0012, lat - 0.0010],
            ]
            farm = Field.objects.create(
                farmer=user,
                field_name=f"Demo Field {index:02d}",
                crop_type="Wheat",
                boundary_geojson={"type": "Polygon", "coordinates": [ring]},
                calculated_area=round(abs((ring[1][0]-ring[0][0])*(ring[2][1]-ring[1][1]))*123.0, 4),
                is_demo=True,
            )
            report = FarmerReport.objects.create(
                farmer=user,
                farmer_name=profile.farmer_name,
                crop_type="Wheat",
                suspected_issue="Yellow Rust",
                symptoms="Yellow-orange pustules observed on leaves.",
                severity=["low", "moderate", "elevated", "high"][index % 4],
                description="Synthetic demo report for CropWatch presentation. Not a real observation.",
                latitude=lat,
                longitude=lon,
                associated_field=farm,
                verification_status="potential" if index >= 9 else "reported",
                is_demo=True,
                village="Greenfield Agriculture Village",
            )
            report.created_at = now - timedelta(hours=72 - ((index - 1) * 6))
            report.save(update_fields=["created_at"])
            reports.append(report)

        cluster = OutbreakCluster.objects.create(
            crop_type="Wheat",
            suspected_issue="Yellow Rust",
            latitude=base_lat,
            longitude=base_lon,
            report_count=12,
            radius_km=2,
            status="potential",
            is_demo=True,
            village="Greenfield Agriculture Village",
            associated_report_ids=[r.id for r in reports],
            first_report_time=min(r.created_at for r in reports),
            latest_report_time=max(r.created_at for r in reports),
            severity_summary="low, moderate, elevated, high",
        )
        for report in reports:
            if report.farmer_id:
                Notification.objects.create(
                    recipient_id=report.farmer_id,
                    title="DEMO: Potential nearby Wheat Yellow Rust cluster",
                    message="A synthetic potential cluster is active around Greenfield Agriculture Village. Inspect the field and wait for expert review.",
                    notification_type="cluster",
                    is_demo=True,
                    is_read=False,
                    cluster=cluster,
                )
        Notification.objects.create(
            recipient=officer,
            title="DEMO: Officer review requested",
            message="Synthetic Wheat Yellow Rust reports require officer review.",
            notification_type="officer",
            is_demo=True,
            cluster=cluster,
        )
        CropGuidance.objects.get_or_create(
            crop_type="Wheat",
            pest_or_disease="Yellow Rust",
            defaults={
                "symptoms_summary": "Yellow-orange pustules may occur on wheat leaves. Confirm with a local specialist.",
                "prevention": "Use local agricultural extension guidance and record field observations.",
                "monitoring": "Inspect nearby plants and follow district-level advisory guidance.",
                "treatment_guidance": "Consult the local agricultural extension officer; no pesticide dosage is provided.",
                "source": "Indian Council of Agricultural Research - verify current advisory before use",
                "verification_status": "General educational information - expert review required",
            },
        )
        self.stdout.write(self.style.SUCCESS(
            f"Seeded 12 DEMO profiles, fields and reports plus one DEMO cluster ({cluster.id})."
        ))
