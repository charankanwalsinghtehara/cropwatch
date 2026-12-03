from django.test import TestCase
from django.urls import reverse

from .models import FarmerReport, Field, OutbreakCluster


class CropWatchApiTests(TestCase):
    def test_create_report_persists(self):
        response = self.client.post(reverse("reports_api"), {
            "crop_type": "Wheat",
            "suspected_issue": "Yellow Rust",
            "severity": "moderate",
            "latitude": "30.7049",
            "longitude": "76.7189",
            "client_key": "test-report-key",
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(FarmerReport.objects.count(), 1)

    def test_duplicate_client_key_is_not_persisted_twice(self):
        payload = {
            "crop_type": "Wheat",
            "suspected_issue": "Yellow Rust",
            "severity": "low",
            "latitude": "30.7049",
            "longitude": "76.7189",
            "client_key": "same-key",
        }
        first = self.client.post(reverse("reports_api"), payload)
        second = self.client.post(reverse("reports_api"), payload)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 200)
        self.assertTrue(second.json()["duplicate"])
        self.assertEqual(FarmerReport.objects.count(), 1)

    def test_field_rejects_open_polygon(self):
        response = self.client.post(
            reverse("fields_api"),
            data={"field_name": "Test", "boundary": {"type": "Polygon", "coordinates": [[[76.7, 30.7], [76.71, 30.7], [76.71, 30.71]]]}},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Field.objects.count(), 0)

    def test_demo_seed_creates_twelve_reports_and_cluster(self):
        response = self.client.post(reverse("seed_demo"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(FarmerReport.objects.filter(is_demo=True).count(), 12)
        self.assertEqual(OutbreakCluster.objects.filter(is_demo=True).count(), 1)

    def test_registration_creates_authenticated_user(self):
        response = self.client.post(
            reverse("register_api"),
            data={"username": "farmer1", "farmer_name": "Test Farmer", "mobile_number": "9999999999", "password": "secure-password", "confirm_password": "secure-password"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["authenticated"])

    def test_registration_falls_back_to_mobile_when_username_is_blank(self):
        response = self.client.post(
            reverse("register_api"),
            data={"username": "", "farmer_name": "Mobile Farmer", "mobile_number": "8888888888", "password": "secure-password", "confirm_password": "secure-password"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["authenticated"])
        self.assertEqual(response.json()["username"], "8888888888")

    def test_field_detail_can_be_deleted(self):
        field = Field.objects.create(
            field_name="Delete me",
            crop_type="Wheat",
            boundary_geojson={"type": "Polygon", "coordinates": [[[76.7, 30.7], [76.71, 30.7], [76.71, 30.71], [76.7, 30.7]]]},
        )
        response = self.client.delete(reverse("field_detail_api", args=[field.id]))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Field.objects.filter(id=field.id).exists())

    def test_officer_review_requires_staff(self):
        report = FarmerReport.objects.create(
            crop_type="Wheat", suspected_issue="Yellow Rust", severity="moderate",
            latitude=30.7, longitude=76.7,
        )
        response = self.client.post(
            reverse("review_report", args=[report.id]),
            data={"action": "verify"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)

    def test_crop_scan_without_image_is_rejected(self):
        response = self.client.post(reverse("crop_scans_api"), {"crop_type": "Wheat"})
        self.assertEqual(response.status_code, 400)

    def test_satellite_endpoint_reports_tile_availability_and_honest_ndvi_status(self):
        field = Field.objects.create(
            field_name="Sat field",
            crop_type="Wheat",
            boundary_geojson={"type": "Polygon", "coordinates": [[[76.7, 30.7], [76.71, 30.7], [76.71, 30.71], [76.7, 30.7]]]},
        )
        response = self.client.get(reverse("satellite_api", args=[field.id]))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["satellite_available"])
        self.assertIn("NDVI", response.json()["notice"])

    def test_ai_analyze_requires_authentication(self):
        response = self.client.post(reverse("ai_analyze"), {})
        self.assertEqual(response.status_code, 401)

    def test_ai_analyze_requires_image(self):
        from django.contrib.auth.models import User
        self.client.force_login(User.objects.create_user("aiuser", password="secure-password"))
        response = self.client.post(reverse("ai_analyze"), {})
        self.assertEqual(response.status_code, 400)

    def test_field_polygon_persists(self):
        response = self.client.post(
            reverse("fields_api"),
            data={
                "field_name": "North Plot",
                "crop_type": "Wheat",
                "boundary": {"type": "Polygon", "coordinates": [[[76.7, 30.7], [76.71, 30.7], [76.71, 30.71], [76.7, 30.71], [76.7, 30.7]]]},
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Field.objects.count(), 1)

    def test_satellite_endpoint_returns_configured_tile_provider(self):
        field = Field.objects.create(
            field_name="Satellite Plot",
            crop_type="Wheat",
            boundary_geojson={"type": "Polygon", "coordinates": [[[76.7, 30.7], [76.71, 30.7], [76.71, 30.71], [76.7, 30.7]]]},
        )
        response = self.client.get(reverse("satellite_api", args=[field.id]))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["satellite_available"])
        self.assertIn("tile_url", response.json())

# Create your tests here.
