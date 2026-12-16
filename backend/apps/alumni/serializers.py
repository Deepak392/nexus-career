
from urllib.parse import urlparse

from django.contrib.auth import get_user_model
from rest_framework import serializers

from apps.students.validators import validate_pdf_resume
from apps.opportunities.models import Opportunity

from .models import AlumniProfile, ReferralRequest, ReferralRequestHistory

User = get_user_model()


class AlumniProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    full_name = serializers.SerializerMethodField()
    email = serializers.EmailField(source="user.email", read_only=True)
    has_graduation_proof = serializers.SerializerMethodField()

    class Meta:
        model = AlumniProfile
        fields = [
            "id",
            "username",
            "full_name",
            "email",
            "department",
            "degree_programme",
            "graduation_year",
            "current_company",
            "designation",
            "industry",
            "linkedin_url",
            "is_open_to_referrals",
            "verification_status",
            "verification_rejection_reason",
            "verified_at",
            "has_graduation_proof",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "username",
            "full_name",
            "email",
            "verification_status",
            "verification_rejection_reason",
            "verified_at",
            "has_graduation_proof",
            "created_at",
            "updated_at",
        ]

    def get_has_graduation_proof(self, obj) -> bool:
        return bool(obj.graduation_proof and obj.graduation_proof.name)

    def get_full_name(self, obj) -> str:
        return obj.user.get_full_name() or obj.user.username

    def validate_graduation_year(self, value):
        if value <= 0:
            raise serializers.ValidationError(
                "Graduation year must be greater than zero."
            )
        return value

    def validate_linkedin_url(self, value):
        if not value:
            return value

        parsed = urlparse(value)
        hostname = (parsed.hostname or "").lower()

        if (
            parsed.scheme != "https"
            or not (
                hostname == "linkedin.com"
                or hostname.endswith(".linkedin.com")
            )
        ):
            raise serializers.ValidationError(
                "Enter a valid HTTPS LinkedIn profile URL."
            )

        return value


class AlumniSearchSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = AlumniProfile
        fields = [
            "id",
            "full_name",
            "department",
            "degree_programme",
            "graduation_year",
            "current_company",
            "designation",
            "industry",
            "linkedin_url",
            "is_open_to_referrals",
        ]

    def get_full_name(self, obj) -> str:
        return obj.user.get_full_name() or obj.user.username


class ReferralRequestHistorySerializer(serializers.ModelSerializer):
    changed_by_username = serializers.CharField(
        source="changed_by.username",
        read_only=True,
    )

    class Meta:
        model = ReferralRequestHistory
        fields = [
            "id",
            "event",
            "previous_status",
            "new_status",
            "changed_by_username",
            "note",
            "created_at",
        ]
        read_only_fields = fields


