"""Re-evaluate a single student only after their changes commit."""
from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.accounts.models import User
from apps.students.models import StudentProfile
from . import radar
from .models import RadarPreference


@receiver(post_save, sender=StudentProfile)
@receiver(post_save, sender=User)
@receiver(post_save, sender=RadarPreference)
def match_after_save(sender, instance, raw, update_fields, created, **kwargs):
    if raw:
        return
    if sender is User:
        if not (instance.is_active and instance.is_verified and instance.role == "STUDENT"):
            return
        fields = {"role", "is_active", "is_verified"}
        user_id = instance.pk
    elif sender is StudentProfile:
        if not instance.academic_verified_at or instance.graduation_year != 2027:
            return
        fields = {"academic_verified_at", "skills", "department", "degree_programme", "cgpa", "graduation_year"}
        user_id = instance.user_id
    else:
        # The first preference row can be created just before marking a job applied.
        if created or not instance.alerts:
            return
        fields = {"alerts"}
        user_id = instance.student_id
    if update_fields is not None and fields.isdisjoint(update_fields):
        return

    def send_matches():
        profile_id = radar.verified_profiles().filter(user_id=user_id).values_list("pk", flat=True).first()
        if profile_id is not None:
            radar.notify(radar.active(), catchup_ids=[profile_id])

    # A transient notification failure must not fail a committed verification.
    # The scheduled pass retries any missing matches.
    transaction.on_commit(send_matches, robust=True)
