
import math
import os
import uuid
from datetime import timedelta

from django.db import transaction
from django.http import JsonResponse, FileResponse
from django.shortcuts import render, get_object_or_404
from django.conf import settings
from django.middleware.csrf import get_token
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.views.decorators.csrf import ensure_csrf_cookie

from PIL import Image
from django.core.exceptions import ValidationError

from .models import (
    Field, FarmerReport, ReportPhoto, ReportVoiceNote,
    OutbreakCluster, Notification, CropGuidance, FarmerProfile,
    CropScan, SatelliteObservation, AgriculturalPest, AIAnalysis, OfficerAction,
)
from .ai_inference import (
    ONNXCropAdapter,
    ModelUnavailableError,
    UnsupportedImageError,
    validate_and_preprocess,
)


def home(request):
    index = settings.BASE_DIR / "frontend" / "dist" / "index.html"
    if index.exists():
        return FileResponse(index.open("rb"), content_type="text/html")

    return JsonResponse({
        "error": "React build not found. Run npm run build --prefix frontend."
    }, status=503)


def dashboard(request):
    return home(request)


def react_app(request, path=""):
    return home(request)


@ensure_csrf_cookie
def csrf_token(request):
    return JsonResponse({
        "csrfToken": get_token(request)
    })


def auth_status(request):
    user = request.user
    profile = getattr(user, "farmer_profile", None) if user.is_authenticated else None

    return JsonResponse({
        "authenticated": user.is_authenticated,
        "username": user.username if user.is_authenticated else "",
        "is_staff": user.is_staff if user.is_authenticated else False,
        "profile": {
            "farmer_id": profile.farmer_id if profile else "",
            "farmer_name": profile.farmer_name if profile else "",
            "mobile_number": profile.mobile_number if profile else "",
            "preferred_language": profile.preferred_language if profile else "English",
            "state": profile.state if profile else "",
            "district": profile.district if profile else "",
            "block": profile.block if profile else "",
            "village": profile.village if profile else "",
        } if profile else None,
    })


@require_http_methods(["POST"])
def register_api(request):
    import json

    try:
        data = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid registration data."}, status=400)

    farmer_name = data.get("farmer_name", "").strip()
    mobile = data.get("mobile_number", "").strip()
    username = (data.get("username") or mobile).strip()
    password = data.get("password", "")
    confirm = data.get("confirm_password")

    if confirm is not None and password != confirm:
        return JsonResponse({"error": "Password confirmation does not match."}, status=400)

    if not farmer_name or not mobile or len(password) < 8:
        return JsonResponse({
            "error": "Name, mobile number and a password of at least 8 characters are required."
        }, status=400)

    if FarmerProfile.objects.filter(mobile_number=mobile).exists():
        return JsonResponse({"error": "That mobile number is already registered."}, status=400)

    if User.objects.filter(username__iexact=username).exists():
        return JsonResponse({"error": "That username is already registered."}, status=400)

    with transaction.atomic():
        user = User.objects.create_user(username=username, password=password)

        profile = FarmerProfile.objects.create(
            user=user,
            farmer_name=farmer_name,
            mobile_number=mobile,
            email=data.get("email", "").strip(),
            preferred_language=data.get("preferred_language", "English"),
            state=data.get("state", "").strip(),
            district=data.get("district", "").strip(),
            block=data.get("block", "").strip(),
            village=data.get("village", "").strip(),
        )

    login(request, user)

    return JsonResponse({
        "authenticated": True,
        "username": user.username,
        "is_staff": user.is_staff,
        "farmer_id": profile.farmer_id,
    })


@require_http_methods(["POST"])
def login_api(request):
    import json

    try:
        data = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid login data."}, status=400)

    identifier = data.get("username", data.get("identifier", "")).strip()
    user = authenticate(username=identifier, password=data.get("password", ""))

    if not user:
        profile = FarmerProfile.objects.filter(
            mobile_number=identifier
        ).select_related("user").first()

        if not profile:
            profile = FarmerProfile.objects.filter(
                farmer_id__iexact=identifier
            ).select_related("user").first()

        if profile:
            user = authenticate(
                username=profile.user.username,
                password=data.get("password", ""),
            )

    if not user:
        return JsonResponse({"error": "Invalid username or password."}, status=401)

    login(request, user)

    return JsonResponse({
        "authenticated": True,
        "username": user.username,
        "is_staff": user.is_staff,
    })


