import os
import runpy
from pathlib import Path
from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import reverse


class HostedSecurityTests(SimpleTestCase):
    def test_production_cookie_flags_and_headers(self):
        with patch.dict(
            os.environ, {"DJANGO_DEBUG": "false", "DJANGO_SECRET_KEY": "test-only"}
        ):
            config = runpy.run_path(
                str(Path(__file__).resolve().parents[1] / "config" / "settings.py")
            )
        self.assertTrue(config["SESSION_COOKIE_SECURE"])
        self.assertTrue(config["CSRF_COOKIE_SECURE"])
        self.assertGreater(config["SECURE_HSTS_SECONDS"], 0)
        with self.settings(
            **{
                name: value
                for name, value in config.items()
                if name.startswith("SECURE_")
            }
        ):
            response = self.client.get(
                reverse("health"), HTTP_X_FORWARDED_PROTO="https"
            )
            self.assertTrue(response.wsgi_request.is_secure())
            self.assertIn("includeSubDomains", response["Strict-Transport-Security"])
            self.assertEqual(response["X-Content-Type-Options"], "nosniff")
            self.assertEqual(response["X-Frame-Options"], "DENY")
            self.assertEqual(response["Referrer-Policy"], "same-origin")
