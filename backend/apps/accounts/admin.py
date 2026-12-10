from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from apps.students.models import StudentProfile

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = (
        "username",
        "email",
        "role",
        "is_verified",
        "is_active",
        "is_staff",
    )
    list_filter = ("role", "is_verified", "is_active", "is_staff")
    search_fields = ("username", "email", "first_name", "last_name")
    ordering = ("username",)

    fieldsets = UserAdmin.fieldsets + (
        (
            "Nexus Career access",
            {"fields": ("role", "is_verified")},
        ),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        (
            "Nexus Career access",
            {"fields": ("email", "role", "is_verified")},
        ),
    )

    def save_model(self, request, obj, form, change):
        invalidate = change and bool({"email", "role"}.intersection(form.changed_data))
        if invalidate and obj.role == User.Role.STUDENT:
            obj.is_verified = False
        super().save_model(request, obj, form, change)
        if invalidate:
            StudentProfile.objects.filter(user=obj).update(academic_verified_at=None)
