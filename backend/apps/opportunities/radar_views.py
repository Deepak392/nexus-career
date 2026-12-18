from django.db import transaction, IntegrityError
from django.core.exceptions import ValidationError
from django.utils import timezone
from drf_spectacular.utils import extend_schema, OpenApiTypes
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import radar, radar_verification
from .models import RadarListing, RadarPreference, RadarSync
from .serializers import RecruiterOpportunitySerializer


class Review(serializers.ModelSerializer):
    eligibility_criteria = serializers.JSONField()
    apply_url = serializers.URLField(max_length=500)
    deadline_type = serializers.ChoiceField(choices=RadarListing.DeadlineType.choices, default="FIXED")
    deadline = serializers.DateTimeField(allow_null=True, default=None)
    company = serializers.CharField(max_length=150)
    location = serializers.CharField(max_length=150)

    class Meta:
        model = RadarListing
        fields = ["id", "title", "company", "location", "kind", "deadline_type", "deadline", "source", "apply_url",
                  "eligibility_criteria", "status"]
        read_only_fields = ["source", "status"]

    def validate_apply_url(self, url):
        try:
            return radar.clean_link(url)
        except (ValueError, ValidationError):
            raise serializers.ValidationError("Provide the direct HTTPS employer link.")

    def validate(self, attrs):
        deadline = attrs["deadline"]
        if attrs["deadline_type"] == "FIXED":
            if not deadline or deadline <= timezone.now():
                raise serializers.ValidationError({"deadline": "Choose a future deadline."})
        elif deadline is not None:
            raise serializers.ValidationError({"deadline": "Only fixed deadlines accept a date."})
        elif self.instance.suggestions.get("deadline"):
            raise serializers.ValidationError({"deadline": "Review the fixed deadline supplied by the source."})
        return attrs

    def validate_eligibility_criteria(self, value):
        criteria = RecruiterOpportunitySerializer().validate_eligibility_criteria(value)
        if criteria.get("graduation_years") != [2027]:
            raise serializers.ValidationError("Review must confirm the 2027 batch.")
        return criteria


def role(user):
    if user.role == "IPC_ADMIN":
        return "ipc"
    if user.role == "STUDENT" and user.is_verified:
        return "student"
    raise PermissionDenied("A verified student or IPC account is required.")


class RadarView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        description="List IPC drafts and sync history or the verified student's 2027 matches and preferences.",
        responses={200: OpenApiTypes.OBJECT},
    )
    def get(self, request, pk=None):
        if pk is not None:
            return self.http_method_not_allowed(request)
        if role(request.user) == "ipc":
            rows = RadarListing.objects.order_by("status", "-created_at")
            history = RadarSync.objects.order_by("-created_at").values("imported", "created_at", "success")[:5]
            items = Review(rows, many=True).data
            for item, job in zip(items, rows):
                if job.status == "PENDING":
                    item["suggestions"] = {k: v for k, v in job.suggestions.items() if k != "link_check"}
                if job.status != "REJECTED":
                    item["verification"] = radar_verification.assess(job.suggestions)
                    if job.deadline and job.deadline <= timezone.now():
                        item["verification"]["expired"] = True
            return Response(dict(items=items, history=list(history), enabled=radar.enabled()))
        profile = getattr(request.user, "student_profile", None)
        pref = RadarPreference.objects.filter(student=request.user).first()
        saved = set(pref.saved.values_list("pk", flat=True)) if pref else set()
        applied = set(pref.applied.values_list("pk", flat=True)) if pref else set()
        items = []
        if profile and profile.graduation_year == 2027:
            for job in radar.active():
                result = radar.evaluate_eligibility(job, profile)
                if result["eligible"] is False:
                    continue
                row = Review(job).data
                if not result["eligible"]:
                    row["apply_url"] = None
                items.append(dict(row, eligible=result["eligible"], reasons=result["reasons"],
                                  saved=job.pk in saved, applied=job.pk in applied))
        return Response(dict(items=items, enabled=radar.enabled(), digest=pref.digest if pref else False,
                             alerts=pref.alerts if pref else True))

    @extend_schema(
        description="Use sync or preferences on the collection. Use approve, reject, save, unsave or applied on a listing.",
        request=OpenApiTypes.OBJECT,
        responses={200: OpenApiTypes.OBJECT},
    )
    def post(self, request, pk=None):
        action = request.data.get("action")
        if role(request.user) == "ipc":
            if action == "sync":
                if not radar.enabled():
                    return Response({"detail": "Live RSS imports are paused."}, status=409)
                try:
                    return Response({"imported": radar.sync()})
                except Exception:
                    return Response({"detail": "RSS unavailable. Existing jobs unchanged."}, status=502)
            with transaction.atomic():
                job = get_object_or_404(RadarListing.objects.select_for_update(), pk=pk)
                if action == "reject" and job.status in ("PENDING", "PUBLISHED"):
                    job.status = "REJECTED"
                    job.reviewed_by = request.user
                    job.reviewed_at = timezone.now()
                    job.save()
                    return Response({"status": job.status})
                if action != "approve" or job.status != "PENDING" or request.data.get("confirmed") is not True:
                    raise serializers.ValidationError("Confirm the employer link and all eligibility rules.")
                review = Review(job, data=request.data)
                review.is_valid(raise_exception=True)
                if radar_verification.assess(job.suggestions, review.validated_data["apply_url"])["blocked"]:
                    raise serializers.ValidationError("Resolve the employer link, deadline or batch warning before approval.")
                try:
                    if review.validated_data["apply_url"] != job.suggestions.get("url"):
                        job.suggestions.pop("link_check", None)
                    review.save(status="PUBLISHED", reviewed_by=request.user, reviewed_at=timezone.now())
                except IntegrityError:
                    raise serializers.ValidationError("Duplicate employer application URL.")
                radar.notify([job])
                return Response(review.data)
        if action == "preferences":
            values = {k: request.data[k] for k in ("alerts", "digest") if k in request.data}
            if not values or not all(isinstance(v, bool) for v in values.values()):
                raise serializers.ValidationError("Invalid preference.")
            RadarPreference.objects.update_or_create(student=request.user, defaults=values)
        elif action in ("save", "unsave", "applied"):
            job = get_object_or_404(radar.active(), pk=pk)
            profile = getattr(request.user, "student_profile", None)
            if not profile or profile.graduation_year != 2027 or not radar.evaluate_eligibility(job, profile)["eligible"]:
                raise PermissionDenied()
            pref, _ = RadarPreference.objects.get_or_create(student=request.user)
            if action == "applied":
                pref.applied.add(job)
            elif action == "save":
                pref.saved.add(job)
            else:
                pref.saved.remove(job)
        else:
            raise serializers.ValidationError("Unknown action.")
        return Response({"ok": True})
