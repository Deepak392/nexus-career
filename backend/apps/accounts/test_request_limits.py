from datetime import timedelta

from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import RequestBudget, User


@override_settings(LOGIN_FAILURES_PER_MINUTE=2, UPLOADS_PER_MINUTE=2, ON_VERCEL=False)
class RequestLimitTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="test-student",
            password="Valid-password-358!",
            email="test-student@example.org",
            role=User.Role.STUDENT,
            is_verified=True,
        )

    def login(self, password="bad", **headers):
        return self.client.post(
            reverse("token-obtain-pair"),
            {"username": self.user.username, "password": password},
            format="json",
            **headers,
        )

    def test_login_failures_are_isolated_and_expire(self):
        self.assertEqual(self.login().status_code, 401)
        self.assertEqual(self.login("Valid-password-358!").status_code, 200)
        self.assertEqual(self.login().status_code, 401)
        response = self.login(HTTP_X_FORWARDED_FOR="192.0.2.1")
        self.assertEqual(response.status_code, 429)
        self.assertGreater(int(response["Retry-After"]), 0)
        self.assertEqual(self.login(REMOTE_ADDR="192.0.2.2").status_code, 401)
        RequestBudget.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.login().status_code, 401)

    @override_settings(ON_VERCEL=True)
    def test_vercel_clients_do_not_share_the_proxy_budget(self):
        for expected in [401, 401, 429]:
            self.assertEqual(
                self.login(HTTP_X_VERCEL_FORWARDED_FOR="192.0.2.1").status_code,
                expected,
            )
        self.assertEqual(
            self.login(HTTP_X_VERCEL_FORWARDED_FOR="192.0.2.2").status_code, 401
        )

    def test_upload_limits_cover_all_routes_and_leave_reads_available(self):
        self.client.force_authenticate(self.user)
        profile = reverse("student-profile")
        referral = reverse("alumni-referral-list-create")
        proof = reverse("alumni-graduation-proof-upload")
        self.assertEqual(
            self.client.post(profile, {}, format="multipart").status_code, 400
        )
        self.assertEqual(
            self.client.post(referral, {}, format="multipart").status_code, 400
        )
        for method in [self.client.post, self.client.patch, self.client.put]:
            self.assertEqual(method(profile, {}, format="multipart").status_code, 429)
        self.assertEqual(
            self.client.post(referral, {}, format="multipart").status_code, 429
        )
        self.assertNotEqual(self.client.get(profile).status_code, 429)
        self.assertNotEqual(
            self.client.patch(profile, {}, format="json").status_code, 429
        )
        alumni = User.objects.create_user(
            username="test-alumni", role=User.Role.ALUMNI, email="alumni@example.org"
        )
        self.client.force_authenticate(alumni)
        for expected in [404, 404, 429]:
            self.assertEqual(
                self.client.post(proof, {}, format="multipart").status_code, expected
            )
