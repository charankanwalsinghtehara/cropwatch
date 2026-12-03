
from django.urls import path, re_path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("dashboard/", views.dashboard, name="dashboard"),

    # Authentication
    path("api/auth/csrf/", views.csrf_token, name="csrf_token"),
    path("api/auth/status/", views.auth_status, name="auth_status"),
    path("api/auth/register/", views.register_api, name="register_api"),
    path("api/auth/login/", views.login_api, name="login_api"),
    path("api/auth/logout/", views.logout_api, name="logout_api"),

    # Dashboard and profile
    path("api/dashboard/", views.dashboard_api, name="dashboard_api"),
    path("api/profile/", views.profile_api, name="profile_api"),

    # Crop scans and AI analysis
    path("api/crop-scans/", views.crop_scans_api, name="crop_scans_api"),
    path("api/ai/analyze/", views.ai_analyze, name="ai_analyze"),
    path(
        "api/ai/analyze/feedback/",
        views.ai_analysis_feedback_generic,
        name="ai_analysis_feedback_generic",
    ),
    path("api/ai/analyses/", views.ai_analyses, name="ai_analyses"),
    path(
        "api/ai/analyses/<int:analysis_id>/",
        views.ai_analysis_detail,
        name="ai_analysis_detail",
    ),
    path(
        "api/ai/analyses/<int:analysis_id>/feedback/",
        views.ai_analysis_feedback,
        name="ai_analysis_feedback",
    ),

    # Agriculture information
    path("api/agriculture/pests/", views.agriculture_pests, name="agriculture_pests"),
    path(
        "api/agriculture/pests/<int:pest_id>/",
        views.agriculture_pest_detail,
        name="agriculture_pest_detail",
    ),
    path("api/agriculture/guidance/", views.guidance_api, name="agriculture_guidance"),
    path("api/guidance/", views.guidance_api, name="guidance_api"),

    # Satellite
    path("api/satellite/<int:field_id>/", views.satellite_api, name="satellite_api"),

    # Reports
    path("api/reports/", views.reports_api, name="reports_api"),
    path(
        "api/reports/<int:report_id>/",
        views.report_detail_api,
        name="report_detail_api",
    ),
    path(
        "api/reports/<int:report_id>/review/",
        views.review_report,
        name="review_report",
    ),

    # Fields
    path("api/fields/", views.fields_api, name="fields_api"),
    path(
        "api/fields/<int:field_id>/",
        views.field_detail_api,
        name="field_detail_api",
    ),

    # Notifications
    path("api/notifications/", views.notifications_api, name="notifications_api"),

    # Outbreak clusters
    path("api/clusters/detect/", views.detect_clusters, name="detect_clusters"),
    path(
        "api/clusters/<int:cluster_id>/verify/",
        views.verify_cluster,
        name="verify_cluster",
    ),

    # Demo data
    path("api/demo/seed/", views.seed_demo, name="seed_demo"),
    path("api/demo/clear/", views.clear_demo, name="clear_demo"),
    path("api/demo/status/", views.demo_status, name="demo_status"),

    # React frontend routes
    re_path(
        r"^(?:app(?:/.*)?|login/?|signup/?|forgot-password/?|)$",
        views.react_app,
        name="react_app",
    ),
]
