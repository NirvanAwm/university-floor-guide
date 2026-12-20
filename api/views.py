from datetime import date,timedelta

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

from academics.models import Course, Semester
from buildings.models import Classroom, Floor, Section
from schedules.models import ClassOccurrence, StatusHistory, WeeklySchedule
from academics.models import Course, Semester

from django.utils.dateparse import parse_date, parse_time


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


class EducationLoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        username = str(request.data.get("username", "")).strip()
        password = request.data.get("password", "")

        user = User.objects.filter(
            username=username,
            role="education",
            is_active=True,
        ).first()

        if not user or not authenticate(
            request,
            username=username,
            password=password,
        ):
            return Response(
                {"detail": "اطلاعات ورود صحیح نیست."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        return Response(token_response(user))


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        data = {"id": user.id, "name": user.get_full_name() or user.username, "role": user.role}
        if user.role == "professor":
            data["faculty"] = user.faculty
        return Response(data)



def education_schedule_data(item):
    return {
        "id": item.id,
        "semesterId": item.semester_id,
        "semesterTitle": item.semester.title,
        "classroomId": item.classroom_id,
        "classroom": item.classroom.code,
        "section": item.classroom.section.code,
        "floor": item.classroom.section.floor.number,
        "courseId": item.course_id,
        "courseCode": item.course.code,
        "courseTitle": item.course.title,
        "professorId": item.professor_id,
        "professorName": (
            item.professor.get_full_name() or item.professor.username
        ),
        "weekday": item.weekday,
        "weekdayLabel": item.get_weekday_display(),
        "weekType": item.week_type,
        "weekTypeLabel": item.get_week_type_display(),
        "startTime": item.start_time.strftime("%H:%M"),
        "endTime": item.end_time.strftime("%H:%M"),
        "validFrom": item.valid_from.isoformat() if item.valid_from else None,
        "validUntil": item.valid_until.isoformat() if item.valid_until else None,
    }


def build_education_schedule(data, instance=None):
    def value(key, field):
        if key in data:
            return data[key]
        return getattr(instance, field, None) if instance else None

    try:
        semester_id = int(value("semesterId", "semester_id"))
        classroom_id = int(value("classroomId", "classroom_id"))
        course_id = int(value("courseId", "course_id"))
        professor_id = int(value("professorId", "professor_id"))
        weekday = int(value("weekday", "weekday"))
    except (TypeError, ValueError):
        return None, "شناسه‌ها و روز هفته باید معتبر باشند."

    semester = Semester.objects.filter(pk=semester_id).first()
    classroom = Classroom.objects.filter(pk=classroom_id).first()
    course = Course.objects.filter(pk=course_id).first()
    professor = User.objects.filter(
        pk=professor_id, role="professor", is_active=True
    ).first()

    if not semester or not classroom or not course or not professor:
        return None, "نیم‌سال، کلاس، درس یا استاد معتبر نیست."

    if not 0 <= weekday <= 6:
        return None, "روز هفته نامعتبر است."

    week_type = value("weekType", "week_type")
    if week_type not in ("all", "even", "odd"):
        return None, "نوع هفته نامعتبر است."

    start_time = parse_time(str(value("startTime", "start_time") or ""))
    end_time = parse_time(str(value("endTime", "end_time") or ""))

    if not start_time or not end_time or start_time >= end_time:
        return None, "ساعت شروع و پایان معتبر نیست."

    raw_from = value("validFrom", "valid_from")
    raw_until = value("validUntil", "valid_until")

    valid_from = parse_date(str(raw_from)) if raw_from else None
    valid_until = parse_date(str(raw_until)) if raw_until else None

    if raw_from and not valid_from:
        return None, "تاریخ شروع معتبر نیست."
    if raw_until and not valid_until:
        return None, "تاریخ پایان معتبر نیست."
    if valid_from and valid_until and valid_from > valid_until:
        return None, "تاریخ شروع نمی‌تواند بعد از تاریخ پایان باشد."

    conflicts = WeeklySchedule.objects.filter(
        semester=semester,
        weekday=weekday,
    ).filter(
        Q(classroom=classroom) | Q(professor=professor)
    ).filter(
        start_time__lt=end_time,
        end_time__gt=start_time,
    )

    if week_type != "all":
        conflicts = conflicts.filter(
            Q(week_type="all") | Q(week_type=week_type)
        )

    conflicts = conflicts.filter(
        Q(valid_from__isnull=True)
        | Q(valid_from__lte=valid_until or date.max)
    ).filter(
        Q(valid_until__isnull=True)
        | Q(valid_until__gte=valid_from or date.min)
    )

    if instance:
        conflicts = conflicts.exclude(pk=instance.pk)

    conflict = conflicts.select_related("classroom", "professor").first()

    if conflict:
        if conflict.classroom_id == classroom.id:
            return None, (
                f"این کلاس در این بازه زمانی برنامه دیگری دارد: "
                f"{conflict.classroom.code}"
            )
        return None, (
            "این استاد در این بازه زمانی برنامه دیگری دارد: "
            f"{conflict.professor.get_full_name() or conflict.professor.username}"
        )

    schedule = instance or WeeklySchedule()
    schedule.semester = semester
    schedule.classroom = classroom
    schedule.course = course
    schedule.professor = professor
    schedule.weekday = weekday
    schedule.week_type = week_type
    schedule.start_time = start_time
    schedule.end_time = end_time
    schedule.valid_from = valid_from
    schedule.valid_until = valid_until
    schedule.save()

    return schedule, None


class EducationScheduleListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role not in ("education", "admin"):
            return Response({"detail": "دسترسی غیرمجاز."}, status=403)

        schedules = WeeklySchedule.objects.select_related(
            "semester", "classroom", "classroom__section",
            "classroom__section__floor", "course", "professor",
        ).all()

        search = request.query_params.get("search", "").strip()
        if search:
            schedules = schedules.filter(
                Q(classroom__code__icontains=search)
                | Q(course__code__icontains=search)
                | Q(course__title__icontains=search)
                | Q(professor__first_name__icontains=search)
                | Q(professor__last_name__icontains=search)
                | Q(professor__username__icontains=search)
            )

        weekday = request.query_params.get("weekday")
        if weekday not in (None, ""):
            try:
                weekday = int(weekday)
                if not 0 <= weekday <= 6:
                    raise ValueError
            except ValueError:
                return Response({"detail": "روز هفته نامعتبر است."}, status=400)
            schedules = schedules.filter(weekday=weekday)

        professor = request.query_params.get("professor")
        if professor:
            if not professor.isdigit():
                return Response({"detail": "شناسه استاد نامعتبر است."}, status=400)
            schedules = schedules.filter(professor_id=int(professor))

        semester = request.query_params.get("semester")
        if semester:
            if not semester.isdigit():
                return Response({"detail": "شناسه نیم‌سال نامعتبر است."}, status=400)
            schedules = schedules.filter(semester_id=int(semester))

        result = [education_schedule_data(item) for item in schedules]

        return Response({
            "count": len(result),
            "schedules": result,
        })

    def post(self, request):
        if request.user.role not in ("education", "admin"):
            return Response({"detail": "دسترسی غیرمجاز."}, status=403)

        schedule, error = build_education_schedule(request.data)

        if error:
            return Response({"detail": error}, status=400)

        return Response(education_schedule_data(schedule), status=201)


class EducationOptionsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role not in ("education", "admin"):
            return Response({"detail": "دسترسی غیرمجاز."}, status=403)

        semesters = Semester.objects.all()
        classrooms = Classroom.objects.select_related(
            "section", "section__floor"
        ).order_by("code")
        courses = Course.objects.all().order_by("title")
        professors = User.objects.filter(
            role="professor",
            is_active=True
        ).order_by("first_name", "last_name")

        return Response({
            "semesters": [
                {"id": item.id, "title": item.title}
                for item in semesters
            ],
            "classrooms": [
                {
                    "id": item.id,
                    "code": item.code,
                    "section": item.section.code,
                    "floor": item.section.floor.number,
                }
                for item in classrooms
            ],
            "courses": [
                {
                    "id": item.id,
                    "code": item.code,
                    "title": item.title,
                }
                for item in courses
            ],
            "professors": [
                {
                    "id": item.id,
                    "name": item.get_full_name() or item.username,
                    "faculty": item.faculty,
                }
                for item in professors
            ],
        })


class EducationScheduleDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get_schedule(self, request, schedule_id):
        if request.user.role not in ("education", "admin"):
            return None, Response({"detail": "دسترسی غیرمجاز."}, status=403)

        schedule = WeeklySchedule.objects.select_related(
            "semester", "classroom", "classroom__section",
            "classroom__section__floor", "course", "professor",
        ).filter(pk=schedule_id).first()

        if not schedule:
            return None, Response({"detail": "برنامه پیدا نشد."}, status=404)

        return schedule, None

    def get(self, request, schedule_id):
        schedule, error = self.get_schedule(request, schedule_id)
        if error:
            return error
        return Response(education_schedule_data(schedule))

    def put(self, request, schedule_id):
        schedule, error = self.get_schedule(request, schedule_id)
        if error:
            return error

        updated, validation_error = build_education_schedule(
            request.data, instance=schedule
        )
        if validation_error:
            return Response({"detail": validation_error}, status=400)

        return Response(education_schedule_data(updated))

    def patch(self, request, schedule_id):
        return self.put(request, schedule_id)

    def delete(self, request, schedule_id):
        schedule, error = self.get_schedule(request, schedule_id)
        if error:
            return error

        schedule.delete()
        return Response(status=204)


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
