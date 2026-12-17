from django.urls import path
from .views import (
    StudentLoginView,
    ProfessorLoginView,
    FloorView,
    SectionView,
    ClassScheduleView,
    ProfessorTodayView,
    SlotStatusView,
)

urlpatterns = [
    path("student/login", StudentLoginView.as_view()),
    path("professor/login", ProfessorLoginView.as_view()),
    path("floors/<int:floor>", FloorView.as_view()),
    path("floors/<int:floor>/sections/<str:section>", SectionView.as_view()),
    path("classes/<str:code>/schedule", ClassScheduleView.as_view()),
    path("professor/today", ProfessorTodayView.as_view()),
    path("slots/<int:slot_id>/status", SlotStatusView.as_view()),
]
