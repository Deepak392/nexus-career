"""The demo seeder must never put its public-password accounts on a real deployment."""

from io import StringIO
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings

from apps.accounts.management.commands import seed_demo

User = get_user_model()


class SeedDemoGuardTests(TestCase):
    def run_seed(self, *args):
        stderr = StringIO()
        call_command("seed_demo", *args, stdout=StringIO(), stderr=stderr)
        return stderr.getvalue()

    @override_settings(DEBUG=False)
    def test_skips_when_debug_is_off(self):
        with mock.patch.object(seed_demo, "database_host", return_value="db"):
            output = self.run_seed()

        self.assertIn("Skipping demo seed", output)
        self.assertFalse(User.objects.filter(username="sys_admin").exists())

    @override_settings(DEBUG=True)
    def test_skips_when_database_is_not_local(self):
        with mock.patch.object(seed_demo, "database_host", return_value="ep-example.neon.tech"):
            output = self.run_seed()

        self.assertIn("Skipping demo seed", output)
        self.assertFalse(User.objects.filter(username="sys_admin").exists())

    @override_settings(DEBUG=True)
    def test_safety_check_allows_local_debug_database(self):
        for host in ("db", "localhost", "127.0.0.1"):
            with mock.patch.object(seed_demo, "database_host", return_value=host):
                self.assertTrue(seed_demo.demo_seed_is_safe())
