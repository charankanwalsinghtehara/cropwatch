from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("api/reports/", views.reports_api, name="reports_api"),
    path("api/fields/", views.fields_api, name="fields_api"),
    path("api/notifications/", views.notifications_api, name="notifications_api"),
    path("api/guidance/", views.guidance_api, name="guidance_api"),
    path("api/clusters/detect/", views.detect_clusters, name="detect_clusters"),
    path("api/clusters/<int:cluster_id>/verify/", views.verify_cluster, name="verify_cluster"),
    path("api/demo/seed/", views.seed_demo, name="seed_demo"),
]
