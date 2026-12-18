from datetime import timedelta

import pytest
from django.core import mail
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.notifications.models import Notification
from apps.opportunities import radar
from apps.students.models import StudentProfile

pytestmark = pytest.mark.django_db
RSS = b"""<rss><channel>
<item><title>Example internship</title><category>2027 Batch</category>
<link>https://offcampusjobs4u.com/synthetic/?tracking=1</link></item>
<item><title>2027 duplicate</title><link>https://offcampusjobs4u.com/synthetic</link></item>
<item><title>2026 job</title><link>https://offcampusjobs4u.com/wrong/</link></item>
<item><title>2027 job</title><link>https://other.example.com/</link></item>
</channel></rss>"""
BASE = "/api/v1/radar/"


def client(role="STUDENT", year=2027, cgpa=8, verified=True):
    name = f"user{User.objects.count()}"
    user = User.objects.create(username=name, email=f"{name}@example.invalid", role=role, is_verified=verified)
    if role == "STUDENT":
        StudentProfile.objects.create(user=user, graduation_year=year, department="CSE", degree_programme="BTech",
                                      academic_verified_at=timezone.now(), skills=["Python"], cgpa=cgpa)
    api = APIClient()
    api.force_authenticate(user)
    return api


@pytest.fixture
def draft(monkeypatch):
    monkeypatch.setattr(radar, "request_bytes", lambda path, limit: b"[]")
    monkeypatch.setenv("RADAR_LIVE_IMPORTS", "yes")
    monkeypatch.setattr(radar, "fetch", lambda: RSS)
    assert radar.sync() == 1
    assert radar.sync() == 0
    job = radar.RadarListing.objects.get()
    assert job.status == "PENDING" and job.kind == "INTERNSHIP"
    return f"{BASE}{job.pk}/", dict(
        title="Test internship", company="Example", action="approve", confirmed=True,
        location="Remote", apply_url="https://careers.example.org/apply",
        deadline=(timezone.now() + timedelta(days=5)).isoformat(),
        eligibility_criteria=dict(graduation_years=[2027], minimum_cgpa=7, required_skills=["python"],
                                  departments=["CSE"], degree_programmes=["BTech"]),
    )


def test_live_by_default_with_explicit_pause(monkeypatch):
    monkeypatch.delenv("RADAR_LIVE_IMPORTS", raising=False)
    assert radar.enabled()
    monkeypatch.setenv("RADAR_LIVE_IMPORTS", "no")
    monkeypatch.setattr(radar, "fetch", lambda: pytest.fail("Unexpected network request"))
    assert client("IPC_ADMIN").post(BASE, {"action": "sync"}).status_code == 409
    assert client("RECRUITER").get(BASE).status_code == 403
    assert client(verified=False).get(BASE).status_code == 403
    for bad in [b"<!DOCTYPE rss><rss/>", b"<html/>", b"x" * (radar.LIMIT + 1)]:
        with pytest.raises(ValueError):
            list(radar.parse(bad))


def test_review_alerts_and_digest(draft):
    url, approval = draft
    ipc, student = client("IPC_ADMIN"), client()
    wrong, missing, low = client(year=2026), client(cgpa=None), client(cgpa=6)
    assert not student.get(BASE).data["items"]
    assert student.post(url, approval, format="json").status_code == 400
    assert ipc.post(url, approval, format="json").status_code == 200
    assert ipc.post(url, approval, format="json").status_code == 400
    assert Notification.objects.count() == 1
    assert student.get(BASE).data["items"][0]["eligible"]
    assert missing.get(BASE).data["items"][0]["apply_url"] is None
    assert not wrong.get(BASE).data["items"] and not low.get(BASE).data["items"]
    assert student.post(BASE, {"action": "preferences", "digest": True}, format="json").status_code == 200
    for _ in range(2):
        radar.notify(radar.active(), digest=True)
    assert len(mail.outbox) == 1 and mail.outbox[0].to == ["user1@example.invalid"]
    assert Notification.objects.count() == 1
    assert student.post(url, {"action": "save"}).status_code == 200
    assert student.get(BASE).data["items"][0]["saved"]
    radar.active().update(deadline=timezone.now() + timedelta(hours=20),
                          reviewed_at=timezone.now() - timedelta(days=4))
    Notification.objects.update(created_at=timezone.now() - timedelta(days=4))
    for _ in range(2):
        radar.notify(radar.active())
    assert Notification.objects.count() == 2
    student.post(url, {"action": "applied"})
    assert student.get(BASE).data["items"][0]["applied"]
    radar.active().update(deadline=timezone.now() - timedelta(seconds=5))
    call_command("radar_tick")
    assert radar.RadarListing.objects.get().status == "ARCHIVED"
    assert not student.get(BASE).data["items"]


