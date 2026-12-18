"""Seed only the throwaway CI Compose database, never a shared environment."""
import os
from unittest.mock import patch
from django.conf import settings
from django.utils import timezone
from apps.accounts.models import User
from apps.students.models import StudentProfile
from apps.opportunities import radar

if settings.DATABASES["default"]["HOST"] != "db" or not os.environ.get("RADAR_TEST_PASSWORD"):
    raise RuntimeError("Requires the isolated CI database")
for name, role in [("radar_ipc", "IPC_ADMIN"), ("radar_student", "STUDENT")]:
    user = User.objects.create_user(username=name, email=name + "@example.invalid", role=role,
                                    password=os.environ["RADAR_TEST_PASSWORD"], is_verified=True)
StudentProfile.objects.create(user=user, graduation_year=2027, department="CSE", degree_programme="BTech",
                              academic_verified_at=timezone.now(), cgpa=8, skills=["Python"])
late = User.objects.create_user(username="radar_late", email="radar_late@example.invalid", role="STUDENT",
                                password=os.environ["RADAR_TEST_PASSWORD"], is_verified=True)
StudentProfile.objects.create(user=late, student_id="LATE-2027", graduation_year=2027, department="CSE",
                              degree_programme="BTech", academic_verified_at=timezone.now(), cgpa=8, skills=["SQL"])
rss = b"""<rss><channel><item><title>Synthetic 2027 internship</title>
<link>https://offcampusjobs4u.com/synthetic-stage/</link></item></channel></rss>"""
details = b"""[{"link":"https://offcampusjobs4u.com/synthetic-stage/","content":{"rendered":
"<table><tr><th>Company</th><td>Example</td></tr><tr><th>Job Role</th><td>Test Intern</td></tr><tr><th>Job Location</th><td>Remote</td></tr></table><a href='https://careers.example.org/apply'>Apply now</a>"}}]"""
with (patch.object(radar, "enabled", return_value=True), patch.object(radar, "fetch", return_value=rss),
      patch.object(radar, "request_bytes", return_value=details)):
    assert radar.sync() == 1 and radar.sync() == 0
