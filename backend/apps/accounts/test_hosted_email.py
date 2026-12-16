from django.test import SimpleTestCase, override_settings

from .checks import check_hosted_email


@override_settings(
    DEBUG=False,
    EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
    EMAIL_HOST="smtp.example.org",
    EMAIL_PORT=587,
    EMAIL_HOST_USER="test-mail-user",
    EMAIL_HOST_PASSWORD="fixture-only",
    EMAIL_USE_TLS=True,
    DEFAULT_FROM_EMAIL="Nexus Career <no-reply@example.org>",
)
class HostedEmailChecks(SimpleTestCase):
    def test_complete_settings(self):
        self.assertEqual(check_hosted_email(None), [])

    @override_settings(
        EMAIL_HOST="",
        EMAIL_USE_TLS=False,
        DEFAULT_FROM_EMAIL="no-reply@nexus-career.local",
    )
    def test_warning_names_settings_without_exposing_values(self):
        (warning,) = check_hosted_email(None)
        self.assertEqual(warning.id, "accounts.W001")
        self.assertIn("EMAIL_HOST", warning.hint)
        self.assertIn("DEFAULT_FROM_EMAIL", warning.hint)
        self.assertIn("EMAIL_USE_TLS", warning.hint)
        self.assertNotIn("fixture-only", str(warning))

    @override_settings(EMAIL_HOST_PASSWORD="")
    def test_missing_password(self):
        self.assertIn("EMAIL_HOST_PASSWORD", check_hosted_email(None)[0].hint)
