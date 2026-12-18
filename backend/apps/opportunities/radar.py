"""OffCampusJobs4u RSS drafts. No student data is sent to the publisher."""
import logging
import os
import re
from datetime import timedelta
from http.client import HTTPSConnection
from urllib.parse import urlsplit, urlunsplit
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.mail import send_mail
from django.core.validators import URLValidator
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.notifications.models import Notification
from apps.students.models import StudentProfile
from .eligibility import evaluate_eligibility
from .models import RadarListing, RadarPreference, RadarSync

HOST = "offcampusjobs4u.com"
PATH = "/category/off-campus-freshers-job/2027-batch-off-campus/feed/"
LIMIT = 1_000_000
logger = logging.getLogger(__name__)


def enabled():
    return os.getenv("RADAR_LIVE_IMPORTS", "yes") == "yes"


def clean_link(url, source=False):
    URLValidator(schemes=["https"])(url)
    parts = urlsplit(url)
    host = parts.hostname or ""
    if (parts.username is not None or parts.port not in (None, 443)
            or not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", host)
            or host.endswith((".internal", ".local", ".localhost"))
            or "\\" in url or len(url) > 500):
        raise ValidationError("Use a public HTTPS link.")
    if source and (host not in (HOST, "www." + HOST) or not parts.path.strip("/")):
        raise ValidationError("Use an OffCampusJobs4u article URL.")
    if not source and (host == HOST or host.endswith("." + HOST)):
        raise ValidationError("Use the employer's application page.")
    return urlunsplit(("https", HOST if source else host, parts.path.rstrip("/") + "/" if source
                       else parts.path, "" if source else parts.query, ""))


def fetch():
    return request_bytes(PATH, LIMIT)