@require_http_methods(["POST"])
def logout_api(request):
    logout(request)
    return JsonResponse({"authenticated": False})


def dashboard_api(request):
    report_qs = FarmerReport.objects.all()

    if request.user.is_authenticated:
        own_reports = report_qs.filter(farmer=request.user)
        own_fields = Field.objects.filter(farmer=request.user)
    else:
        own_reports = report_qs.none()
        own_fields = Field.objects.none()

    return JsonResponse({
        "summary": {
            "submitted_reports": own_reports.count(),
            "registered_fields": own_fields.count(),
            "active_clusters": OutbreakCluster.objects.exclude(status="resolved").count(),
            "alerts": Notification.objects.count(),
        },
        "recent_reports": [report_json(r) for r in own_reports[:8]],
    })


@require_http_methods(["GET", "PATCH"])
def profile_api(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Authentication required."}, status=401)

    profile, _ = FarmerProfile.objects.get_or_create(
        user=request.user,
        defaults={
            "farmer_name": request.user.username,
            "mobile_number": f"legacy-{request.user.id}",
        },
    )

    if request.method == "PATCH":
        import json

        try:
            data = json.loads(request.body or "{}")
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid profile data."}, status=400)

        fields_to_update = (
            "farmer_name", "email", "preferred_language",
            "state", "district", "block", "village",
        )

        for name in fields_to_update:
            if name in data:
                setattr(profile, name, data[name])

        profile.save(update_fields=[
            name for name in fields_to_update if name in data
        ])

    return JsonResponse({
        "farmer_id": profile.farmer_id,
        "farmer_name": profile.farmer_name,
        "mobile_number": profile.mobile_number,
        "email": profile.email,
        "preferred_language": profile.preferred_language,
        "state": profile.state,
        "district": profile.district,
        "block": profile.block,
        "village": profile.village,
        "account_status": profile.account_status,
        "farm_count": Field.objects.filter(farmer=request.user).count(),
        "report_count": FarmerReport.objects.filter(farmer=request.user).count(),
    })


def haversine_km(lat1, lon1, lat2, lon2):
    radius = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)

    a = (
        math.sin(dp / 2) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    )

    return 2 * radius * math.asin(math.sqrt(a))


def polygon_area_hectares(ring):
    if len(ring) < 4:
        return 0

    lat0 = math.radians(sum(p[1] for p in ring) / len(ring))
    meters_per_deg_lat = 111320
    meters_per_deg_lon = 111320 * math.cos(lat0)

    xs = [p[0] * meters_per_deg_lon for p in ring]
    ys = [p[1] * meters_per_deg_lat for p in ring]

    area = abs(sum(
        xs[i] * ys[i + 1] - xs[i + 1] * ys[i]
        for i in range(len(ring) - 1)
    )) / 2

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
        "village": report.village,
        "report_status": report.report_status,
        "rejection_reason": report.rejection_reason,
        "created_at": report.created_at.isoformat(),
        "photos": [
            {"id": p.id, "url": p.image.url, "filename": p.original_filename}
            for p in report.photos.all()
        ],
        "voice_notes": [
            {"id": v.id, "url": v.audio.url, "duration": v.duration_seconds}
            for v in report.voice_notes.all()
        ],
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

        return JsonResponse({
            "reports": [report_json(r) for r in reports[:500]]
        })

    required = [
        "crop_type", "suspected_issue", "severity",
        "latitude", "longitude",
    ]

    missing = [key for key in required if not request.POST.get(key)]

    if missing:
        return JsonResponse({
            "error": "Missing required fields.",
            "fields": missing,
        }, status=400)

    try:
        lat = float(request.POST["latitude"])
        lon = float(request.POST["longitude"])

        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError

    except (TypeError, ValueError):
        return JsonResponse({"error": "Invalid GPS coordinates."}, status=400)

    client_key = request.POST.get("client_key", "").strip()

    if client_key:
        existing = FarmerReport.objects.filter(client_key=client_key).first()
        if existing:
            return JsonResponse({
                "report": report_json(existing),
                "duplicate": True,
            })

    field = None
    field_id = request.POST.get("associated_field")

    if field_id:
        field = Field.objects.filter(id=field_id).first()

    photo_uploads = request.FILES.getlist("photos")[:5]

    for upload in photo_uploads:
        if (upload.content_type or "") not in (
            "image/jpeg", "image/png", "image/webp"
        ):
            return JsonResponse({
                "error": f"{upload.name}: unsupported image format."
            }, status=400)

        if upload.size > 8 * 1024 * 1024:
            return JsonResponse({
                "error": f"{upload.name}: image exceeds 8 MB."
            }, status=400)

        try:
            upload.seek(0)
            with Image.open(upload) as image:
                image.verify()
        except Exception:
            return JsonResponse({
                "error": f"{upload.name}: invalid image content."
            }, status=400)

    audio = request.FILES.get("voice_note")

    if audio:
        if audio.content_type not in (
            "audio/webm", "audio/ogg", "audio/mpeg", "audio/mp4", "audio/wav"
        ):
            return JsonResponse({
                "error": "Unsupported voice-note format."
            }, status=400)

        if audio.size > 5 * 1024 * 1024:
            return JsonResponse({
                "error": "Voice note exceeds 5 MB."
            }, status=400)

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
            village=request.POST.get("village", "").strip(),
            client_key=client_key,
        )

        for upload in photo_uploads:
            original_filename = os.path.basename(upload.name)
            mime = upload.content_type or ""
            safe_name = f"{uuid.uuid4().hex}{os.path.splitext(upload.name)[1].lower()}"
            upload.name = safe_name

            ReportPhoto.objects.create(
                report=report,
                image=upload,
                original_filename=original_filename,
                mime_type=mime,
            )

        if audio:
            audio.name = f"{uuid.uuid4().hex}.webm"

            ReportVoiceNote.objects.create(
                report=report,
                audio=audio,
                duration_seconds=int(request.POST.get("voice_duration", 0) or 0),
            )

    return JsonResponse({"report": report_json(report)}, status=201)


