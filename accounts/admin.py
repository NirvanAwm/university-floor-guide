from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("اطلاعات دانشگاهی", {
            "fields": ("role", "student_number", "national_code", "faculty")
        }),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("اطلاعات دانشگاهی", {
            "fields": ("role", "student_number", "national_code", "faculty")
        }),
    )
    list_display = (
        "username", "first_name", "last_name", "role", "is_active"
    )
    list_filter = ("role", "is_active")
