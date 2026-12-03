from django.contrib import admin
from .models import Field, FarmerReport, ReportPhoto, ReportVoiceNote, OutbreakCluster, Notification, CropGuidance, FarmerProfile, CropScan, AIAnalysis, AgriculturalPest, SatelliteObservation, OfficerAction

admin.site.register(Field)
admin.site.register(FarmerReport)
admin.site.register(ReportPhoto)
admin.site.register(ReportVoiceNote)
admin.site.register(OutbreakCluster)
admin.site.register(Notification)
admin.site.register(CropGuidance)
admin.site.register(FarmerProfile)
admin.site.register(CropScan)
admin.site.register(AIAnalysis)
admin.site.register(AgriculturalPest)
admin.site.register(SatelliteObservation)
admin.site.register(OfficerAction)

# Register your models here.
