from django.contrib import admin
from .models import Field, FarmerReport, ReportPhoto, ReportVoiceNote, OutbreakCluster, Notification, CropGuidance

admin.site.register(Field)
admin.site.register(FarmerReport)
admin.site.register(ReportPhoto)
admin.site.register(ReportVoiceNote)
admin.site.register(OutbreakCluster)
admin.site.register(Notification)
admin.site.register(CropGuidance)

# Register your models here.
