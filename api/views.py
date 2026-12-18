from datetime import timedelta

from django.contrib.auth import authenticate, get_user_model
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from academics.models import Semester
from buildings.models import Classroom, Floor, Section
from schedules.models import ClassOccurrence, StatusHistory, WeeklySchedule

User = get_user_model()

PERIODS = [
    ("08:00", "10:00"), ("10:00", "12:00"),
    ("12:00", "14:00"), ("14:00", "16:00"),
    ("16:00", "18:00"), ("18:00", "20:00"),
]
WEEKDAYS = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"]


def token_response(user):
    refresh = RefreshToken.for_user(user)
    name = user.get_full_name() or user.username
    return {
        "token": str(refresh.access_token),
        "refresh": str(refresh),
        "user": {"id": user.id, "name": name, "role": user.role},
    }


def saturday_of(date):
    return date - timedelta(days=(date.weekday() + 2) % 7)


def schedules_for_date(date):
    semester = Semester.objects.filter(is_active=True).first()
    if not semester or not (semester.start_date <= date <= semester.end_date):
        return WeeklySchedule.objects.none()

    first_week = saturday_of(semester.start_date)
    current_week = saturday_of(date)
    week_number = ((current_week - first_week).days // 7) + 1
    week_type = "even" if week_number % 2 == 0 else "odd"
    weekday = (date.weekday() + 2) % 7

    return WeeklySchedule.objects.filter(
        semester=semester,
        weekday=weekday,
    ).filter(
        Q(week_type="all") | Q(week_type=week_type)
    ).filter(
        Q(valid_from__isnull=True) | Q(valid_from__lte=date)
    ).filter(
        Q(valid_until__isnull=True) | Q(valid_until__gte=date)
    ).select_related("classroom", "course", "professor")

def occurrence_data(schedule, date):
    occurrence, _ = ClassOccurrence.objects.get_or_create(
        schedule=schedule,
        date=date
    )

    weekday = (date.weekday() + 2) % 7

    return {
        "id": occurrence.id,
        "time": (
            f"{schedule.start_time.strftime('%H:%M')}-"
            f"{schedule.end_time.strftime('%H:%M')}"
        ),
        "period": "",
        "free": False,
        "courseCode": schedule.course.code,
        "title": schedule.course.title,
        "teacher": (
            schedule.professor.get_full_name()
            or schedule.professor.username
        ),
        "status": occurrence.status,
        "weekday": weekday,
        "weekdayLabel": WEEKDAYS[weekday],
        "date": date.isoformat(),
    }


class StudentLoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        student_id = str(request.data.get("studentId", "")).strip()
        password = request.data.get("password", "")
        user = User.objects.filter(student_number=student_id, role="student", is_active=True).first()
        if not user or not authenticate(request, username=user.username, password=password):
            return Response({"detail": "اطلاعات ورود صحیح نیست."}, status=status.HTTP_401_UNAUTHORIZED)
        result = token_response(user)
        result["student"] = {"name": result["user"]["name"]}
        return Response(result)


class ProfessorLoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        national_code = str(request.data.get("nationalCode", "")).strip()
        password = request.data.get("password", "")
        user = User.objects.filter(national_code=national_code, role="professor", is_active=True).first()
        if not user or not authenticate(request, username=user.username, password=password):
            return Response({"detail": "اطلاعات ورود صحیح نیست."}, status=status.HTTP_401_UNAUTHORIZED)
        result = token_response(user)
        result["professor"] = {"name": result["user"]["name"], "faculty": user.faculty}
        return Response(result)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        data = {"id": user.id, "name": user.get_full_name() or user.username, "role": user.role}
        if user.role == "professor":
            data["faculty"] = user.faculty
        return Response(data)


class FloorView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, floor):
        floor_obj = get_object_or_404(Floor, number=floor)
        result = []
        for section in floor_obj.sections.all():
            codes = list(section.classrooms.order_by("code").values_list("code", flat=True))
            result.append({
                "id": section.code,
                "from": codes[0] if codes else "",
                "to": codes[-1] if codes else "",
                "count": len(codes),
            })
        return Response({"floor": floor_obj.number, "sections": result})


class SectionView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, floor, section):
        obj = get_object_or_404(Section, floor__number=floor, code=section)
        return Response({"id": obj.code, "classes": list(obj.classrooms.order_by("code").values_list("code", flat=True))})


class ClassScheduleView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, code):
        matches = Classroom.objects.filter(code=code).select_related("section__floor")
        if not matches.exists():
            return Response({"detail": "کلاس پیدا نشد."}, status=404)
        if matches.count() > 1:
            return Response({"detail": "کد کلاس تکراری است؛ کد کلاس‌ها باید یکتا باشد."}, status=409)
        classroom = matches.first()
        try:
            day = int(request.query_params.get("day", 0))
            if not 0 <= day <= 6:
                raise ValueError
        except ValueError:
            return Response({"detail": "روز انتخاب‌شده معتبر نیست."}, status=400)

        today = timezone.localdate()
        week_start = saturday_of(today)
        target_date = week_start + timedelta(days=day)
        schedules = schedules_for_date(target_date).filter(classroom=classroom)
        slots = []
        for start, end in PERIODS:
            schedule = schedules.filter(start_time=start, end_time=end).first()
            if schedule:
                slots.append(occurrence_data(schedule, target_date))
            else:
                slots.append({"id": None, "time": f"{start}-{end}", "period": "", "free": True})

        days = [{"label": WEEKDAYS[i], "date": (week_start + timedelta(days=i)).isoformat()} for i in range(7)]
        return Response({"code": classroom.code, "date": target_date.isoformat(), "days": days,
                         "today": (today - week_start).days, "slots": slots})


class ProfessorTodayView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role != "professor":
            return Response(
                {"detail": "دسترسی غیرمجاز."},
                status=403
            )

        today = timezone.localdate()
        week_start = saturday_of(today)

        slots = []

        for day in range(7):
            target_date = week_start + timedelta(days=day)

            schedules = schedules_for_date(target_date).filter(
                professor=request.user
            )

            for schedule in schedules:
                item = occurrence_data(schedule, target_date)
                item["classCode"] = schedule.classroom.code
                slots.append(item)

        return Response({
            "professor": {
                "name": (
                    request.user.get_full_name()
                    or request.user.username
                ),
                "faculty": request.user.faculty
            },
            "weekStart": week_start.isoformat(),
            "slots": slots
        })

class SlotStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, slot_id):
        if request.user.role not in ("professor", "education", "admin"):
            return Response({"detail": "دسترسی غیرمجاز."}, status=403)
        new_status = request.data.get("status")
        if new_status not in ("pending", "confirmed", "cancelled"):
            return Response({"detail": "وضعیت نامعتبر است."}, status=400)
        occurrence = get_object_or_404(ClassOccurrence.objects.select_related("schedule", "schedule__professor", "schedule__course"), pk=slot_id)
        if request.user.role == "professor" and occurrence.schedule.professor_id != request.user.id:
            return Response({"detail": "این کلاس متعلق به شما نیست."}, status=403)
        with transaction.atomic():
            old_status = occurrence.status
            if old_status != new_status:
                occurrence.status = new_status
                occurrence.save(update_fields=["status", "updated_at"])
                StatusHistory.objects.create(occurrence=occurrence, changed_by=request.user,
                                             old_status=old_status, new_status=new_status)
        return Response(occurrence_data(occurrence.schedule, occurrence.date))
