
import random
from datetime import time, timedelta
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.db import transaction

from academics.models import Course, Semester
from buildings.models import Classroom
from schedules.models import ClassOccurrence, StatusHistory, WeeklySchedule


User = get_user_model()

# اطلاعات ورود استادهای آزمایشی
DEMO_PASSWORD = "Demo12345"
DEMO_SEMESTER_TITLE = "نیم‌سال نمایشی ۱۴۰۵-۱۴۰۶"

PERIODS = [
    ("08:00", "10:00"),
    ("10:00", "12:00"),
    ("12:00", "14:00"),
    ("14:00", "16:00"),
    ("16:00", "18:00"),
    ("18:00", "20:00"),
]

COURSES = [
    ("سیستم‌های عامل", "140501"),
    ("ریاضی ۲", "140502"),
    ("شبکه‌های کامپیوتری", "140503"),
    ("معادلات دیفرانسیل", "140504"),
    ("معماری کامپیوتر", "140505"),
    ("فیزیک ۲", "140506"),
    ("هوش مصنوعی", "140507"),
    ("آمار و احتمال", "140508"),
    ("ساختمان داده‌ها", "140509"),
    ("پایگاه داده", "140510"),
]

PROFESSORS = [
    ("علی", "اکبری", "مهندسی کامپیوتر"),
    ("محمد", "محمدی", "علوم پایه"),
    ("حسین", "موسوی", "مهندسی کامپیوتر"),
    ("رضا", "رضایی", "علوم پایه"),
    ("امیر", "صادقی", "مهندسی کامپیوتر"),
    ("مهدی", "کریمی", "علوم پایه"),
    ("احمد", "تهرانی", "مهندسی کامپیوتر"),
    ("سعید", "رحیمی", "مهندسی کامپیوتر"),
    ("حامد", "حسینی", "مهندسی کامپیوتر"),
    ("مجید", "شریفی", "مهندسی کامپیوتر"),
]


def saturday_of(value):
    return value - timedelta(days=(value.weekday() + 2) % 7)


@transaction.atomic
def populate():
    print("شروع ساخت اطلاعات نمایشی...")

    # بررسی کلاس‌ها
    classrooms = list(
        Classroom.objects.select_related("section", "section__floor").order_by(
            "section__code", "code"
        )
    )

    if len(classrooms) != 44:
        raise ValueError(
            f"تعداد کلاس‌ها باید ۴۴ باشد؛ تعداد فعلی: {len(classrooms)}"
        )

    classroom_codes = [classroom.code for classroom in classrooms]
    if len(classroom_codes) != len(set(classroom_codes)):
        raise ValueError("کد کلاس‌ها تکراری است؛ ابتدا باید کدها یکتا شوند.")

    # ساخت یا به‌روزرسانی نیم‌سال نمایشی
    today = timezone.localdate()
    week_start = saturday_of(today)

    semester, _ = Semester.objects.update_or_create(
        title=DEMO_SEMESTER_TITLE,
        defaults={
            "start_date": week_start - timedelta(weeks=4),
            "end_date": week_start + timedelta(weeks=16),
            "is_active": True,
        },
    )

    # فقط نیم‌سال نمایشی فعال باشد تا API برنامه اشتباهی انتخاب نکند.
    Semester.objects.exclude(pk=semester.pk).filter(
        is_active=True
    ).update(is_active=False)

    # حذف برنامه‌های نمایشی قبلی؛ جلسات و تاریخچه‌های وابسته نیز حذف می‌شوند.
    WeeklySchedule.objects.filter(semester=semester).delete()

    # ساخت درس‌ها
    courses = []
    for title, code in COURSES:
        course, _ = Course.objects.update_or_create(
            code=f"DEMO-{code}",
            defaults={"title": title},
        )
        courses.append(course)

    # ساخت ۱۰ حساب استاد آزمایشی
    professors = []

    for index, (first_name, last_name, faculty) in enumerate(PROFESSORS, start=1):
        national_code = f"99012345{index:02d}"
        username = national_code

        professor, _ = User.objects.update_or_create(
            username=username,
            defaults={
                "first_name": first_name,
                "last_name": last_name,
                "national_code": national_code,
                "faculty": faculty,
                "role": "professor",
                "is_active": True,
                "email": f"{username}@example.com",
            },
        )

        professor.set_password(DEMO_PASSWORD)
        professor.save()
        professors.append(professor)

    # ساخت برنامه‌های تصادفی
    professor_counts = {professor.pk: 0 for professor in professors}
    created_schedules = 0
    created_occurrences = 0

    status_choices = [
        "pending",
        "pending",
        "confirmed",
        "confirmed",
        "cancelled",
    ]

    for weekday in range(7):
        target_date = week_start + timedelta(days=weekday)

        for start, end in PERIODS:
            # در هر بازه، تعدادی از کلاس‌ها ارائه دارند و بقیه آزادند.
            selected_classrooms = random.sample(
                classrooms,
                random.randint(4, 9),
            )

            busy_professors = set()

            for classroom in selected_classrooms:
                available_professors = [
                    professor
                    for professor in professors
                    if professor.pk not in busy_professors
                ]

                if not available_professors:
                    continue

                # استادهایی که ارائه کمتری دارند، شانس بیشتری می‌گیرند.
                min_count = min(
                    professor_counts[p.pk] for p in available_professors
                )
                least_used = [
                    p for p in available_professors
                    if professor_counts[p.pk] == min_count
                ]

                professor = random.choice(least_used)
                busy_professors.add(professor.pk)
                professor_counts[professor.pk] += 1

                schedule = WeeklySchedule.objects.create(
                    semester=semester,
                    classroom=classroom,
                    course=random.choice(courses),
                    professor=professor,
                    weekday=weekday,
                    week_type="all",
                    start_time=time.fromisoformat(start),
                    end_time=time.fromisoformat(end),
                )

                created_schedules += 1

                # برای هفته جاری وضعیت‌های متنوع ثبت می‌کنیم.
                initial_status = random.choice(status_choices)

                occurrence = ClassOccurrence.objects.create(
                    schedule=schedule,
                    date=target_date,
                    status=initial_status,
                )
                created_occurrences += 1

                # برای وضعیت‌های تغییرکرده، تاریخچه هم ثبت می‌شود.
                if initial_status != "pending":
                    StatusHistory.objects.create(
                        occurrence=occurrence,
                        changed_by=professor,
                        old_status="pending",
                        new_status=initial_status,
                    )

    print("\nاطلاعات نمایشی با موفقیت ساخته شد.")
    print(f"تعداد کلاس‌ها: {len(classrooms)}")
    print(f"تعداد درس‌ها: {len(courses)}")
    print(f"تعداد استادها: {len(professors)}")
    print(f"تعداد برنامه‌های هفتگی: {created_schedules}")
    print(f"تعداد جلسات هفته جاری: {created_occurrences}")

    print("\nاطلاعات ورود استادها:")
    print(f"رمز عبور همه استادها: {DEMO_PASSWORD}")

    for professor in professors:
        print(
            f"نام کاربری: {professor.username} | "
            f"کد ملی آزمایشی: {professor.national_code} | "
            f"تعداد ارائه: {professor_counts[professor.pk]}"
        )

populate()