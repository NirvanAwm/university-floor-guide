from datetime import date, time

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from academics.models import Course, Semester
from buildings.models import Floor, Section, Classroom
from schedules.models import (
    WeeklySchedule,
    ClassOccurrence,
    StatusHistory,
)

User = get_user_model()


class UniversityAPITests(APITestCase):

    def setUp(self):
        # Create users
        self.professor = User.objects.create_user(
            username="professor1",
            password="Demo12345",
            national_code="1111111111",
            role="professor",
            first_name="Test",
            last_name="Professor",
            faculty="Engineering",
        )

        self.other_professor = User.objects.create_user(
            username="professor2",
            password="Demo12345",
            national_code="2222222222",
            role="professor",
        )

        self.education = User.objects.create_user(
            username="education1",
            password="Demo12345",
            role="education",
        )

        self.admin = User.objects.create_user(
            username="admin1",
            password="Demo12345",
            role="admin",
        )

        self.student = User.objects.create_user(
            username="student1",
            password="Demo12345",
            student_number="30001",
            role="student",
        )

        # Create semester and academic data
        self.semester = Semester.objects.create(
            title="Test Semester",
            start_date=date(2026, 9, 1),
            end_date=date(2027, 2, 1),
            is_active=True,
        )

        self.course = Course.objects.create(
            code="TEST101",
            title="Test Course",
        )

        # Create classroom
        floor = Floor.objects.create(
            number=1,
            title="First Floor",
        )

        section = Section.objects.create(
            floor=floor,
            code="A",
        )

        classroom = Classroom.objects.create(
            section=section,
            code="A101",
        )

        # Create weekly schedule
        self.schedule = WeeklySchedule.objects.create(
            semester=self.semester,
            classroom=classroom,
            course=self.course,
            professor=self.professor,
            weekday=0,
            week_type="all",
            start_time=time(8, 0),
            end_time=time(10, 0),
        )

        self.other_schedule = WeeklySchedule.objects.create(
            semester=self.semester,
            classroom=classroom,
            course=self.course,
            professor=self.other_professor,
            weekday=1,
            week_type="all",
            start_time=time(10, 0),
            end_time=time(12, 0),
        )

        self.occurrence = ClassOccurrence.objects.create(
            schedule=self.schedule,
            date=date(2026, 12, 19),
        )

        self.other_occurrence = ClassOccurrence.objects.create(
            schedule=self.other_schedule,
            date=date(2026, 12, 20),
        )

    def test_professor_login_success(self):
        response = self.client.post(
            "/api/professor/login",
            {
                "nationalCode": "1111111111",
                "password": "Demo12345",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("token", response.data)
        self.assertEqual(response.data["user"]["role"], "professor")

    def test_professor_login_invalid_password(self):
        response = self.client.post(
            "/api/professor/login",
            {
                "nationalCode": "1111111111",
                "password": "WrongPassword",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_authenticated_user_can_access_me(self):
        self.client.force_authenticate(user=self.professor)

        response = self.client.get("/api/me")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["role"], "professor")

    def test_unauthenticated_user_cannot_access_me(self):
        response = self.client.get("/api/me")

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_professor_can_update_own_class(self):
        self.client.force_authenticate(user=self.professor)

        response = self.client.post(
            f"/api/slots/{self.occurrence.id}/status",
            {"status": "confirmed"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.occurrence.refresh_from_db()
        self.assertEqual(self.occurrence.status, "confirmed")

        self.assertEqual(
            StatusHistory.objects.filter(
                occurrence=self.occurrence
            ).count(),
            1,
        )

    def test_professor_cannot_update_another_professors_class(self):
        self.client.force_authenticate(user=self.professor)

        response = self.client.post(
            f"/api/slots/{self.other_occurrence.id}/status",
            {"status": "cancelled"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        self.other_occurrence.refresh_from_db()
        self.assertEqual(self.other_occurrence.status, "pending")

    def test_education_can_update_any_class(self):
        self.client.force_authenticate(user=self.education)

        response = self.client.post(
            f"/api/slots/{self.other_occurrence.id}/status",
            {"status": "confirmed"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.other_occurrence.refresh_from_db()
        self.assertEqual(self.other_occurrence.status, "confirmed")

    def test_admin_can_update_any_class(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            f"/api/slots/{self.other_occurrence.id}/status",
            {"status": "cancelled"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.other_occurrence.refresh_from_db()
        self.assertEqual(self.other_occurrence.status, "cancelled")

    def test_student_cannot_update_class_status(self):
        self.client.force_authenticate(user=self.student)

        response = self.client.post(
            f"/api/slots/{self.occurrence.id}/status",
            {"status": "confirmed"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_invalid_status_is_rejected(self):
        self.client.force_authenticate(user=self.professor)

        response = self.client.post(
            f"/api/slots/{self.occurrence.id}/status",
            {"status": "unknown"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        self.occurrence.refresh_from_db()
        self.assertEqual(self.occurrence.status, "pending")

    def test_unchanged_status_does_not_create_history(self):
        self.client.force_authenticate(user=self.professor)

        response = self.client.post(
            f"/api/slots/{self.occurrence.id}/status",
            {"status": "pending"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertEqual(
            StatusHistory.objects.filter(
                occurrence=self.occurrence
            ).count(),
            0,
        )