def test_bad_review_rejection_and_outage(draft, monkeypatch):
    url, data = draft
    ipc = client("IPC_ADMIN")
    for override in [dict(confirmed=False), dict(apply_url="http://localhost/"),
                     dict(apply_url="https://127.0.0.1/"), dict(eligibility_criteria={"graduation_years": [2026]}),
                     dict(deadline=timezone.now().isoformat())]:
        assert ipc.post(url, data | override, format="json").status_code == 400
    assert ipc.post(url, {"action": "reject"}).status_code == 200
    monkeypatch.setattr(radar, "fetch", lambda: b"<html/>")
    assert ipc.post(BASE, {"action": "sync"}).status_code == 502
    assert radar.RadarListing.objects.get().status == "REJECTED"
    assert not Notification.objects.exists()

@pytest.mark.parametrize("state", ["closed", "missing", "mismatch"])
def test_link_report_and_publication_guard(draft, state):
    from apps.opportunities import radar_verification as checks
    path, data = draft
    ipc = client("IPC_ADMIN")
    job = radar.RadarListing.objects.get()
    job.suggestions = {"url": data["apply_url"]}
    job.save()
    target, = checks.targets()
    assert checks.record([dict(target, state=state, url="https://example.org/old")]) == 0
    assert checks.record([dict(target, state=state)]) == 1
    checks.record([dict(target, state="unknown")])
    result = ipc.get(BASE).json()["items"][0]["verification"]
    assert result["state"] == state and result["blocked"]
    assert ipc.post(path, data, format="json").status_code == 400
    assert not Notification.objects.exists()
    assert checks.record([dict(target, state="active")]) == 1
    assert ipc.post(path, data, format="json").status_code == 200
    assert checks.record([dict(target, state="closed")]) == 0


def test_source_warnings_and_stale_badges():
    from apps.opportunities.radar_verification import assess
    stale = (timezone.now() - timedelta(hours=13)).isoformat()
    assert assess({"deadline": stale})["blocked"]
    assert assess({"notes": ["Check deadline and time zone: 28 November 2020 (per notice)"]})["expired"]
    assert not assess({"notes": ["Check deadline and time zone: ASAP"]})["expired"]
    assert assess({"batch_warning": "2028 only"})["blocked"]
    assert assess({"link_check": {"state": "active", "at": stale}})["state"] == "stale"

@pytest.mark.parametrize("mode,label", [("ROLLING", "Rolling applications"),
                                        ("UNDISCLOSED", "Deadline not disclosed")])
def test_open_ended_lifecycle(draft, mode, label):
    from apps.opportunities import radar_verification as checks
    path, data = draft
    ipc, student = client("IPC_ADMIN"), client()
    for invalid in [dict(deadline=None), dict(deadline_type=mode), dict(deadline_type="OTHER")]:
        assert ipc.post(path, data | invalid, format="json").status_code == 400
    data.update(deadline_type=mode, deadline=None)
    assert ipc.post(path, data, format="json").status_code == 200
    item, = student.get(BASE).data["items"]
    assert item["deadline_type"] == mode and item["deadline"] is None
    assert label in Notification.objects.get().message
    student.post(BASE, {"action": "preferences", "digest": True}, format="json")
    radar.notify(radar.active(), digest=True)
    assert label in mail.outbox[0].body
    assert not Notification.objects.filter(title="Closing soon").exists()
    target, = checks.targets()
    assert target["published"] and target["url"] == data["apply_url"]
    assert checks.record([dict(target, state="unknown")]) == 1
    assert radar.active().exists()
    assert checks.record([dict(target, state="closed")]) == 1
    assert not student.get(BASE).data["items"]
    assert not checks.targets()
    assert checks.record([dict(target, state="active")]) == 0
    item, = ipc.get(BASE).data["items"]
    assert item["status"] == "CLOSED" and item["verification"]["state"] == "closed"


