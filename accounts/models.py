from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        STUDENT = "student", "دانشجو"
        PROFESSOR = "professor", "استاد"
        EDUCATION = "education", "مسئول آموزش"
        ADMIN = "admin", "مدیر سیستم"

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.STUDENT,
    )

    student_number = models.CharField(
        max_length=20,
        unique=True,
        null=True,
        blank=True,
    )

    national_code = models.CharField(
        max_length=10,
        unique=True,
        null=True,
        blank=True,
    )

    faculty = models.CharField(max_length=150, blank=True)

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"
