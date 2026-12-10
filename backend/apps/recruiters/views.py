from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.opportunities.models import Opportunity
from apps.opportunities.serializers import RecruiterOpportunitySerializer

from .models import Company, RecruiterProfile, WorkflowAuditEvent
from .permissions import IsRecruiter
from .serializers import CompanyProfileSerializer


class CompanyProfileView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsRecruiter]

    @staticmethod
    def get_profile(user):
        try:
            return user.recruiter_profile
        except RecruiterProfile.DoesNotExist:
            return None

    @extend_schema(responses=CompanyProfileSerializer)
    def get(self, request):
        profile = self.get_profile(request.user)
        if profile is None:
            return Response(
                {"detail": "Create a company profile first."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(CompanyProfileSerializer(profile.company).data)

    @extend_schema(request=CompanyProfileSerializer, responses={201: CompanyProfileSerializer})
    @transaction.atomic
    def post(self, request):
        if self.get_profile(request.user) is not None:
            raise ValidationError(
                {"detail": "Your recruiter account already has a company profile."}
            )
        serializer = CompanyProfileSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        company = serializer.save(
            verification_status=Company.VerificationStatus.PENDING
        )
        RecruiterProfile.objects.create(
            user=request.user,
            company=company,
            work_email=company.contact_email,
            contact_phone=company.contact_phone,
        )
        WorkflowAuditEvent.objects.create(
            actor=request.user,
            object_type=WorkflowAuditEvent.ObjectType.COMPANY,
            object_id=company.pk,
            action=WorkflowAuditEvent.Action.COMPANY_CREATED,
        )
        return Response(
            CompanyProfileSerializer(company).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(request=CompanyProfileSerializer, responses=CompanyProfileSerializer)
    @transaction.atomic
    def patch(self, request):
        profile = self.get_profile(request.user)
        if profile is None:
            return Response(
                {"detail": "Create a company profile first."},
                status=status.HTTP_404_NOT_FOUND,
            )
        company = profile.company
        serializer = CompanyProfileSerializer(
            company,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        company = serializer.save()

        # Company details must be reviewed again after a profile change.
        company.verification_status = Company.VerificationStatus.PENDING
        company.verification_rejection_reason = ""
        company.verified_by = None
        company.verified_at = None
        company.reviewed_by = None
        company.reviewed_at = None
        company.save(
            update_fields=[
                "verification_status",
                "verification_rejection_reason",
                "verified_by",
                "verified_at",
                "reviewed_by",
                "reviewed_at",
                "updated_at",
            ]
        )
        invalidated_opportunities = Opportunity.objects.filter(
            company=company,
            status__in=[
                Opportunity.Status.PUBLISHED,
                Opportunity.Status.PENDING_APPROVAL,
            ],
        ).update(
            status=Opportunity.Status.DRAFT,
            approved_by=None,
            approved_at=None,
            published_at=None,
            rejection_reason="",
            updated_at=timezone.now(),
        )
        WorkflowAuditEvent.objects.create(
            actor=request.user,
            object_type=WorkflowAuditEvent.ObjectType.COMPANY,
            object_id=company.pk,
            action=WorkflowAuditEvent.Action.COMPANY_PROFILE_UPDATED,
            details={
                "opportunities_returned_to_draft": invalidated_opportunities,
            },
        )
        return Response(CompanyProfileSerializer(company).data)


class RecruiterOpportunityViewSet(viewsets.ModelViewSet):
    serializer_class = RecruiterOpportunitySerializer
    permission_classes = [permissions.IsAuthenticated, IsRecruiter]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_recruiter_profile(self):
        try:
            return self.request.user.recruiter_profile
        except RecruiterProfile.DoesNotExist:
            return None

    def get_queryset(self):
        profile = self.get_recruiter_profile()
        if profile is None:
            return Opportunity.objects.none()
        return (
            Opportunity.objects.filter(company=profile.company)
            .select_related("company", "created_by", "approved_by")
            .order_by("-created_at", "-pk")
        )

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        response.data["status_counts"] = self.get_queryset().aggregate(
            draft=Count("pk", filter=Q(status=Opportunity.Status.DRAFT)),
            pending=Count("pk", filter=Q(status=Opportunity.Status.PENDING_APPROVAL)),
            published=Count("pk", filter=Q(status=Opportunity.Status.PUBLISHED)),
        )
        return response

    def perform_create(self, serializer):
        profile = self.get_recruiter_profile()
        if profile is None:
            raise ValidationError(
                {"detail": "Create a company profile before posting opportunities."}
            )
        serializer.save(
            company=profile.company,
            created_by=self.request.user,
            status=Opportunity.Status.DRAFT,
        )

    def perform_update(self, serializer):
        opportunity = serializer.instance
        if opportunity.status not in {
            Opportunity.Status.DRAFT,
            Opportunity.Status.REJECTED,
        }:
            raise ValidationError(
                {"detail": "Only draft or rejected opportunities can be edited."}
            )
        if opportunity.status == Opportunity.Status.REJECTED:
            serializer.save(
                status=Opportunity.Status.DRAFT,
                rejection_reason="",
                approved_by=None,
                approved_at=None,
                published_at=None,
            )
        else:
            serializer.save()

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def submit(self, request, pk=None):
        opportunity = self.get_object()
        if opportunity.status not in {
            Opportunity.Status.DRAFT,
            Opportunity.Status.REJECTED,
        }:
            raise ValidationError(
                {"detail": "Only draft or rejected opportunities can be submitted."}
            )
        if opportunity.company.verification_status != Company.VerificationStatus.VERIFIED:
            raise ValidationError(
                {"detail": "The company must be verified before submitting an opportunity."}
            )
        if opportunity.application_deadline <= timezone.now():
            raise ValidationError(
                {"application_deadline": "The application deadline must be in the future."}
            )

        opportunity.status = Opportunity.Status.PENDING_APPROVAL
        opportunity.rejection_reason = ""
        opportunity.approved_by = None
        opportunity.approved_at = None
        opportunity.published_at = None
        opportunity.save(
            update_fields=[
                "status",
                "rejection_reason",
                "approved_by",
                "approved_at",
                "published_at",
                "updated_at",
            ]
        )
        WorkflowAuditEvent.objects.create(
            actor=request.user,
            object_type=WorkflowAuditEvent.ObjectType.OPPORTUNITY,
            object_id=opportunity.pk,
            action=WorkflowAuditEvent.Action.OPPORTUNITY_SUBMITTED,
        )
        return Response(self.get_serializer(opportunity).data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def close(self, request, pk=None):
        opportunity = self.get_object()
        if opportunity.status != Opportunity.Status.PUBLISHED:
            raise ValidationError(
                {"detail": "Only published opportunities can be closed."}
            )
        opportunity.status = Opportunity.Status.CLOSED
        opportunity.save(update_fields=["status", "updated_at"])
        WorkflowAuditEvent.objects.create(
            actor=request.user,
            object_type=WorkflowAuditEvent.ObjectType.OPPORTUNITY,
            object_id=opportunity.pk,
            action=WorkflowAuditEvent.Action.OPPORTUNITY_CLOSED,
        )
        return Response(self.get_serializer(opportunity).data)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def archive(self, request, pk=None):
        allowed = {
            Opportunity.Status.DRAFT,
            Opportunity.Status.REJECTED,
            Opportunity.Status.CLOSED,
        }
        opportunity = self.get_object()
        if opportunity.status not in allowed:
            raise ValidationError(
                {"detail": "Only draft, rejected or closed opportunities can be archived."}
            )
        opportunity.status = Opportunity.Status.ARCHIVED
        opportunity.save(update_fields=["status", "updated_at"])
        WorkflowAuditEvent.objects.create(
            actor=request.user,
            object_type=WorkflowAuditEvent.ObjectType.OPPORTUNITY,
            object_id=opportunity.pk,
            action=WorkflowAuditEvent.Action.OPPORTUNITY_ARCHIVED,
        )
        return Response(self.get_serializer(opportunity).data)

    @extend_schema(
        summary="List applications for opportunity",
        description="List all student applications submitted to this opportunity. Scoped to recruiter's company.",
    )
    @action(detail=True, methods=["get"])
    def applications(self, request, pk=None):
        """List student applications submitted to this opportunity."""
        opportunity = self.get_object()
        from apps.applications.serializers import RecruiterApplicationSerializer

        apps_qs = (
            opportunity.applications.all()
            .select_related("student", "opportunity", "opportunity__company")
            .prefetch_related("status_history", "status_history__changed_by")
            .order_by("-submitted_at")
        )
        page = self.paginate_queryset(apps_qs)
        if page is not None:
            serializer = RecruiterApplicationSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = RecruiterApplicationSerializer(apps_qs, many=True)
        return Response(serializer.data)


from drf_spectacular.utils import OpenApiResponse, extend_schema
from api.core.audit import log_verification_audit
from api.core.permissions import IsIPCAdmin
from .serializers import (
    RecruiterVerificationResponseSerializer,
    RecruiterVerificationSerializer,
)


class RecruiterVerificationView(APIView):
    """IPC administrator endpoint to verify or reject a recruiter/company."""

    permission_classes = [IsIPCAdmin]

    @extend_schema(
        summary="Verify or reject a recruiter / company",
        description=(
            "Allows authorized IPC administrators to review and make a verification decision "
            "for an eligible recruiter. The associated company verification status is updated, "
            "the acting administrator and timestamp are recorded, and an audit event is dispatched."
        ),
        request=RecruiterVerificationSerializer,
        responses={
            200: OpenApiResponse(
                response=RecruiterVerificationResponseSerializer,
                description="Verification decision successfully recorded.",
            ),
            400: OpenApiResponse(description="Invalid verification status or disallowed status transition."),
            401: OpenApiResponse(description="Unauthenticated request."),
            403: OpenApiResponse(description="Forbidden: requester lacks IPC administrator role."),
            404: OpenApiResponse(description="Recruiter or associated company not found."),
        },
    )
    def post(self, request, id):
        recruiter = RecruiterProfile.objects.select_related("user", "company").filter(id=id).first()
        if not recruiter:
            company = Company.objects.filter(id=id).first()
            if not company:
                return Response(
                    {"detail": f"Recruiter or company with id {id} not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )
            recruiter = RecruiterProfile.objects.select_related("user", "company").filter(company=company).first()
        else:
            company = recruiter.company

        if company.verification_status != Company.VerificationStatus.PENDING:
            return Response(
                {
                    "detail": (
                        f"Disallowed status transition: company '{company.name}' "
                        f"is already {company.verification_status}."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = RecruiterVerificationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        new_status = serializer.validated_data["status"]
        rejection_reason = serializer.validated_data.get("rejection_reason", "")

        now = timezone.now()

        with transaction.atomic():
            company.verification_status = new_status
            company.verified_by = request.user
            company.verified_at = now
            company.save(update_fields=["verification_status", "verified_by", "verified_at", "updated_at"])

            log_verification_audit(
                actor=request.user,
                action=f"RECRUITER_VERIFICATION_{new_status}",
                target_type="Company",
                target_id=company.id,
                details={
                    "company_name": company.name,
                    "recruiter_id": recruiter.id if recruiter else None,
                    "recruiter_username": recruiter.user.username if recruiter else None,
                    "previous_status": Company.VerificationStatus.PENDING,
                    "new_status": new_status,
                    "rejection_reason": rejection_reason,
                },
            )

        response_data = {
            "id": recruiter.id if recruiter else company.id,
            "recruiter_username": recruiter.user.username if recruiter else "",
            "company_id": company.id,
            "company_name": company.name,
            "verification_status": company.verification_status,
            "verified_by": request.user.id,
            "verified_at": now.isoformat(),
            "rejection_reason": rejection_reason,
        }

        return Response(
            RecruiterVerificationResponseSerializer(response_data).data,
            status=status.HTTP_200_OK,
        )