def test_published_pages_and_expiry(draft, monkeypatch):
    from apps.opportunities import radar_verification as checks
    path, data = draft
    ipc = client("IPC_ADMIN")
    assert ipc.post(path, data, format="json").status_code == 200
    monkeypatch.setattr(checks, "LIMIT", 1)
    other = radar.RadarListing.objects.create(title="Another", source="https://offcampusjobs4u.com/other/",
                                             suggestions={"url": "https://stripe.com/other"})
    first, = checks.targets()
    second, = checks.targets(first["id"])
    assert second["id"] == other.pk and not checks.targets(second["id"])
    radar.active().update(deadline=timezone.now() - timedelta(seconds=1))
    assert checks.targets() == [second]
    assert radar.RadarListing.objects.get(pk=first["id"]).status == "ARCHIVED"


@pytest.mark.parametrize("trigger", ["skills", "academic", "account", "alerts", "create"])
def test_late_match_is_delivered_once(draft, trigger, django_capture_on_commit_callbacks):
    path, data = draft
    ipc = client("IPC_ADMIN")
    student = client(verified=trigger != "account")
    profile = StudentProfile.objects.get()
    user = profile.user
    if trigger == "skills":
        profile.skills = []
    elif trigger == "academic":
        profile.academic_verified_at = None
    elif trigger == "alerts":
        radar.RadarPreference.objects.create(student=user, alerts=False)
    profile.save()
    if trigger == "create":
        profile.delete()
    data.update(deadline_type="UNDISCLOSED", deadline=None)
    assert ipc.post(path, data, format="json").status_code == 200
    radar.active().update(reviewed_at=timezone.now() - timedelta(days=7))
    assert radar.catch_up(0)["created"] == 0
    assert not Notification.objects.exists()
    with django_capture_on_commit_callbacks(execute=True):
        if trigger == "account":
            user.is_verified = True
            user.save(update_fields=["is_verified"])
        elif trigger == "alerts":
            assert student.post(BASE, {"action": "preferences", "alerts": True}, format="json").status_code == 200
        else:
            profile.skills = ["Python"]
            profile.academic_verified_at = timezone.now()
            profile.save()
        assert not Notification.objects.exists()
    notice = Notification.objects.get()
    assert notice.recipient == user and "Deadline not disclosed" in notice.message
    notice.read_at = timezone.now()
    notice.save()
    with django_capture_on_commit_callbacks(execute=True):
        profile.skills = []
        profile.save()
        profile.skills = ["Python"]
        profile.save()
    assert radar.catch_up(0)["created"] == 0
    assert Notification.objects.get().read_at == notice.read_at
    assert not mail.outbox


def test_reconciliation_filters_and_retries(draft):
    path, data = draft
    ipc = client("IPC_ADMIN")
    for _ in range(4):
        client(year=2026)
    assert ipc.post(path, data, format="json").status_code == 200
    job = radar.active().get()
    profiles = list(StudentProfile.objects.order_by("pk"))
    # Bulk updates bypass signals and must be recovered by the scheduler.
    StudentProfile.objects.update(graduation_year=2027)
    radar.RadarPreference.objects.create(student=profiles[1].user, alerts=False)
    radar.RadarPreference.objects.create(student=profiles[2].user).applied.add(job)
    User.objects.filter(pk=profiles[3].user_id).update(is_active=False)
    assert radar.catch_up(0) == {"after": profiles[2].pk, "created": 1}
    assert radar.catch_up(profiles[2].pk) == {"after": None, "created": 0}
    assert radar.catch_up(0)["created"] == 0
    assert Notification.objects.get().recipient_id == profiles[0].user_id
    for status in ["CLOSED", "REJECTED", "REVIEW", "ARCHIVED", "PENDING"]:
        radar.RadarListing.objects.filter(pk=job.pk).update(status=status)
        assert not radar.active().exists()
    radar.RadarListing.objects.filter(pk=job.pk).update(status="PUBLISHED", deadline=timezone.now())
    assert not radar.active().exists()
    assert radar.catch_up(0)["created"] == 0
