from django.conf import settings
from django.db import models


class Notification(models.Model):
    class NotificationType(models.TextChoices):
        RADAR = "RADAR", "Opportunity Radar"
        APPLICATION_SUBMITTED = "APPLICATION_SUBMITTED", "Application submitted"
        APPLICATION_STATUS_UPDATED = "APPLICATION_STATUS_UPDATED", "Application status updated"
        APPLICATION_STATUS_CHANGED = "APPLICATION_STATUS_CHANGED", "Application status changed"
        REFERRAL_REQUEST = "REFERRAL_REQUEST", "New referral request"
        REFERRAL_STATUS = "REFERRAL_STATUS", "Referral request update"
        REFERRAL_MORE_INFO = "REFERRAL_MORE_INFO", "More information requested"
        OPPORTUNITY_APPROVED = "OPPORTUNITY_APPROVED", "Opportunity approved"
        OPPORTUNITY_REJECTED = "OPPORTUNITY_REJECTED", "Opportunity rejected"

    deduplication_key = models.CharField(
        max_length=255,
        unique=True,
        null=True,
        blank=True,
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    notification_type = models.CharField(
        max_length=40,
        choices=NotificationType.choices,
    )
    title = models.CharField(max_length=160)
    message = models.CharField(max_length=500)
    application = models.ForeignKey(
        "applications.Application",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="notifications",
    )
    referral_request = models.ForeignKey(
        "alumni.ReferralRequest",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="notifications",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "notifications"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["recipient", "read_at", "created_at"],
                name="notif_recipient_read_idx",
            ),
        ]

    def __str__(self):
        return f"{self.recipient.username}: {self.title}"
