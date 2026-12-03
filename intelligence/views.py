import math
import os
import uuid
from datetime import timedelta
from django.contrib.auth.decorators import login_required
from django.core.files.storage import default_storage
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from django.core.paginator import Paginator
from PIL import Image
from django.core.exceptions import ValidationError

from .models import (
    Field, FarmerReport, ReportPhoto, ReportVoiceNote,
    OutbreakCluster, Notification, CropGuidance,
)


def home(request):
    return render(request, "intelligence/dashboard.html")


def haversine_km(lat1, lon1, lat2, lon2):
    radius = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def polygon_area_hectares(ring):
    if len(ring) < 4:
        return 0
    # Approximate planar area in square metres using an equirectangular projection.
    lat0 = math.radians(sum(p[1] for p in ring) / len(ring))
    meters_per_deg_lat = 111320
    meters_per_deg_lon = 111320 * math.cos(lat0)
    xs = [p[0] * meters_per_deg_lon for p in ring]
    ys = [p[1] * meters_per_deg_lat for p in ring]
    area = abs(sum(xs[i] * ys[i + 1] - xs[i + 1] * ys[i] for i in range(len(ring) - 1))) / 2
    return area / 10000


def validate_geojson(value):
    if not isinstance(value, dict) or value.get("type") != "Polygon":
        raise ValidationError("Boundary must be a GeoJSON Polygon.")
    coordinates = value.get("coordinates")
    if not isinstance(coordinates, list) or not coordinates:
        raise ValidationError("Polygon coordinates are missing.")
    ring = coordinates[0]
    if not isinstance(ring, list) or len(ring) < 4:
        raise ValidationError("A polygon needs at least four coordinate positions.")
    if ring[0] != ring[-1]:
        raise ValidationError("The polygon ring must be closed.")
    for point in ring:
        if not isinstance(point, list) or len(point) < 2:
            raise ValidationError("Invalid coordinate position.")
        lon, lat = point[0], point[1]
        if not isinstance(lon, (int, float)) or not isinstance(lat, (int, float)):
            raise ValidationError("Coordinates must be numeric.")
        if lon < -180 or lon > 180 or lat < -90 or lat > 90:
            raise ValidationError("Coordinate outside valid latitude/longitude range.")


def report_json(report):
    return {
        "id": report.id,
        "farmer_name": "Anonymous" if report.is_anonymous else (report.farmer_name or "Farmer"),
        "crop_type": report.crop_type,
        "suspected_issue": report.suspected_issue,
        "symptoms": report.symptoms,
        "severity": report.severity,
        "description": report.description,
        "latitude": report.latitude,
        "longitude": report.longitude,
        "associated_field": report.associated_field_id,
        "verification_status": report.verification_status,
        "voice_transcription": report.voice_transcription,
        "is_demo": report.is_demo,
        "created_at": report.created_at.isoformat(),
        "photos": [{"id": p.id, "url": p.image.url, "filename": p.original_filename} for p in report.photos.all()],
        "voice_notes": [{"id": v.id, "url": v.audio.url, "duration": v.duration_seconds} for v in report.voice_notes.all()],
    }


@require_http_methods(["GET", "POST"])
def reports_api(request):
    if request.method == "GET":
        reports = FarmerReport.objects.all()
        severity = request.GET.get("severity")
        crop = request.GET.get("crop")
        if severity:
            reports = reports.filter(severity=severity)
        if crop:
            reports = reports.filter(crop_type__iexact=crop)
        return JsonResponse({"reports": [report_json(r) for r in reports[:500]]})

    required = ["crop_type", "suspected_issue", "severity", "latitude", "longitude"]
    missing = [key for key in required if not request.POST.get(key)]
    if missing:
        return JsonResponse({"error": "Missing required fields.", "fields": missing}, status=400)
    try:
        lat, lon = float(request.POST["latitude"]), float(request.POST["longitude"])
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError
    except (TypeError, ValueError):
        return JsonResponse({"error": "Invalid GPS coordinates."}, status=400)

    client_key = request.POST.get("client_key", "").strip()
    if client_key:
        existing = FarmerReport.objects.filter(client_key=client_key).first()
        if existing:
            return JsonResponse({"report": report_json(existing), "duplicate": True})

    field = None
    field_id = request.POST.get("associated_field")
    if field_id:
        field = Field.objects.filter(id=field_id).first()

    photo_uploads = request.FILES.getlist("photos")[:5]
    for upload in photo_uploads:
        if (upload.content_type or "") not in ("image/jpeg", "image/png", "image/webp"):
            return JsonResponse({"error": f"{upload.name}: unsupported image format."}, status=400)
        if upload.size > 8 * 1024 * 1024:
            return JsonResponse({"error": f"{upload.name}: image exceeds 8 MB."}, status=400)
        try:
            upload.seek(0)
            with Image.open(upload) as image:
                image.verify()
        except Exception:
            return JsonResponse({"error": f"{upload.name}: invalid image content."}, status=400)

    audio = request.FILES.get("voice_note")
    if audio:
        if audio.content_type not in ("audio/webm", "audio/ogg", "audio/mpeg", "audio/mp4", "audio/wav"):
            return JsonResponse({"error": "Unsupported voice-note format."}, status=400)
        if audio.size > 5 * 1024 * 1024:
            return JsonResponse({"error": "Voice note exceeds 5 MB."}, status=400)

    with transaction.atomic():
        report = FarmerReport.objects.create(
            farmer=request.user if request.user.is_authenticated else None,
            farmer_name=request.POST.get("farmer_name", "").strip(),
            is_anonymous=request.POST.get("is_anonymous") == "true",
            crop_type=request.POST["crop_type"].strip(),
            suspected_issue=request.POST["suspected_issue"].strip(),
            symptoms=request.POST.get("symptoms", "").strip(),
            severity=request.POST["severity"].strip(),
            description=request.POST.get("description", "").strip(),
            latitude=lat,
            longitude=lon,
            associated_field=field,
            voice_transcription=request.POST.get("voice_transcription", "").strip(),
            is_demo=request.POST.get("is_demo") == "true",
            client_key=client_key,
        )

        for upload in photo_uploads:
            original_filename = os.path.basename(upload.name)
            mime = upload.content_type or ""
            safe_name = f"{uuid.uuid4().hex}{os.path.splitext(upload.name)[1].lower()}"
            upload.name = safe_name
            ReportPhoto.objects.create(report=report, image=upload, original_filename=original_filename, mime_type=mime)

        if audio:
            audio.name = f"{uuid.uuid4().hex}.webm"
            ReportVoiceNote.objects.create(report=report, audio=audio, duration_seconds=int(request.POST.get("voice_duration", 0) or 0))

    return JsonResponse({"report": report_json(report)}, status=201)


