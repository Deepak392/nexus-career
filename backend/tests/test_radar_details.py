import json

import pytest

from apps.opportunities import radar, radar_details
from apps.notifications.models import Notification

SOURCE = "https://offcampusjobs4u.com/test-opening/"
TABLE = """
<table>
<tr><th>Company</th><td><strong>Example</strong></td></tr>
<tr><th>Job Role</th><td>R&amp;D Intern</td></tr>
<tr><th>Job Location</th><td>Remote</td></tr>
<tr><th>Qualification</th><td>B.E./B.Tech</td></tr>
<tr><th>Eligible Branches</th><td>CSE, IT</td></tr>
<tr><th>Required Skills</th><td>Python, SQL</td></tr>
<tr><th>Minimum CGPA</th><td>7.5/10</td></tr>
<tr><th>Deadline</th><td>2027-01-01T15:00:00+05:30</td></tr>
</table>
<a href="https://careers.example.org/apply?utm_source=x&amp;id=17">Apply now</a>
"""


def test_facts_and_direct_link():
    assert radar_details.exact_deadline("31 January 2027, 5:00 PM IST") == "2027-01-31T17:00:00+05:30"
    assert radar_details.exact_deadline("31 January 2027") is None
    assert radar_details.extract(TABLE) == {
        "company": "Example", "title": "R&D Intern", "location": "Remote", "kind": "INTERNSHIP",
        "degree_programmes": "BE, BTech", "departments": "CSE, IT", "required_skills": "Python, SQL",
        "cgpa": "7.5", "deadline": "2027-01-01T15:00:00+05:30",
        "url": "https://careers.example.org/apply?id=17", "notes": ["Qualification: B.E./B.Tech"],
    }


def test_unclear_conditions_and_untrusted_urls():
    facts = radar_details.extract("""
    <table><tr><th>Eligible batch</th><td>2028 graduates</td></tr>
    <tr><th>Academic requirement</th><td>60% throughout</td></tr>
    <tr><th>Qualification</th><td>Bachelor's degree or equivalent</td></tr>
    <tr><th>Last Date</th><td>Not specified</td></tr>
    <tr><th>Required Skills</th><td>Java or Python</td></tr></table>
    <a href="javascript:void(0)">Apply</a>""")
    assert "batch_warning" in facts and "2028" in facts["notes"][0]
    assert not set(facts).intersection({"cgpa", "degree_programmes", "deadline", "required_skills", "url"})
    for host in ("example.org.invalid.net", "127.0.0.1", "example.org@other.org"):
        assert "url" not in radar_details.extract(TABLE.replace("careers.example.org", host))
    assert "url" not in radar_details.extract(TABLE + '<a href="https://example.org/other">Apply</a>')


@pytest.mark.django_db
def test_recover_missing_details_and_protect_reviewed_jobs(monkeypatch):
    monkeypatch.setenv("RADAR_LIVE_IMPORTS", "yes")
    monkeypatch.setattr(radar, "fetch", lambda: (
        f"<rss><channel><item><title>2027 role</title><link>{SOURCE}</link></item></channel></rss>"
    ).encode())
    calls = []

    def get(path, limit):
        calls.append(path)
        if len(calls) == 1:
            raise TimeoutError
        return json.dumps([{"link": SOURCE, "content": {"rendered": TABLE}}]).encode()

    monkeypatch.setattr(radar, "request_bytes", get)
    assert radar.sync() == 1
    job = radar.RadarListing.objects.get()
    assert job.suggestions == {}
    for status in ("PUBLISHED", "REJECTED"):
        radar.RadarListing.objects.create(status=status, source=SOURCE.rstrip("/") + status.lower() + "/", title="Existing")
    monkeypatch.setattr(radar, "fetch", lambda: b"<rss><channel/></rss>")
    assert radar.sync() == 0
    job.refresh_from_db()
    assert job.suggestions["company"] == "Example" and job.status == "PENDING"
    assert all("test-opening" in path and "published" not in path and "rejected" not in path for path in calls)
    assert radar.sync() == 0 and len(calls) == 2
    assert not Notification.objects.exists()