@require_http_methods(["GET", "PATCH", "DELETE"])
def report_detail_api(request, report_id):
    report = get_object_or_404(FarmerReport, id=report_id)

    if not request.user.is_authenticated or (
        report.farmer and report.farmer != request.user and not request.user.is_staff
    ):
        return JsonResponse({"error": "Authorization required."}, status=403)

    if request.method == "DELETE":
        report.report_status = "withdrawn"
        report.save(update_fields=["report_status"])
        return JsonResponse({
            "id": report.id,
            "report_status": "withdrawn",
        })

    if request.method == "PATCH":
        import json

        try:
            data = json.loads(request.body or "{}")
        except json.JSONDecodeError:
            data = request.POST

        for name in (
            "crop_type", "suspected_issue", "symptoms",
            "severity", "description", "village",
        ):
            if name in data:
                setattr(report, name, str(data[name]).strip())

        if "latitude" in data:
            report.latitude = float(data["latitude"])

        if "longitude" in data:
            report.longitude = float(data["longitude"])

        report.save()

    return JsonResponse({"report": report_json(report)})


@require_http_methods(["GET", "POST"])
def fields_api(request):
    if request.method == "GET":
        fields = Field.objects.all()

        return JsonResponse({
            "fields": [{
                "id": f.id,
                "farm_id": f.farm_id,
                "field_name": f.field_name,
                "crop_type": f.crop_type,
                "boundary": f.boundary_geojson,
                "area_hectares": f.calculated_area,
                "area_acres": f.calculated_area * 2.47105,
                "sowing_date": f.sowing_date.isoformat() if f.sowing_date else None,
                "irrigation": f.irrigation,
                "notes": f.notes,
            } for f in fields]
        })

    if not request.user.is_authenticated:
        return JsonResponse({"error": "Authentication required."}, status=401)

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
        farmer=request.user,
        field_name=data.get("field_name", "").strip() or "Untitled field",
        crop_type=data.get("crop_type", "").strip(),
        boundary_geojson=boundary,
        calculated_area=round(hectares, 4),
        area_unit="ha",
        sowing_date=data.get("sowing_date") or None,
        irrigation=data.get("irrigation", "").strip(),
        notes=data.get("notes", "").strip(),
    )

    return JsonResponse({
        "field": {
            "id": field.id,
            "farm_id": field.farm_id,
            "field_name": field.field_name,
            "crop_type": field.crop_type,
            "boundary": field.boundary_geojson,
            "area_hectares": field.calculated_area,
            "area_acres": field.calculated_area * 2.47105,
        }
    }, status=201)