@require_http_methods(["GET", "POST"])
def fields_api(request):
    if request.method == "GET":
        fields = Field.objects.all()
        return JsonResponse({"fields": [{
            "id": f.id,
            "field_name": f.field_name,
            "crop_type": f.crop_type,
            "boundary": f.boundary_geojson,
            "area_hectares": f.calculated_area,
            "area_acres": f.calculated_area * 2.47105,
            "sowing_date": f.sowing_date.isoformat() if f.sowing_date else None,
            "irrigation": f.irrigation,
            "notes": f.notes,
        } for f in fields]})
    import json
    try:
        data = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        data = request.POST
    try:
        boundary = data.get("boundary")
        validate_geojson(boundary)
    except (ValidationError, AttributeError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    hectares = polygon_area_hectares(boundary["coordinates"][0])
    field = Field.objects.create(
        farmer=request.user if request.user.is_authenticated else None,
        field_name=data.get("field_name", "").strip() or "Untitled field",
        crop_type=data.get("crop_type", "").strip(),
        boundary_geojson=boundary,
        calculated_area=round(hectares, 4),
        area_unit="ha",
        sowing_date=data.get("sowing_date") or None,
        irrigation=data.get("irrigation", "").strip(),
        notes=data.get("notes", "").strip(),
    )
    return JsonResponse({"field": {
        "id": field.id,
        "field_name": field.field_name,
        "crop_type": field.crop_type,
        "boundary": field.boundary_geojson,
        "area_hectares": field.calculated_area,
        "area_acres": field.calculated_area * 2.47105,
    }}, status=201)


def guidance_api(request):
    guidance = CropGuidance.objects.all()
    return JsonResponse({"guidance": [{
        "crop_type": g.crop_type,
        "pest_or_disease": g.pest_or_disease,
        "symptoms_summary": g.symptoms_summary,
        "prevention": g.prevention,
        "monitoring": g.monitoring,
        "treatment_guidance": g.treatment_guidance,
        "source": g.source,
        "verification_status": g.verification_status,
    } for g in guidance]})


def notifications_api(request):
    qs = Notification.objects.order_by("-created_at")
    return JsonResponse({"notifications": [{
        "id": n.id, "title": n.title, "message": n.message,
        "type": n.notification_type, "is_read": n.is_read,
        "is_demo": n.is_demo, "created_at": n.created_at.isoformat(),
    } for n in qs[:100]]})


@require_http_methods(["GET", "POST"])
def detect_clusters(request):
    if request.method == "GET":
        return JsonResponse({"clusters": [{
            "id": c.id, "crop_type": c.crop_type, "suspected_issue": c.suspected_issue,
            "latitude": c.latitude, "longitude": c.longitude, "report_count": c.report_count,
            "radius_km": c.radius_km, "status": c.status, "is_demo": c.is_demo,
        } for c in OutbreakCluster.objects.all()]})
    cutoff = timezone.now() - timedelta(hours=72)
    groups = {}
    for report in FarmerReport.objects.filter(created_at__gte=cutoff):
        key = (report.crop_type.lower(), report.suspected_issue.lower())
        groups.setdefault(key, []).append(report)
    created = []
    for (crop, issue), reports in groups.items():
        for report in reports:
            nearby = [r for r in reports if haversine_km(report.latitude, report.longitude, r.latitude, r.longitude) <= 2]
            if len(nearby) >= 3:
                lat = sum(r.latitude for r in nearby) / len(nearby)
                lon = sum(r.longitude for r in nearby) / len(nearby)
                if not OutbreakCluster.objects.filter(crop_type__iexact=crop, suspected_issue__iexact=issue, status__in=["potential", "alert"]).exists():
                    cluster = OutbreakCluster.objects.create(
                        crop_type=report.crop_type, suspected_issue=report.suspected_issue,
                        latitude=lat, longitude=lon, report_count=len(nearby),
                        status="potential", is_demo=any(r.is_demo for r in nearby),
                    )
                    created.append(cluster)
    return JsonResponse({"clusters": [{
        "id": c.id, "crop_type": c.crop_type, "suspected_issue": c.suspected_issue,
        "latitude": c.latitude, "longitude": c.longitude, "report_count": c.report_count,
        "radius_km": c.radius_km, "status": c.status, "is_demo": c.is_demo,
    } for c in created]})


@require_http_methods(["POST"])
def verify_cluster(request, cluster_id):
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({"error": "Officer authentication required."}, status=403)
    cluster = get_object_or_404(OutbreakCluster, id=cluster_id)
    action = request.POST.get("action", "verify")
    cluster.status = "resolved" if action == "resolve" else "alert"
    cluster.save(update_fields=["status"])
    FarmerReport.objects.filter(
        crop_type__iexact=cluster.crop_type,
        suspected_issue__iexact=cluster.suspected_issue,
    ).update(verification_status="verified" if action == "verify" else "resolved")
    Notification.objects.create(
        title="Officer review completed",
        message=f"Cluster for {cluster.crop_type} / {cluster.suspected_issue} marked {cluster.status}.",
        notification_type="officer",
        is_demo=cluster.is_demo,
        cluster=cluster,
    )
    return JsonResponse({"status": cluster.status})


@require_http_methods(["POST"])
def seed_demo(request):
    now = timezone.now()
    FarmerReport.objects.filter(is_demo=True).delete()
    Field.objects.filter(field_name__startswith="Demo Wheat Field ").delete()
    OutbreakCluster.objects.filter(is_demo=True).delete()
    Notification.objects.filter(is_demo=True).delete()

    base = [(30.7046, 76.7179), (30.7053, 76.7191), (30.7038, 76.7200), (30.7062, 76.7185)]
    for i, (lat, lon) in enumerate(base):
        ring = [
            [lon - 0.0025, lat - 0.002],
            [lon + 0.003, lat - 0.002],
            [lon + 0.003, lat + 0.002],
            [lon - 0.0025, lat + 0.002],
            [lon - 0.0025, lat - 0.002],
        ]
        field = Field.objects.create(field_name=f"Demo Wheat Field {i + 1}", crop_type="Wheat",
                                     boundary_geojson={"type": "Polygon", "coordinates": [ring]},
                                     calculated_area=round(polygon_area_hectares(ring), 4), area_unit="ha")
        report = FarmerReport.objects.create(
            is_anonymous=True, farmer_name="Demo Farmer", crop_type="Wheat",
            suspected_issue="Yellow Rust", symptoms="Yellow-orange pustules and leaf streaking",
            severity=["low", "moderate", "elevated", "high"][i],
            description="Demonstration report. Symptoms are suspected, not confirmed.",
            latitude=lat, longitude=lon, associated_field=field,
            verification_status="potential" if i > 1 else "reported", is_demo=True,
        )
        report.created_at = now - timedelta(hours=72 - i * 18)
        report.save(update_fields=["created_at"])

    cluster = OutbreakCluster.objects.create(
        crop_type="Wheat", suspected_issue="Yellow Rust", latitude=30.7049,
        longitude=76.7189, report_count=4, radius_km=2,
        status="potential", is_demo=True,
    )
    Notification.objects.create(title="DEMO: Potential nearby cluster",
        message="A simulated Wheat Yellow Rust awareness cluster is available for demonstration.",
        notification_type="cluster", is_demo=True, cluster=cluster)
    for guidance in [
        ("Wheat", "Yellow Rust",
         "Yellow-orange pustules may appear on leaves. This is reported guidance, not a diagnosis.",
         "Keep field records and monitor nearby susceptible plants.",
         "Use local extension advice to confirm the issue and discuss management.",
         "Consult local agricultural extension officer; no pesticide dosage is provided.",
         "General reference - expert review unavailable",
         "Consulte local agricultural extension"),
    ]:
        CropGuidance.objects.get_or_create(crop_type=guidance[0], pest_or_disease=guidance[1],
                                           defaults={"symptoms_summary": guidance[2], "prevention": guidance[3],
                                                     "monitoring": guidance[4], "treatment_guidance": guidance[5],
                                                     "verification_status": guidance[6], "source": guidance[7]})
    return JsonResponse({"status": "demo scenario seeded", "cluster_id": cluster.id})

# Create your views here.
