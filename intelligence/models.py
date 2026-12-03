from django.conf import settings
from django.db import models
from django.db.models import Max
import re


class FarmerProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="farmer_profile")
    farmer_id = models.CharField(max_length=32, unique=True, editable=False)
    farmer_name = models.CharField(max_length=120)
    mobile_number = models.CharField(max_length=20, unique=True)
    email = models.EmailField(blank=True)
    preferred_language = models.CharField(max_length=20, default="English")
    state = models.CharField(max_length=80, blank=True)
    district = models.CharField(max_length=80, blank=True)
    block = models.CharField(max_length=80, blank=True)
    village = models.CharField(max_length=80, blank=True)
    account_status = models.CharField(max_length=20, default="active")
    is_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.farmer_id:
            prefix = "CWF"
            district_code = re.sub(r"[^A-Z]", "", self.district.upper())[:2] or "XX"
            last = FarmerProfile.objects.aggregate(value=Max("id"))["value"] or 0
            self.farmer_id = f"{prefix}-{district_code}-{last + 1:06d}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.farmer_name} ({self.farmer_id})"


class Field(models.Model):
    farmer = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE, related_name="fields")
    farm_id = models.CharField(max_length=40, blank=True, editable=False)
    field_name = models.CharField(max_length=120)
    crop_type = models.CharField(max_length=80)
    boundary_geojson = models.JSONField()
    calculated_area = models.FloatField(default=0)
    area_unit = models.CharField(max_length=10, default="ha")
    sowing_date = models.DateField(null=True, blank=True)
    irrigation = models.CharField(max_length=80, blank=True)
    notes = models.TextField(blank=True)
    is_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["farm_id"]), models.Index(fields=["crop_type"])]

    def save(self, *args, **kwargs):
        if not self.farm_id:
            profile = getattr(self.farmer, "farmer_profile", None) if self.farmer else None
            farmer_id = profile.farmer_id if profile else "CWF-XX-000000"
            count = Field.objects.filter(farmer=self.farmer).count() + 1
            self.farm_id = f"{farmer_id}-F-{count:02d}"
        super().save(*args, **kwargs)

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
    village = models.CharField(max_length=100, blank=True)
    report_status = models.CharField(max_length=20, default="active")
    rejection_reason = models.TextField(blank=True)
    is_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    client_key = models.CharField(max_length=80, blank=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["crop_type"]),
            models.Index(fields=["suspected_issue"]),
            models.Index(fields=["verification_status"]),
            models.Index(fields=["created_at"]),
        ]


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
    village = models.CharField(max_length=100, blank=True)
    associated_report_ids = models.JSONField(default=list, blank=True)
    first_report_time = models.DateTimeField(null=True, blank=True)
    latest_report_time = models.DateTimeField(null=True, blank=True)
    severity_summary = models.CharField(max_length=100, blank=True)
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


class CropScan(models.Model):
    farmer = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="crop_scans")
    field = models.ForeignKey(Field, null=True, blank=True, on_delete=models.SET_NULL, related_name="crop_scans")
    crop_type = models.CharField(max_length=80, blank=True)
    image = models.ImageField(upload_to="crop_scans/")
    symptoms = models.TextField(blank=True)
    status = models.CharField(max_length=30, default="model_unavailable")
    result_json = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class SatelliteObservation(models.Model):
    field = models.ForeignKey(Field, on_delete=models.CASCADE, related_name="satellite_observations")
    observation_date = models.DateField()
    ndvi_mean = models.FloatField(null=True, blank=True)
    ndvi_change = models.FloatField(null=True, blank=True)
    cloud_percentage = models.FloatField(null=True, blank=True)
    imagery_status = models.CharField(max_length=30, default="unavailable")
    source = models.CharField(max_length=120, blank=True)
    result_json = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class AgriculturalPest(models.Model):
    common_name = models.CharField(max_length=160, unique=True)
    scientific_name = models.CharField(max_length=160, blank=True)
    category = models.CharField(max_length=40, default="unknown")
    affected_crops = models.JSONField(default=list, blank=True)
    identification_characteristics = models.TextField(blank=True)
    symptoms = models.TextField(blank=True)
    crop_damage = models.TextField(blank=True)
    lifecycle = models.TextField(blank=True)
    spread_mechanisms = models.TextField(blank=True)
    environmental_conditions = models.TextField(blank=True)
    prevention = models.TextField(blank=True)
    integrated_pest_management = models.TextField(blank=True)
    safe_management_recommendations = models.TextField(blank=True)
    reference_title = models.CharField(max_length=255, blank=True)
    reference_organization = models.CharField(max_length=255, blank=True)
    reference_url = models.URLField(blank=True)
    verification_status = models.CharField(max_length=30, default="general")
    last_reviewed_date = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["common_name"]


class AIAnalysis(models.Model):
    farmer = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="ai_analyses")
    farm = models.ForeignKey(Field, null=True, blank=True, on_delete=models.SET_NULL, related_name="ai_analyses")
    uploaded_image = models.ImageField(upload_to="ai_analyses/")
    crop_type = models.CharField(max_length=80, blank=True)
    symptoms = models.TextField(blank=True)
    predicted_label = models.CharField(max_length=160, blank=True)
    scientific_name = models.CharField(max_length=160, blank=True)
    prediction_category = models.CharField(max_length=40, blank=True)
    confidence = models.FloatField(null=True, blank=True)
    alternatives = models.JSONField(default=list, blank=True)
    model_identifier = models.CharField(max_length=160, blank=True)
    model_version = models.CharField(max_length=80, blank=True)
    processing_status = models.CharField(max_length=30, default="model_unavailable")
    result_json = models.JSONField(default=dict, blank=True)
    feedback = models.CharField(max_length=30, blank=True)
    expert_verification_status = models.CharField(max_length=30, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["predicted_label"]),
            models.Index(fields=["processing_status"]),
            models.Index(fields=["created_at"]),
        ]


class OfficerAction(models.Model):
    officer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="officer_actions")
    action_type = models.CharField(max_length=40)
    report = models.ForeignKey(FarmerReport, null=True, blank=True, on_delete=models.SET_NULL)
    cluster = models.ForeignKey(OutbreakCluster, null=True, blank=True, on_delete=models.SET_NULL)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["action_type"]), models.Index(fields=["created_at"])]

# Create your models here.
