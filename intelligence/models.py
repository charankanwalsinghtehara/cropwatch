from django.conf import settings
from django.db import models


class Field(models.Model):
    farmer = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE, related_name="fields")
    field_name = models.CharField(max_length=120)
    crop_type = models.CharField(max_length=80)
    boundary_geojson = models.JSONField()
    calculated_area = models.FloatField(default=0)
    area_unit = models.CharField(max_length=10, default="ha")
    sowing_date = models.DateField(null=True, blank=True)
    irrigation = models.CharField(max_length=80, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.field_name


class FarmerReport(models.Model):
    SEVERITY_CHOICES = [("low", "Low"), ("moderate", "Moderate"), ("elevated", "Elevated"), ("high", "High")]
    STATUS_CHOICES = [
        ("reported", "Individual observation"),
        ("potential", "Potential cluster"),
        ("alert", "Alert issued"),
        ("verified", "Expert verified"),
        ("resolved", "Resolved"),
    ]
    farmer = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="reports")
    farmer_name = models.CharField(max_length=120, blank=True)
    is_anonymous = models.BooleanField(default=False)
    crop_type = models.CharField(max_length=80)
    suspected_issue = models.CharField(max_length=160)
    symptoms = models.TextField(blank=True)
    severity = models.CharField(max_length=12, choices=SEVERITY_CHOICES)
    description = models.TextField(blank=True)
    latitude = models.FloatField()
    longitude = models.FloatField()
    associated_field = models.ForeignKey(Field, null=True, blank=True, on_delete=models.SET_NULL, related_name="reports")
    verification_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="reported")
    voice_transcription = models.TextField(blank=True)
    is_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    client_key = models.CharField(max_length=80, blank=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]


class ReportPhoto(models.Model):
    report = models.ForeignKey(FarmerReport, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to="report_photos/")
    original_filename = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class ReportVoiceNote(models.Model):
    report = models.ForeignKey(FarmerReport, on_delete=models.CASCADE, related_name="voice_notes")
    audio = models.FileField(upload_to="report_voice_notes/")
    duration_seconds = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)


class OutbreakCluster(models.Model):
    crop_type = models.CharField(max_length=80)
    suspected_issue = models.CharField(max_length=160)
    latitude = models.FloatField()
    longitude = models.FloatField()
    report_count = models.PositiveIntegerField(default=0)
    radius_km = models.FloatField(default=2)
    status = models.CharField(max_length=20, default="potential")
    is_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)


class Notification(models.Model):
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    title = models.CharField(max_length=160)
    message = models.TextField()
    notification_type = models.CharField(max_length=40, default="cluster")
    is_read = models.BooleanField(default=False)
    is_demo = models.BooleanField(default=True)
    cluster = models.ForeignKey(OutbreakCluster, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)


class CropGuidance(models.Model):
    crop_type = models.CharField(max_length=80)
    pest_or_disease = models.CharField(max_length=160)
    symptoms_summary = models.TextField(blank=True)
    prevention = models.TextField()
    monitoring = models.TextField(blank=True)
    treatment_guidance = models.TextField(blank=True)
    source = models.CharField(max_length=255, blank=True)
    verification_status = models.CharField(max_length=30, default="General guidance")

    class Meta:
        ordering = ["crop_type", "pest_or_disease"]

# Create your models here.
