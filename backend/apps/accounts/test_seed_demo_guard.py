from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, override_settings

from apps.accounts.management.commands.seed_demo import Command


@override_settings(DEBUG=True, PRIVATE_MEDIA_BUCKET="")
class SeedDemoGuardTests(SimpleTestCase):
    def check_seed(self, host, allowed=False):
        with patch("apps.accounts.management.commands.seed_demo.settings") as config, patch.object(Command, "seed") as seed:
            from django.conf import settings

            config.DEBUG = settings.DEBUG
            config.PRIVATE_MEDIA_BUCKET = settings.PRIVATE_MEDIA_BUCKET
            config.DATABASES = {"default": {"HOST": host}}
            if allowed:
                call_command("seed_demo")
                seed.assert_called_once()
            else:
                with self.assertRaises(CommandError):
                    call_command("seed_demo")
                seed.assert_not_called()

    @override_settings(DEBUG=False)
    def test_debug_off(self):
        self.check_seed("db")

    @override_settings(PRIVATE_MEDIA_BUCKET="hosted")
    def test_remote_storage(self):
        self.check_seed("localhost")

    def test_remote_database(self):
        self.check_seed("db.example.org")

    def test_local_database(self):
        for host in ("localhost", "127.0.0.1", "::1", "db"):
            self.check_seed(host, allowed=True)
