from django.conf import settings
from django.db import models


class WeeklySchedule(models.Model):
    class WeekType(models.TextChoices):
        ALL = "all", "تمام هفته‌ها"
        EVEN = "even", "هفته زوج"
        ODD = "odd", "هفته فرد"

    class Weekday(models.IntegerChoices):
        SATURDAY = 0, "شنبه"
        SUNDAY = 1, "یکشنبه"
        MONDAY = 2, "دوشنبه"
        TUESDAY = 3, "سه‌شنبه"
        WEDNESDAY = 4, "چهارشنبه"
        THURSDAY = 5, "پنجشنبه"
        FRIDAY = 6, "جمعه"

    semester = models.ForeignKey(
        "academics.Semester",
        on_delete=models.CASCADE,
        related_name="schedules",
    )
    classroom = models.ForeignKey(
        "buildings.Classroom",
        on_delete=models.CASCADE,
        related_name="schedules",
    )
    course = models.ForeignKey(
        "academics.Course",
        on_delete=models.PROTECT,
        related_name="schedules",
    )
    professor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="teaching_schedules",
        limit_choices_to={"role": "professor"},
    )

    weekday = models.IntegerField(choices=Weekday.choices)
    week_type = models.CharField(
        max_length=10,
        choices=WeekType.choices,
        default=WeekType.ALL,
    )

    start_time = models.TimeField()
    end_time = models.TimeField()

    valid_from = models.DateField(null=True, blank=True)
    valid_until = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["weekday", "start_time"]

    def __str__(self):
        return f"{self.course} - {self.classroom}"


class ClassOccurrence(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار تعیین وضعیت"
        CONFIRMED = "confirmed", "برگزار می‌شود"
        CANCELLED = "cancelled", "لغو شده"

    schedule = models.ForeignKey(
        WeeklySchedule,
        on_delete=models.CASCADE,
        related_name="occurrences",
    )
    date = models.DateField()
    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.PENDING,
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["date"]
        constraints = [
            models.UniqueConstraint(
                fields=["schedule", "date"],
                name="unique_occurrence_per_schedule_date",
            )
        ]

    def __str__(self):
        return f"{self.schedule} - {self.date}"


class StatusHistory(models.Model):
    occurrence = models.ForeignKey(
        ClassOccurrence,
        on_delete=models.CASCADE,
        related_name="history",
    )
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
    )
    old_status = models.CharField(max_length=15)
    new_status = models.CharField(max_length=15)
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-changed_at"]

    def __str__(self):
        return f"{self.occurrence} - {self.new_status}"
