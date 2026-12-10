from django.contrib import admin
from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.core import signing
from django.db import transaction
from django.template.response import TemplateResponse
from django.utils import timezone

from .models import StudentProfile


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "student_id", "department", "graduation_year", "academic_verified_at")
    search_fields = ("user__email", "student_id", "user__username")
    fields = ("user", *StudentProfile.ACADEMIC_FIELDS, "academic_verified_at")
    readonly_fields = fields
    actions = ("verify_academic_record",)

    def has_add_permission(self, request):
        return False

    @staticmethod
    def academic_values(profile):
        return [profile.user.email, *(str(getattr(profile, field)) for field in StudentProfile.ACADEMIC_FIELDS)]

    @admin.action(permissions=["change"], description="Verify academic details against university records")
    def verify_academic_record(self, request, queryset):
        profiles = queryset.filter(academic_verified_at__isnull=True, user__is_verified=True).select_related("user")
        salt = "nexus_career.academic_review"
        if request.POST.get("confirm_review"):
            try:
                snapshot = signing.loads(request.POST.get("snapshot", ""), salt=salt, max_age=900)
            except signing.BadSignature:
                self.message_user(request, "This review session expired. Open the records again.", level="error")
                return
            if snapshot["reviewer"] != request.user.pk:
                self.message_user(request, "Open your own review session to approve records.", level="error")
                return
            count = 0
            with transaction.atomic():
                for profile in profiles.select_for_update(of=("self",)):
                    if snapshot["records"].get(str(profile.pk)) != self.academic_values(profile):
                        continue
                    profile.academic_verified_at = timezone.now()
                    profile.save(update_fields=["academic_verified_at"])
                    count += 1
            skipped = len(snapshot["records"]) - count
            self.message_user(request, f"Verified {count} academic record(s). {skipped} changed or were unavailable.")
            return

        profiles = list(profiles)
        if not profiles:
            self.message_user(request, "Select an unreviewed profile with a verified university email.", level="warning")
            return
        snapshot = signing.dumps({
            "reviewer": request.user.pk,
            "records": {str(profile.pk): self.academic_values(profile) for profile in profiles},
        }, salt=salt)
        return TemplateResponse(request, "admin/students/studentprofile/verify_academics.html", {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "Verify academic records",
            "profiles": profiles,
            "snapshot": snapshot,
            "action_checkbox_name": ACTION_CHECKBOX_NAME,
        })
