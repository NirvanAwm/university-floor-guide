from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .views import (
    StudentLoginView, ProfessorLoginView, MeView,
    FloorView, SectionView, ClassScheduleView,
    ProfessorTodayView, SlotStatusView,
    EducationLoginView, EducationScheduleListView,EducationScheduleDetailView,EducationOptionsView,
)

urlpatterns = [
    path("student/login", StudentLoginView.as_view()),
    path("professor/login", ProfessorLoginView.as_view()),
    path("me", MeView.as_view()),
    path("floors/<int:floor>", FloorView.as_view()),
    path("floors/<int:floor>/sections/<str:section>", SectionView.as_view()),
    path("classes/<str:code>/schedule", ClassScheduleView.as_view()),
    path("professor/today", ProfessorTodayView.as_view()),
    path("slots/<int:slot_id>/status", SlotStatusView.as_view()),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path("education/login", EducationLoginView.as_view()),
    path("education/schedules", EducationScheduleListView.as_view()),
    path(
    "education/schedules/<int:schedule_id>",
    EducationScheduleDetailView.as_view(),
    ),
    path("education/options", EducationOptionsView.as_view()),
]
