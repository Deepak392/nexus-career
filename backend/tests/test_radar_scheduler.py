from time import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from apps.notifications.models import Notification
from apps.opportunities import radar, scheduler
from config.radar_deploy import migrate_radar


@pytest.mark.django_db
def test_scheduler_scope_and_deduplication(client, monkeypatch):
    migrate_radar()
    monkeypatch.setattr(radar, "request_bytes", lambda path, limit: b"[]")
    migrate_radar()
    monkeypatch.setenv("RADAR_LIVE_IMPORTS", "yes")
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(scheduler.KEYS, "get_signing_key_from_jwt", lambda _: SimpleNamespace(key=key.public_key()))
    monkeypatch.setattr(radar, "fetch", lambda: b"""<rss><channel><item><title>2027 internship</title>
        <link>https://offcampusjobs4u.com/test-radar/</link></item></channel></rss>""")
    path = "/api/v1/radar/scheduled/"
    now = int(time())
    claims = dict(iss=scheduler.ISSUER, aud="nexus-career-radar", iat=now, exp=now+300, nbf=now,
                  repository_id="1382863425", repository_owner_id="69042721", ref="refs/heads/main",
                  workflow_ref=scheduler.WORKFLOW, event_name="schedule")

    def post(**changes):
        token = jwt.encode(claims | changes, key, algorithm="RS256", headers={"kid": "fixture"})
        return client.post(path, HTTP_AUTHORIZATION="Bearer " + token)

    assert client.post(path).status_code == 403
    assert client.get(path).status_code == 405
    for invalid in [dict(ref="refs/heads/other"), dict(aud="other"), dict(exp=now-600),
                    dict(workflow_ref="untrusted"), dict(event_name="pull_request"), dict(repository_id="0")]:
        assert post(**invalid).status_code == 403
    assert not radar.RadarListing.objects.exists()
    assert post().json() == {"imported": 1, "pending": 1}
    assert post(event_name="workflow_dispatch").json() == {"imported": 0, "pending": 1}
    job = radar.RadarListing.objects.get()
    job.suggestions = {"url": "https://stripe.com/careers/listing/example/1"}
    job.save()
    token = jwt.encode(claims, key, algorithm="RS256", headers={"kid": "fixture"})
    headers = {"HTTP_AUTHORIZATION": "Bearer " + token, "content_type": "application/json"}
    assert client.post(path + "?action=targets").status_code == 403
    target, = client.post(path + "?action=targets", {}, **headers).json()
    assert target == {"id": job.pk, "url": job.suggestions["url"], "published": False}
    assert client.post(path + "?action=targets&after=bad", {}, **headers).status_code == 400
    assert client.post(path + "?action=report", [dict(target, state="approve")], **headers).status_code == 400
    assert client.post(path + "?action=report", [dict(target, state="active")], **headers).json() == {"updated": 1}
    job.refresh_from_db()
    assert job.status == "PENDING"
    assert client.post(path + "?action=catchup").status_code == 403
    assert client.post(path + "?action=catchup&after=-1", {}, **headers).status_code == 400
    assert client.post(path + "?action=catchup", {}, **headers).json() == {"after": None, "created": 0}
    assert not Notification.objects.exists()
    monkeypatch.setenv("RADAR_LIVE_IMPORTS", "no")
    assert post().status_code == 409
