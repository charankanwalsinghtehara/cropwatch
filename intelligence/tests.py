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

    def test_demo_seed_creates_four_reports_and_cluster(self):
        response = self.client.post(reverse("seed_demo"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(FarmerReport.objects.filter(is_demo=True).count(), 4)
        self.assertEqual(OutbreakCluster.objects.filter(is_demo=True).count(), 1)

# Create your tests here.
