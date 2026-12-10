import pytest
from django.urls import reverse
from rest_framework import status

from apps.accounts.models import User
from apps.alumni.models import AlumniProfile
from apps.recruiters.models import Company, RecruiterProfile, WorkflowAuditEvent


@pytest.mark.django_db
class TestRecruiterVerificationWorkflow:
    """Tests the IPC administrative decision workflow for recruiters and companies (R1)."""

    def test_ipc_admin_verifies_pending_recruiter_successfully(
        self, api_client, ipc_admin_user, jwt_auth_headers, pending_recruiter
    ):
        """V01: IPC admin approves an eligible pending recruiter/company."""
        api_client.credentials(**jwt_auth_headers(ipc_admin_user))
        url = reverse("admin-recruiter-verify", kwargs={"id": pending_recruiter.id})

        response = api_client.post(url, {"status": "VERIFIED"}, format="json")

        assert response.status_code == status.HTTP_200_OK
        assert response.data["verification_status"] == Company.VerificationStatus.VERIFIED
        assert response.data["verified_by"] == ipc_admin_user.id
        assert response.data["verified_at"] is not None

        # Assert database persistence
        pending_recruiter.company.refresh_from_db()
        assert pending_recruiter.company.verification_status == Company.VerificationStatus.VERIFIED
        assert pending_recruiter.company.verified_by == ipc_admin_user
        assert pending_recruiter.company.verified_at is not None

        # Assert audit dispatch
        logs = list(WorkflowAuditEvent.objects.values())
        assert len(logs) == 1
        assert logs[0]["action"] == "RECRUITER_VERIFICATION_VERIFIED"
        assert logs[0]["actor_id"] == ipc_admin_user.id
        assert logs[0]["object_id"] == pending_recruiter.company.id
        assert logs[0]["object_type"] == "COMPANY"

    def test_ipc_admin_rejects_pending_recruiter_with_reason(
        self, api_client, ipc_admin_user, jwt_auth_headers, pending_recruiter
    ):
        """V02: IPC admin rejects an ineligible recruiter with mandatory reason."""
        api_client.credentials(**jwt_auth_headers(ipc_admin_user))
        url = reverse("admin-recruiter-verify", kwargs={"id": pending_recruiter.id})

        reason = "Official company registration documents were unverified."
        response = api_client.post(
            url,
            {"status": "REJECTED", "rejection_reason": reason},
            format="json",
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.data["verification_status"] == Company.VerificationStatus.REJECTED
        assert response.data["rejection_reason"] == reason

        # Assert database state
        pending_recruiter.company.refresh_from_db()
        assert pending_recruiter.company.verification_status == Company.VerificationStatus.REJECTED
        assert pending_recruiter.company.reviewed_by == ipc_admin_user
        assert pending_recruiter.company.verification_rejection_reason == reason

        # Assert audit record
        logs = list(WorkflowAuditEvent.objects.values())
        assert len(logs) == 1
        assert logs[0]["action"] == "RECRUITER_VERIFICATION_REJECTED"
        assert logs[0]["details"]["rejection_reason"] == reason

    def test_rejection_without_reason_is_rejected_with_400(
        self, api_client, ipc_admin_user, jwt_auth_headers, pending_recruiter
    ):
        """V03: Rejecting without explanation triggers validation error."""
        api_client.credentials(**jwt_auth_headers(ipc_admin_user))
        url = reverse("admin-recruiter-verify", kwargs={"id": pending_recruiter.id})

        response = api_client.post(url, {"status": "REJECTED", "rejection_reason": ""}, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "rejection_reason" in response.data

        # Database remains untouched
        pending_recruiter.company.refresh_from_db()
        assert pending_recruiter.company.verification_status == Company.VerificationStatus.PENDING
        assert WorkflowAuditEvent.objects.count() == 0

    def test_nonexistent_recruiter_id_returns_404(
        self, api_client, ipc_admin_user, jwt_auth_headers
    ):
        """V04: Nonexistent recruiter or company ID."""
        api_client.credentials(**jwt_auth_headers(ipc_admin_user))
        url = reverse("admin-recruiter-verify", kwargs={"id": 999999})

        response = api_client.post(url, {"status": "VERIFIED"}, format="json")
        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert WorkflowAuditEvent.objects.count() == 0

    def test_disallowed_status_transition_returns_400(
        self, api_client, ipc_admin_user, jwt_auth_headers, pending_recruiter
    ):
        """V05 / V06: Re-verifying an already VERIFIED or REJECTED company is blocked."""
        api_client.credentials(**jwt_auth_headers(ipc_admin_user))
        url = reverse("admin-recruiter-verify", kwargs={"id": pending_recruiter.id})

        # Pre-set company to VERIFIED
        pending_recruiter.company.verification_status = Company.VerificationStatus.VERIFIED
        pending_recruiter.company.save()

        response = api_client.post(url, {"status": "VERIFIED"}, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "Disallowed status transition" in response.data["detail"]
        assert WorkflowAuditEvent.objects.count() == 0

    def test_verified_email_alone_does_not_verify_company(
        self, api_client, pending_recruiter
    ):
        """V07: Recruiter email verification does not bypass IPC company verification."""
        recruiter_user = pending_recruiter.user
        recruiter_user.is_verified = True
        recruiter_user.save()

        pending_recruiter.company.refresh_from_db()
        assert pending_recruiter.company.verification_status == Company.VerificationStatus.PENDING
        assert pending_recruiter.company.verified_by is None

    def test_recruiter_cannot_verify_themselves(
        self, api_client, jwt_auth_headers, role_user_factory, company_factory
    ):
        """A user with recruiter role cannot verify their own company even if they call the endpoint."""
        recruiter = role_user_factory("Recruiter")
        company = company_factory(verification_status=Company.VerificationStatus.PENDING)
        profile = RecruiterProfile.objects.create(
            user=recruiter,
            company=company,
            designation="Recruiter",
            work_email=recruiter.email,
        )

        api_client.credentials(**jwt_auth_headers(recruiter))
        url = reverse("admin-recruiter-verify", kwargs={"id": profile.id})

        response = api_client.post(url, {"status": "VERIFIED"}, format="json")
        assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
class TestAlumniVerificationWorkflow:
    """Tests the IPC administrative decision workflow for alumni profiles and graduation proof (R1)."""

    def test_both_review_endpoints_require_uploaded_evidence(self, api_client, ipc_admin_user, pending_alumni_profile):
        api_client.force_authenticate(user=ipc_admin_user)
        pending_alumni_profile.graduation_proof.delete()
        for url, payload in (
            (reverse("admin-alumni-verify", args=[pending_alumni_profile.pk]), {"status": "VERIFIED"}),
            (reverse("ipc-alumni-verification-action", args=[pending_alumni_profile.pk, "verify"]), {}),
        ):
            response = api_client.post(url, payload, format="json")
            assert response.status_code == status.HTTP_400_BAD_REQUEST
            assert "graduation_proof" in response.data
        assert WorkflowAuditEvent.objects.count() == 0

    def test_ipc_admin_verifies_pending_alumnus_successfully(
        self, api_client, ipc_admin_user, jwt_auth_headers, pending_alumni_profile
    ):
        """V08: IPC admin approves an eligible pending alumnus profile."""
        api_client.credentials(**jwt_auth_headers(ipc_admin_user))
        url = reverse("admin-alumni-verify", kwargs={"id": pending_alumni_profile.id})

        response = api_client.post(url, {"status": "VERIFIED"}, format="json")

        assert response.status_code == status.HTTP_200_OK
        assert response.data["verification_status"] == AlumniProfile.VerificationStatus.VERIFIED
        assert response.data["user_id"] == pending_alumni_profile.user_id

        # Assert database persistence
        pending_alumni_profile.refresh_from_db()
        assert pending_alumni_profile.verification_status == AlumniProfile.VerificationStatus.VERIFIED
        assert pending_alumni_profile.verified_by_id == ipc_admin_user.id
        assert pending_alumni_profile.verified_at is not None

        # Assert audit dispatch
        logs = list(WorkflowAuditEvent.objects.values())
        assert len(logs) == 1
        assert logs[0]["action"] == "ALUMNI_VERIFICATION_VERIFIED"
        assert logs[0]["actor_id"] == ipc_admin_user.id
        assert logs[0]["object_id"] == pending_alumni_profile.id
        assert logs[0]["object_type"] == "ALUMNI"

    def test_ipc_admin_rejects_pending_alumnus_with_reason(
        self, api_client, ipc_admin_user, jwt_auth_headers, pending_alumni_profile
    ):
        """V09: IPC admin rejects an alumnus with invalid graduation evidence."""
        api_client.credentials(**jwt_auth_headers(ipc_admin_user))
        url = reverse("admin-alumni-verify", kwargs={"id": pending_alumni_profile.id})

        reason = "Submitted graduation degree certificate was illegible."
        response = api_client.post(
            url,
            {"status": "REJECTED", "rejection_reason": reason},
            format="json",
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.data["verification_status"] == AlumniProfile.VerificationStatus.REJECTED
        assert response.data["rejection_reason"] == reason

        pending_alumni_profile.refresh_from_db()
        assert pending_alumni_profile.verification_status == AlumniProfile.VerificationStatus.REJECTED
        assert pending_alumni_profile.reviewed_by_id == ipc_admin_user.id
        assert pending_alumni_profile.reviewed_at is not None
        assert pending_alumni_profile.verified_at is None
        assert pending_alumni_profile.verification_rejection_reason == reason

        logs = list(WorkflowAuditEvent.objects.values())
        assert len(logs) == 1
        assert logs[0]["action"] == "ALUMNI_VERIFICATION_REJECTED"
        assert logs[0]["details"]["rejection_reason"] == reason

    def test_alumni_rejection_without_reason_returns_400(
        self, api_client, ipc_admin_user, jwt_auth_headers, pending_alumni_profile
    ):
        """V10: Rejecting an alumnus without explanation fails validation."""
        api_client.credentials(**jwt_auth_headers(ipc_admin_user))
        url = reverse("admin-alumni-verify", kwargs={"id": pending_alumni_profile.id})

        response = api_client.post(url, {"status": "REJECTED", "rejection_reason": ""}, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "rejection_reason" in response.data
        assert WorkflowAuditEvent.objects.count() == 0

    def test_nonexistent_alumnus_id_returns_404(
        self, api_client, ipc_admin_user, jwt_auth_headers
    ):
        """V11: Nonexistent alumnus profile ID."""
        api_client.credentials(**jwt_auth_headers(ipc_admin_user))
        url = reverse("admin-alumni-verify", kwargs={"id": 888888})

        response = api_client.post(url, {"status": "VERIFIED"}, format="json")
        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert WorkflowAuditEvent.objects.count() == 0

    def test_disallowed_alumni_status_transition_returns_400(
        self, api_client, ipc_admin_user, jwt_auth_headers, pending_alumni_profile
    ):
        """V12: Re-verifying an already VERIFIED or REJECTED alumnus profile is blocked."""
        api_client.credentials(**jwt_auth_headers(ipc_admin_user))
        url = reverse("admin-alumni-verify", kwargs={"id": pending_alumni_profile.id})

        pending_alumni_profile.verification_status = AlumniProfile.VerificationStatus.VERIFIED
        pending_alumni_profile.save()

        response = api_client.post(url, {"status": "VERIFIED"}, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "Disallowed status transition" in response.data["detail"]
        assert WorkflowAuditEvent.objects.count() == 0
