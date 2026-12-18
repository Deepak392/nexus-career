from django.conf import settings
from django.db import models


class RadarListing(models.Model):
    suggestions = models.JSONField(default=dict, editable=False)
    source = models.URLField(unique=True, max_length=500)
    title = models.CharField(max_length=200)
    company = models.CharField(max_length=150, blank=True)
    location = models.CharField(max_length=150, blank=True)
    kind = models.CharField(max_length=16, choices=[("JOB", "Job"), ("INTERNSHIP", "Internship")], default="JOB")
    apply_url = models.URLField(max_length=500, unique=True, null=True)
    class DeadlineType(models.TextChoices):
        FIXED = "FIXED", "Fixed application deadline"
        ROLLING = "ROLLING", "Rolling applications"
        UNDISCLOSED = "UNDISCLOSED", "Deadline not disclosed"

    deadline_type = models.CharField(max_length=12, choices=DeadlineType, default=DeadlineType.FIXED,
                                     db_default="FIXED")
    deadline = models.DateTimeField(null=True)
    eligibility_criteria = models.JSONField(default=dict)
    status = models.CharField(max_length=12, default="PENDING")
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT)
    reviewed_at = models.DateTimeField(null=True)

    @property
    def required_skills(self):
        return []  # Stored within eligibility_criteria for the shared evaluator.


class RadarPreference(models.Model):
    student = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    digest = models.BooleanField(default=False)
    alerts = models.BooleanField(default=True)
    last_digest = models.DateField(null=True)
    saved = models.ManyToManyField(RadarListing, related_name="saved_by")
    applied = models.ManyToManyField(RadarListing, related_name="applied_by")


class RadarSync(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    imported = models.PositiveIntegerField(default=0)
    success = models.BooleanField()