@require_http_methods(["PATCH", "DELETE"])
def field_detail_api(request, field_id):
    field = get_object_or_404(Field, id=field_id)

    if not request.user.is_authenticated:
        return JsonResponse({"error": "Authentication required."}, status=401)

    if field.farmer != request.user and not request.user.is_staff:
        return JsonResponse({"error": "Access denied."}, status=403)

    if request.method == "DELETE":
        field.delete()
        return JsonResponse({"deleted": True})

    import json

    try:
        data = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid field data."}, status=400)

    for name in ("field_name", "crop_type", "irrigation", "notes"):
        if name in data:
            setattr(field, name, data[name])

    if data.get("sowing_date"):
        field.sowing_date = data["sowing_date"]

    if data.get("boundary"):
        try:
            validate_geojson(data["boundary"])
        except (ValidationError, AttributeError) as exc:
            return JsonResponse({"error": str(exc)}, status=400)

        field.boundary_geojson = data["boundary"]
        field.calculated_area = round(
            polygon_area_hectares(data["boundary"]["coordinates"][0]), 4
        )

    field.save()

    return JsonResponse({
        "field": {
            "id": field.id,
            "farm_id": field.farm_id,
            "field_name": field.field_name,
            "crop_type": field.crop_type,
            "boundary": field.boundary_geojson,
            "area_hectares": field.calculated_area,
        }
    })


def guidance_api(request):
    guidance = CropGuidance.objects.all()

    return JsonResponse({
        "guidance": [{
            "crop_type": g.crop_type,
            "pest_or_disease": g.pest_or_disease,
            "symptoms_summary": g.symptoms_summary,
            "prevention": g.prevention,
            "monitoring": g.monitoring,
            "treatment_guidance": g.treatment_guidance,
            "source": g.source,
            "verification_status": g.verification_status,
        } for g in guidance]
    })


@require_http_methods(["GET", "POST"])
def crop_scans_api(request):
    if request.method == "GET":
        scans = CropScan.objects.all()

        if request.user.is_authenticated:
            scans = scans.filter(farmer=request.user)
        else:
            scans = scans.none()

        return JsonResponse({
            "scans": [{
                "id": s.id,
                "crop_type": s.crop_type,
                "symptoms": s.symptoms,
                "status": s.status,
                "image_url": s.image.url,
                "result": s.result_json,
                "created_at": s.created_at.isoformat(),
            } for s in scans[:100]]
        })

    if not request.user.is_authenticated:
        return JsonResponse({"error": "Authentication required."}, status=401)

    image = request.FILES.get("image")

    if not image:
        return JsonResponse({"error": "A crop photograph is required."}, status=400)

    if image.content_type not in ("image/jpeg", "image/png", "image/webp"):
        return JsonResponse({"error": "Unsupported image format."}, status=400)

    if image.size > 8 * 1024 * 1024:
        return JsonResponse({"error": "Image exceeds 8 MB."}, status=400)

    try:
        image.seek(0)
        with Image.open(image) as opened:
            opened.verify()
    except Exception:
        return JsonResponse({"error": "Invalid image content."}, status=400)

    field = None

    if request.POST.get("field"):
        field = Field.objects.filter(
            id=request.POST["field"],
            farmer=request.user,
        ).first()

    scan = CropScan.objects.create(
        farmer=request.user,
        field=field,
        crop_type=request.POST.get("crop_type", "").strip(),
        symptoms=request.POST.get("symptoms", "").strip(),
        image=image,
        status="model_unavailable",
        result_json={
            "disclaimer": "AI results are preliminary suggestions only and are not confirmed diagnoses.",
            "status": "Local crop disease model unavailable",
            "message": "The photograph was saved, but no verified local inference model is configured. Consult an agricultural expert.",
        },
    )

    return JsonResponse({
        "scan": {
            "id": scan.id,
            "status": scan.status,
            "crop_type": scan.crop_type,
            "symptoms": scan.symptoms,
            "image_url": scan.image.url,
            "result": scan.result_json,
            "created_at": scan.created_at.isoformat(),
        }
    }, status=201)


