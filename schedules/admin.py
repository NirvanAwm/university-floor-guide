from django.contrib import admin
from .models import WeeklySchedule, ClassOccurrence, StatusHistory

admin.site.register(WeeklySchedule)
admin.site.register(ClassOccurrence)
admin.site.register(StatusHistory)
