from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, permissions, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from api.core.files import PRIVATE_PDF_RENDERERS, private_pdf_download
from apps.notifications.models import Notification
from apps.recruiters.models import Company
from apps.recruiters.permissions import IsRecruiter

from .models import Application, ApplicationStatusHistory
from .serializers import ApplicationReviewSerializer, RecruiterApplicationSerializer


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
        return private_pdf_download(application.resume, "application-resume.pdf")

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
        if next_status not in Application.REVIEW_TRANSITIONS.get(application.status, ()):
            raise ValidationError({"status": "This transition is unavailable for the current application status."})
        application.status = next_status
        application.save(update_fields=["status", "updated_at"])
        ApplicationStatusHistory.objects.create(
            application=application,
            status=next_status,
            changed_by=request.user,
            note=serializer.validated_data.get("note", ""),
        )
        Notification.objects.create(
            recipient=application.student,
            notification_type=Notification.NotificationType.APPLICATION_STATUS_UPDATED,
            title="Application status updated",
            message=f"Your application for {application.opportunity.title} is now {application.get_status_display().lower()}.",
            application=application,
        )
        return Response(RecruiterApplicationSerializer(application).data)
