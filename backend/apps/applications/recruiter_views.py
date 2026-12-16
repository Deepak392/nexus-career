from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, permissions, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from api.core.files import PRIVATE_PDF_RENDERERS, private_pdf_download
from api.core.permissions import IsRecruiter
from apps.recruiters.models import Company, WorkflowAuditEvent

from .models import Application
from .serializers import ApplicationReviewSerializer, RecruiterApplicationSerializer
from .services import recruiter_review_statuses, transition_application_status


class RecruiterApplicationViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [permissions.IsAuthenticated, IsRecruiter]
    serializer_class = RecruiterApplicationSerializer

    def company_applications(self):
        return Application.objects.filter(
            opportunity__company__recruiters__user=self.request.user,
            opportunity__company__verification_status=Company.VerificationStatus.VERIFIED,
        )

    def get_queryset(self):
        return self.company_applications().select_related(
            "student", "opportunity__company",
        ).prefetch_related("status_history__changed_by").order_by("-submitted_at", "-pk")

    @extend_schema(responses=OpenApiTypes.BINARY)
    @action(detail=True, methods=["get"], renderer_classes=PRIVATE_PDF_RENDERERS)
    def resume(self, request, pk=None):
        application = self.get_object()
        return private_pdf_download(
            request, application.resume, "application-resume.pdf", WorkflowAuditEvent.ObjectType.APPLICATION,
        )

    @extend_schema(responses=RecruiterApplicationSerializer)
    @action(detail=True, methods=["post"], serializer_class=ApplicationReviewSerializer)
    @transaction.atomic
    def review(self, request, pk=None):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        next_status = serializer.validated_data["status"]
        application = get_object_or_404(
            self.company_applications().select_for_update(of=("self",)), pk=pk,
        )
        if next_status not in recruiter_review_statuses(application.status):
            raise ValidationError({"status": "This transition is unavailable for the current application status."})
        application = transition_application_status(
            application=application,
            new_status=next_status,
            actor=request.user,
            note=serializer.validated_data.get("note", ""),
        )
        return Response(RecruiterApplicationSerializer(application).data)