def request_bytes(path, limit):
    # Fixed origin, no redirects, no cookies or credentials.
    conn = HTTPSConnection(HOST, timeout=8)
    try:
        conn.request("GET", path, headers={"User-Agent": "NexusCareer/1.0 RSS reader"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError("Publisher unavailable")
        body = response.read(limit + 1)
        if len(body) > limit:
            raise ValueError("Publisher response too large")
        return body
    finally:
        conn.close()


def parse(data):
    if len(data) > LIMIT or b"\0" in data or b"<!DOCTYPE" in data.upper():
        raise ValueError("Unsafe RSS")
    root = ElementTree.fromstring(data.decode("utf-8-sig"))
    if root.tag != "rss" or root.find("channel") is None:
        raise ValueError("Expected RSS")
    for item in root.findall("./channel/item")[:100]:
        title = " ".join((item.findtext("title") or "").split())
        labels = " ".join([title, *(c.text or "" for c in item.findall("category"))])
        if not title or not re.search(r"\b2027\b", labels):
            continue
        try:
            source = clean_link((item.findtext("link") or "").strip(), source=True)
        except (ValidationError, ValueError):
            continue
        yield source, title[:200]


def sync():
    from . import radar_details

    if not enabled():
        raise ValueError("Live RSS imports are paused.")
    try:
        rows = list(parse(fetch()))
        sources = dict(rows)
        known = set(RadarListing.objects.filter(source__in=sources).values_list("source", flat=True))
        pending = RadarListing.objects.filter(status="PENDING", suggestions={})
        missing = [url for url in sources if url not in known]
        missing.extend(pending.order_by("-pk").values_list("source", flat=True)[:20])
        suggestions = radar_details.load(missing[:20])
        with transaction.atomic():
            count = sum(RadarListing.objects.get_or_create(
                source=url, defaults={"title": title, "kind": "INTERNSHIP" if re.search(r"\bintern(ship)?\b", title, re.I) else "JOB"}
            )[1] for url, title in rows)
            for url, details in suggestions.items():
                pending.filter(source=url).update(suggestions=details)
            RadarSync.objects.create(success=True, imported=count)
        return count
    except Exception:
        RadarSync.objects.create(success=False)
        logger.exception("Radar import failed")
        raise


def active():
    return RadarListing.objects.filter(
        Q(deadline__gt=timezone.now()) | Q(deadline__isnull=True, deadline_type__in=["ROLLING", "UNDISCLOSED"]),
        status="PUBLISHED",
    ).order_by("deadline", "pk")


def verified_profiles():
    return StudentProfile.objects.filter(
        user__role="STUDENT", user__is_verified=True, user__is_active=True,
        graduation_year=2027, academic_verified_at__isnull=False,
    )


def catch_up(after):
    """Bound the six-hour reconciliation to one page per serverless request."""
    ids = list(verified_profiles().filter(pk__gt=after).order_by("pk").values_list("pk", flat=True)[:50])
    if not ids:
        return {"after": None, "created": 0}
    return {"after": ids[-1], "created": notify(active(), catchup_ids=ids)}


def notify(listings, *, digest=False, catchup_ids=None):
    now = timezone.now()
    today = now.astimezone(ZoneInfo("Asia/Kolkata")).date()
    listings = list(listings)
    if not listings:
        return 0
    created = 0
    # One serialized scheduled worker. Leave headroom for password resets.
    remaining = max(0, 50 - RadarPreference.objects.filter(last_digest=today).count()) if digest else 0
    profiles = verified_profiles().select_related("user__radarpreference").order_by(
        "user__radarpreference__last_digest", "pk")
    existing = set()
    if catchup_ids is not None:
        profiles = profiles.filter(pk__in=catchup_ids).exclude(user__radarpreference__alerts=False)
        # Skip old matches in one query. The unique key still guards concurrent inserts.
        existing = set(Notification.objects.filter(
            recipient__student_profile__pk__in=catchup_ids, notification_type="RADAR"
        ).values_list("deduplication_key", flat=True))
    for profile in profiles.prefetch_related("user__radarpreference__applied").iterator(chunk_size=50):
        pref = getattr(profile.user, "radarpreference", None)
        applied = {item.pk for item in pref.applied.all()} if pref else set()
        lines = []
        for job in listings:
            key = f"radar:{profile.user_id}:{job.pk}"
            if (key in existing or job.status != "PUBLISHED" or job.pk in applied
                    or (job.deadline and job.deadline <= now)
                    or not evaluate_eligibility(job, profile)["eligible"]):
                continue
            closing = job.deadline is not None and job.deadline <= now + timedelta(hours=48)
            label = f"{job.company} • {job.title}"
            due = job.get_deadline_type_display()
            if job.deadline:
                due = "Apply by " + job.deadline.astimezone(ZoneInfo("Asia/Kolkata")).strftime("%d %b %Y, %H:%M IST")
            if pref is None or pref.alerts:
                notice, new = Notification.objects.get_or_create(
                    deduplication_key=key,
                    defaults=dict(recipient=profile.user, notification_type="RADAR",
                                  title="Closing soon" if closing else "New off-campus match",
                                  message=f"{label} • {due}. Visit Opportunity Radar."),
                )
                created += int(new)
                if (catchup_ids is None and closing and not new
                        and notice.created_at < job.deadline - timedelta(hours=48)):
                    Notification.objects.get_or_create(
                        deduplication_key=key + ":48",
                        defaults=dict(recipient=profile.user, notification_type="RADAR",
                                      title="Closing soon", message=f"{label} • {due}."),
                    )
            if digest and (closing or (job.reviewed_at and job.reviewed_at >= now - timedelta(days=1))):
                lines.append(f"{label} • {due}")
        if remaining and lines and pref and pref.digest and profile.user.email:
            claimed = RadarPreference.objects.filter(pk=pref.pk, digest=True).filter(
                Q(last_digest__lt=today) | Q(last_digest=None)
            ).update(last_digest=today)
            if claimed:
                remaining -= 1
                try:
                    link = settings.FRONTEND_BASE_URL.rstrip("/") + "/radar"
                    send_mail("Your 2027 off-campus matches", "\n".join(lines + [
                        "", f"View openings or change email preferences: {link}"
                    ]), None, [profile.user.email])
                except Exception:
                    RadarPreference.objects.filter(pk=pref.pk, last_digest=today).update(last_digest=pref.last_digest)
                    logger.exception("Radar digest delivery failed")
    return created