class ReferralRequestSerializer(serializers.ModelSerializer):
    student_username = serializers.CharField(
        source="student.username",
        read_only=True,
    )
    student_name = serializers.SerializerMethodField()
    student_department = serializers.SerializerMethodField()
    student_graduation_year = serializers.SerializerMethodField()
    alumni_name = serializers.SerializerMethodField()
    alumni_company = serializers.CharField(
        source="alumni_profile.current_company",
        read_only=True,
    )
    alumni_designation = serializers.CharField(
        source="alumni_profile.designation",
        read_only=True,
    )
    opportunity_id = serializers.IntegerField(
        source="opportunity.id",
        read_only=True,
        allow_null=True,
    )
    opportunity_title = serializers.CharField(
        source="opportunity.title",
        read_only=True,
        allow_null=True,
    )
    has_resume = serializers.SerializerMethodField()
    history = ReferralRequestHistorySerializer(many=True, read_only=True)

    class Meta:
        model = ReferralRequest
        fields = [
            "id",
            "student_username",
            "student_name",
            "student_department",
            "student_graduation_year",
            "alumni_name",
            "alumni_company",
            "alumni_designation",
            "opportunity_url",
            "opportunity_id",
            "opportunity_title",
            "note",
            "has_resume",
            "status",
            "history",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_student_name(self, obj):
        return obj.student.get_full_name() or obj.student.username

    def get_student_department(self, obj):
        profile = getattr(obj.student, "student_profile", None)
        return profile.department if profile else ""

    def get_student_graduation_year(self, obj):
        profile = getattr(obj.student, "student_profile", None)
        return profile.graduation_year if profile else None

    def get_alumni_name(self, obj):
        user = obj.alumni_profile.user
        return user.get_full_name() or user.username

    def get_has_resume(self, obj):
        return bool(obj.resume and obj.resume.name)


class ReferralRequestCreateSerializer(serializers.Serializer):
    alumni_profile_id = serializers.IntegerField(min_value=1)

    opportunity = serializers.PrimaryKeyRelatedField(
        queryset=Opportunity.objects.all(),
        required=False,
    )
    opportunity_url = serializers.URLField(
        max_length=500,
        required=False,
    )

    resume = serializers.FileField(
        allow_empty_file=False,
        validators=[validate_pdf_resume],
    )
    note = serializers.CharField(max_length=2000, trim_whitespace=True)

    def validate_alumni_profile_id(self, value):
        profile = AlumniProfile.objects.filter(
            pk=value,
            verification_status=AlumniProfile.VerificationStatus.VERIFIED,
            is_open_to_referrals=True,
        ).first()

        if profile is None:
            raise serializers.ValidationError(
                "This alumni profile is unavailable for referral requests."
            )

        self.context["alumni_profile"] = profile
        return value

    def validate_opportunity(self, value):
        if not value.is_open:
            raise serializers.ValidationError(
                "This opportunity is not currently open."
            )
        return value

    def validate(self, attrs):
        has_opportunity = "opportunity" in attrs
        has_url = "opportunity_url" in attrs

        if has_opportunity == has_url:
            raise serializers.ValidationError(
                "Provide exactly one of opportunity or opportunity_url."
            )

        return attrs

    def validate_note(self, value):
        if len(value.strip()) < 10:
            raise serializers.ValidationError(
                "Please provide at least 10 characters about the referral request."
            )
        return value.strip()


class ReferralRequestActionSerializer(serializers.Serializer):
    note = serializers.CharField(
        max_length=1000,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
    )

    def validate_note(self, value):
        return value.strip()


class GraduationProofUploadSerializer(serializers.Serializer):
    graduation_proof = serializers.FileField(
        allow_empty_file=False,
        validators=[validate_pdf_resume],
    )


class AlumniVerificationActionSerializer(serializers.Serializer):
    reason = serializers.CharField(
        max_length=1000,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
    )

    def validate_reason(self, value):
        return value.strip()

    def validate(self, attrs):
        if self.context.get("reject") and len(attrs.get("reason", "")) < 10:
            raise serializers.ValidationError({"reason": "Provide at least 10 characters explaining the rejection."})
        return attrs


class AlumniEngagementMetricsSerializer(serializers.Serializer):
    total = serializers.IntegerField()
    pending = serializers.IntegerField()
    accepted = serializers.IntegerField()
    referred = serializers.IntegerField()
    declined = serializers.IntegerField()
    student_interactions = serializers.IntegerField()
    is_open_to_referrals = serializers.BooleanField()
    verification_status = serializers.ChoiceField(
        choices=AlumniProfile.VerificationStatus.choices
    )


class AlumniVerificationSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=[AlumniProfile.VerificationStatus.VERIFIED, AlumniProfile.VerificationStatus.REJECTED],
        required=True,
        help_text="Verification decision: VERIFIED or REJECTED.",
    )
    rejection_reason = serializers.CharField(
        max_length=1000,
        required=False,
        allow_blank=True,
        default="",
        help_text="Mandatory explanation if status is REJECTED.",
    )

    def validate(self, attrs):
        status_val = attrs.get("status")
        reason = attrs.get("rejection_reason", "").strip()

        if status_val == AlumniProfile.VerificationStatus.REJECTED and len(reason) < 10:
            raise serializers.ValidationError(
                {"rejection_reason": "Provide at least 10 characters explaining the rejection."}
            )

        attrs["rejection_reason"] = reason
        return attrs


class AlumniVerificationResponseSerializer(serializers.Serializer):
    id = serializers.IntegerField(help_text="Identifier of the alumni profile.")
    user_id = serializers.IntegerField(help_text="User ID of the alumnus.")
    username = serializers.CharField(help_text="Username of the alumnus.")
    verification_status = serializers.CharField(help_text="Updated verification status.")
    department = serializers.CharField(help_text="Department.")
    degree_programme = serializers.CharField(help_text="Degree programme.")
    graduation_year = serializers.IntegerField(help_text="Graduation year.")
    graduation_proof = serializers.CharField(allow_null=True, required=False, help_text="Authenticated evidence download path.")
    rejection_reason = serializers.CharField(required=False, allow_blank=True)
    verified_by = serializers.IntegerField(allow_null=True, required=False)
    verified_at = serializers.DateTimeField(allow_null=True, required=False)
    updated_at = serializers.DateTimeField(help_text="Timestamp of update.")