def ai_analysis_json(analysis):
    return {
        "id": analysis.id,
        "crop_type": analysis.crop_type,
        "symptoms": analysis.symptoms,
        "predicted_label": analysis.predicted_label,
        "scientific_name": analysis.scientific_name,
        "prediction_category": analysis.prediction_category,
        "confidence": analysis.confidence,
        "alternatives": analysis.alternatives,
        "model_identifier": analysis.model_identifier,
        "model_version": analysis.model_version,
        "processing_status": analysis.processing_status,
        "result": analysis.result_json,
        "feedback": analysis.feedback,
        "expert_verification_status": analysis.expert_verification_status,
        "created_at": analysis.created_at.isoformat(),
    }


@require_http_methods(["POST"])
def ai_analyze(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Authentication required."}, status=401)

    image = request.FILES.get("image")

    if not image:
        return JsonResponse({"error": "A crop photograph is required."}, status=400)

    if (image.content_type or "") not in ("image/jpeg", "image/png", "image/webp"):
        return JsonResponse({"error": "Unsupported image format."}, status=400)

    if image.size > 10 * 1024 * 1024:
        return JsonResponse({"error": "Image exceeds 10 MB."}, status=400)

    try:
        validate_and_preprocess(image)
    except UnsupportedImageError as exc:
        return JsonResponse({
            "error": str(exc),
            "processing_status": "unsupported_image",
        }, status=422)

    farm = None
    farm_id = request.POST.get("farm") or request.POST.get("field")

    if farm_id:
        farm = Field.objects.filter(
            id=farm_id,
            farmer=request.user,
        ).first()

    adapter = ONNXCropAdapter()

    if not adapter.available():
        analysis = AIAnalysis.objects.create(
            farmer=request.user,
            farm=farm,
            uploaded_image=image,
            crop_type=request.POST.get("crop_type", "").strip(),
            symptoms=request.POST.get("symptoms", "").strip(),
            processing_status="model_unavailable",
            model_identifier="ONNX local adapter",
            model_version=adapter.model_version,
            result_json={
                "status": "model_unavailable",
                "message": "No verified local AI model weights are configured.",
                "disclaimer": "AI-generated identification is unavailable. This is not a diagnosis.",
            },
        )

        return JsonResponse({
            "analysis": ai_analysis_json(analysis)
        }, status=503)

    try:
        image.seek(0)
        processed = validate_and_preprocess(image)
        prediction = adapter.predict(processed)

    except (UnsupportedImageError, ModelUnavailableError) as exc:
        status = (
            "unsupported_image"
            if isinstance(exc, UnsupportedImageError)
            else "model_unavailable"
        )
        code = 422 if status == "unsupported_image" else 503

        return JsonResponse({
            "error": str(exc),
            "processing_status": status,
        }, status=code)

    pest = AgriculturalPest.objects.filter(
        common_name__iexact=prediction["label"]
    ).first()

    confidence = prediction["confidence"]
    alternatives = prediction["alternatives"]
    label = prediction["label"]

    result = {
        "status": "completed",
        "disclaimer": "Preliminary model identification only. It is not a confirmed diagnosis or verified outbreak.",
        "identification": {
            "common_name": pest.common_name if pest else label,
            "scientific_name": pest.scientific_name if pest else "",
            "category": pest.category if pest else "model_prediction",
        },
        "severity": (
            "LOW" if confidence < 0.50
            else "MODERATE" if confidence < 0.80
            else "HIGH"
        ),
        "severity_note": "Severity is not assigned solely from image confidence. Expert assessment is required.",
        "knowledge": {
            "affected_crops": pest.affected_crops if pest else [],
            "identification_characteristics": pest.identification_characteristics if pest else "",
            "symptoms": pest.symptoms if pest else "",
            "crop_damage": pest.crop_damage if pest else "",
            "lifecycle": pest.lifecycle if pest else "",
            "spread_mechanisms": pest.spread_mechanisms if pest else "",
            "environmental_conditions": pest.environmental_conditions if pest else "",
            "prevention": pest.prevention if pest else "",
            "integrated_pest_management": pest.integrated_pest_management if pest else "",
            "safe_management_recommendations": pest.safe_management_recommendations if pest else "",
            "reference": {
                "title": pest.reference_title if pest else "",
                "organization": pest.reference_organization if pest else "",
                "url": pest.reference_url if pest else "",
            } if pest else None,
        } if pest else None,
    }

    analysis = AIAnalysis.objects.create(
        farmer=request.user,
        farm=farm,
        uploaded_image=image,
        crop_type=request.POST.get("crop_type", "").strip(),
        symptoms=request.POST.get("symptoms", "").strip(),
        predicted_label=label,
        scientific_name=pest.scientific_name if pest else "",
        prediction_category=pest.category if pest else "model_prediction",
        confidence=confidence,
        alternatives=alternatives,
        model_identifier="ONNX local adapter",
        model_version=adapter.model_version,
        processing_status="completed",
        result_json=result,
    )

    return JsonResponse({
        "analysis": ai_analysis_json(analysis)
    }, status=201)


@require_http_methods(["GET"])
def ai_analyses(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Authentication required."}, status=401)

    qs = AIAnalysis.objects.filter(
        farmer=request.user
    ).order_by("-created_at")

    return JsonResponse({
        "analyses": [ai_analysis_json(a) for a in qs[:100]]
    })


@require_http_methods(["GET"])
def ai_analysis_detail(request, analysis_id):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Authentication required."}, status=401)

    analysis = get_object_or_404(AIAnalysis, id=analysis_id)

    if analysis.farmer != request.user and not request.user.is_staff:
        return JsonResponse({"error": "Access denied."}, status=403)

    return JsonResponse({
        "analysis": ai_analysis_json(analysis)
    })


@require_http_methods(["POST"])
def ai_analysis_feedback(request, analysis_id):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Authentication required."}, status=401)

    analysis = get_object_or_404(
        AIAnalysis,
        id=analysis_id,
        farmer=request.user,
    )

    import json

    try:
        data = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        data = request.POST

    analysis.feedback = str(data.get("feedback", "")).strip()[:30]
    analysis.save(update_fields=["feedback"])

    return JsonResponse({
        "id": analysis.id,
        "feedback": analysis.feedback,
    })


@require_http_methods(["POST"])
def ai_analysis_feedback_generic(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Authentication required."}, status=401)

    import json

    try:
        data = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        data = request.POST

    analysis_id = data.get("analysis_id")

    if not analysis_id:
        return JsonResponse({"error": "analysis_id is required."}, status=400)

    analysis = get_object_or_404(
        AIAnalysis,
        id=analysis_id,
        farmer=request.user,
    )

    analysis.feedback = str(data.get("feedback", "")).strip()[:30]
    analysis.save(update_fields=["feedback"])

    return JsonResponse({
        "id": analysis.id,
        "feedback": analysis.feedback,
    })


@require_http_methods(["GET"])
def agriculture_pests(request):
    pests = AgriculturalPest.objects.all()

    if request.GET.get("crop"):
        pests = pests.filter(
            affected_crops__icontains=request.GET["crop"]
        )

    return JsonResponse({
        "pests": [{
            "id": p.id,
            "common_name": p.common_name,
            "scientific_name": p.scientific_name,
            "category": p.category,
            "verification_status": p.verification_status,
        } for p in pests]
    })


@require_http_methods(["GET"])
def agriculture_pest_detail(request, pest_id):
    pest = get_object_or_404(AgriculturalPest, id=pest_id)

    return JsonResponse({
        "pest": {
            "id": pest.id,
            "common_name": pest.common_name,
            "scientific_name": pest.scientific_name,
            "category": pest.category,
            "affected_crops": pest.affected_crops,
            "identification_characteristics": pest.identification_characteristics,
            "symptoms": pest.symptoms,
            "crop_damage": pest.crop_damage,
            "lifecycle": pest.lifecycle,
            "spread_mechanisms": pest.spread_mechanisms,
            "environmental_conditions": pest.environmental_conditions,
            "prevention": pest.prevention,
            "integrated_pest_management": pest.integrated_pest_management,
            "safe_management_recommendations": pest.safe_management_recommendations,
            "reference": {
                "title": pest.reference_title,
                "organization": pest.reference_organization,
                "url": pest.reference_url,
            },
            "verification_status": pest.verification_status,
            "last_reviewed_date": (
                pest.last_reviewed_date.isoformat()
                if pest.last_reviewed_date else None
            ),
        }
    })


@require_http_methods(["GET"])
def satellite_api(request, field_id):
    field = get_object_or_404(Field, id=field_id)
    observations = SatelliteObservation.objects.filter(
        field=field
    ).order_by("-observation_date")

    tile_url = os.getenv(
        "SATELLITE_TILE_URL",
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    )
    provider = os.getenv("SATELLITE_PROVIDER", "Esri World Imagery")
    satellite_available = bool(tile_url)

    return JsonResponse({
        "field": {
            "id": field.id,
            "field_name": field.field_name,
            "crop_type": field.crop_type,
            "boundary": field.boundary_geojson,
            "area_hectares": field.calculated_area,
        },
        "observations": [{
            "id": o.id,
            "observation_date": o.observation_date.isoformat(),
            "ndvi_mean": o.ndvi_mean,
            "ndvi_change": o.ndvi_change,
            "cloud_percentage": o.cloud_percentage,
            "imagery_status": o.imagery_status,
            "source": o.source,
            "result": o.result_json,
        } for o in observations],
        "satellite_available": satellite_available,
        "tile_url": tile_url,
        "provider": provider,
        "notice": "Map imagery is available from the configured tile provider. Historical NDVI and Sentinel-2 processing are not configured; no synthetic NDVI values are presented.",
    })


def notifications_api(request):
    qs = Notification.objects.order_by("-created_at")

    return JsonResponse({
        "notifications": [{
            "id": n.id,
            "title": n.title,
            "message": n.message,
            "type": n.notification_type,
            "is_read": n.is_read,
            "is_demo": n.is_demo,
            "created_at": n.created_at.isoformat(),
        } for n in qs[:100]]
    })


@require_http_methods(["GET", "POST"])
def detect_clusters(request):
    if request.method == "GET":
        return JsonResponse({
            "clusters": [{
                "id": c.id,
                "crop_type": c.crop_type,
                "suspected_issue": c.suspected_issue,
                "latitude": c.latitude,
                "longitude": c.longitude,
                "report_count": c.report_count,
                "radius_km": c.radius_km,
                "status": c.status,
                "is_demo": c.is_demo,
                "village": c.village,
                "associated_report_ids": c.associated_report_ids,
                "first_report_time": c.first_report_time.isoformat() if c.first_report_time else None,
                "latest_report_time": c.latest_report_time.isoformat() if c.latest_report_time else None,
                "severity_summary": c.severity_summary,
            } for c in OutbreakCluster.objects.all()]
        })

    cutoff = timezone.now() - timedelta(hours=72)
    groups = {}

    for report in FarmerReport.objects.filter(created_at__gte=cutoff):
        key = (report.crop_type.lower(), report.suspected_issue.lower())
        groups.setdefault(key, []).append(report)

    created = []

    for (crop, issue), reports in groups.items():
        for report in reports:
            nearby = [
                r for r in reports
                if haversine_km(
                    report.latitude,
                    report.longitude,
                    r.latitude,
                    r.longitude,
                ) <= 2
            ]

            if len(nearby) >= 3:
                lat = sum(r.latitude for r in nearby) / len(nearby)
                lon = sum(r.longitude for r in nearby) / len(nearby)

                exists = OutbreakCluster.objects.filter(
                    crop_type__iexact=crop,
                    suspected_issue__iexact=issue,
                    status__in=["potential", "alert"],
                ).exists()

                if not exists:
                    ordered = sorted(nearby, key=lambda r: r.created_at)

                    cluster = OutbreakCluster.objects.create(
                        crop_type=report.crop_type,
                        suspected_issue=report.suspected_issue,
                        latitude=lat,
                        longitude=lon,
                        report_count=len(nearby),
                        status="potential",
                        is_demo=any(r.is_demo for r in nearby),
                        village=next(
                            (r.village for r in nearby if r.village),
                            "",
                        ),
                        associated_report_ids=[r.id for r in nearby],
                        first_report_time=ordered[0].created_at,
                        latest_report_time=ordered[-1].created_at,
                        severity_summary=",".join(
                            sorted(set(r.severity for r in nearby))
                        ),
                    )

                    created.append(cluster)

                    for related in nearby:
                        if related.farmer_id:
                            Notification.objects.get_or_create(
                                recipient_id=related.farmer_id,
                                cluster=cluster,
                                title=f"{'DEMO: ' if cluster.is_demo else ''}Potential nearby outbreak",
                                defaults={
                                    "message": f"Potential {report.crop_type} / {report.suspected_issue} cluster with {len(nearby)} related reports. Inspect your field and await expert review.",
                                    "notification_type": "cluster",
                                    "is_demo": cluster.is_demo,
                                },
                            )

    return JsonResponse({
        "clusters": [{
            "id": c.id,
            "crop_type": c.crop_type,
            "suspected_issue": c.suspected_issue,
            "latitude": c.latitude,
            "longitude": c.longitude,
            "report_count": c.report_count,
            "radius_km": c.radius_km,
            "status": c.status,
            "is_demo": c.is_demo,
            "village": c.village,
            "associated_report_ids": c.associated_report_ids,
            "first_report_time": c.first_report_time.isoformat() if c.first_report_time else None,
            "latest_report_time": c.latest_report_time.isoformat() if c.latest_report_time else None,
            "severity_summary": c.severity_summary,
        } for c in created]
    })


@require_http_methods(["POST"])
def verify_cluster(request, cluster_id):
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({"error": "Officer authentication required."}, status=403)

    cluster = get_object_or_404(OutbreakCluster, id=cluster_id)

    try:
        import json
        data = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        data = request.POST

    action = data.get("action", "verify") if hasattr(data, "get") else "verify"
    cluster.status = "resolved" if action == "resolve" else "alert"

    if action == "reject":
        cluster.status = "rejected"

    cluster.save(update_fields=["status"])

    OfficerAction.objects.create(
        officer=request.user,
        action_type=f"cluster_{action}",
        cluster=cluster,
        note=str(data.get("note", "")).strip() if hasattr(data, "get") else "",
    )

    FarmerReport.objects.filter(
        crop_type__iexact=cluster.crop_type,
        suspected_issue__iexact=cluster.suspected_issue,
    ).update(
        verification_status="verified" if action == "verify" else "resolved"
    )

    Notification.objects.create(
        title="Officer review completed",
        message=f"Cluster for {cluster.crop_type} / {cluster.suspected_issue} marked {cluster.status}.",
        notification_type="officer",
        is_demo=cluster.is_demo,
        cluster=cluster,
    )

    return JsonResponse({"status": cluster.status})


@require_http_methods(["POST"])
def review_report(request, report_id):
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({"error": "Officer authentication required."}, status=403)

    import json

    try:
        data = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        data = request.POST

    action = data.get("action", "verify")
    report = get_object_or_404(FarmerReport, id=report_id)

    report.verification_status = "resolved" if action == "reject" else "verified"

    if action == "reject":
        report.rejection_reason = str(data.get("reason", "")).strip()
        report.report_status = "rejected"

    report.save(update_fields=[
        "verification_status",
        "rejection_reason",
        "report_status",
    ])

    OfficerAction.objects.create(
        officer=request.user,
        action_type=f"report_{action}",
        report=report,
        note=str(data.get("reason", "")).strip(),
    )

    return JsonResponse({
        "id": report.id,
        "verification_status": report.verification_status,
    })


@require_http_methods(["POST"])
def clear_demo(request):
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({"error": "Officer authentication required."}, status=403)

    from django.core.management import call_command

    call_command("clear_cropwatch_demo")

    return JsonResponse({"status": "demo data cleared"})


@require_http_methods(["POST"])
def seed_demo(request):
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({"error": "Officer authentication required."}, status=403)

    from django.core.management import call_command

    call_command("seed_cropwatch_demo")
    cluster = OutbreakCluster.objects.filter(
        is_demo=True
    ).order_by("-created_at").first()

    return JsonResponse({
        "status": "demo scenario seeded",
        "cluster_id": cluster.id if cluster else None,
        "demo_location": "Greenfield Agriculture Village, Punjab",
        "synthetic_profile_count": FarmerProfile.objects.filter(is_demo=True).count(),
    })


def demo_status(request):
    cluster = OutbreakCluster.objects.filter(
        is_demo=True
    ).order_by("-created_at").first()

    return JsonResponse({
        "demo_active": cluster is not None,
        "demo_location": "Greenfield Agriculture Village, Punjab",
        "synthetic_reports": FarmerReport.objects.filter(is_demo=True).count(),
        "synthetic_fields": Field.objects.filter(is_demo=True).count(),
        "synthetic_profiles": FarmerProfile.objects.filter(is_demo=True).count(),
        "cluster_id": cluster.id if cluster else None,
    })


# Create your views here.
