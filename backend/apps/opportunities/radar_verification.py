"""Pending Radar drafts only. Never fetch an employer URL in the API process."""
import re
from datetime import datetime, timedelta
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import RadarListing

LIMIT = 20
STATES = ("active", "closed", "missing", "unknown", "mismatch")


def targets():
    rows = RadarListing.objects.filter(status="PENDING", suggestions__has_key="url").order_by(
        F("suggestions__link_check__attempt").asc(nulls_first=True), "pk")
    return [{"id": row.pk, "url": row.suggestions["url"]} for row in rows[:LIMIT]]


@transaction.atomic
def record(results):
    if not isinstance(results, list) or len(results) > LIMIT:
        raise ValueError
    seen = set()
    updated = 0
    for result in results:
        if (not isinstance(result, dict) or type(result.get("id")) is not int
                or result["id"] in seen or result.get("state") not in STATES
                or not isinstance(result.get("url"), str) or not result["url"]):
            raise ValueError
        seen.add(result["id"])
        row = RadarListing.objects.select_for_update().filter(pk=result["id"], status="PENDING").first()
        if not row or row.suggestions.get("url") != result["url"]:
            continue
        previous = row.suggestions.get("link_check", {}).get("state")
        state = result["state"]
        # A transient outage cannot erase a confirmed problem.
        if state == "unknown" and previous in ("closed", "missing", "mismatch"):
            row.suggestions["link_check"]["attempt"] = timezone.now().isoformat()
        else:
            stamp = timezone.now().isoformat()
            row.suggestions["link_check"] = {"state": state, "at": stamp, "attempt": stamp}
        row.save(update_fields=["suggestions"])
        updated += 1
    return updated


def expired(s, now):
    if s.get("deadline"):
        return datetime.fromisoformat(s["deadline"]) <= now
    # Older imports retained date-only deadlines as notes. Never invent an approval time.
    for note in s.get("notes", []):
        match = re.fullmatch(r"Check deadline and time zone: (\d{1,2} [A-Za-z]+ \d{4})(?: \([^)]*\))?", note)
        if match:
            for fmt in ("%d %B %Y", "%d %b %Y"):
                try:
                    return datetime.strptime(match[1], fmt).date() < now.astimezone(ZoneInfo("Asia/Kolkata")).date()
                except ValueError:
                    continue
    return False


def assess(s, url=None):
    now = timezone.now()
    check = s.get("link_check", {})
    state = check.get("state", "unchecked")
    at = check.get("at")
    mismatch = bool(s.get("batch_warning")) or state == "mismatch"
    if url and urlsplit(url)[:3] != urlsplit(s.get("url", ""))[:3]:
        state, at = "unchecked", None
    if state == "active" and datetime.fromisoformat(at) < now - timedelta(hours=12):
        state = "stale"
    overdue = expired(s, now)
    return dict(state=state, checked_at=at, expired=overdue, mismatch=mismatch,
                blocked=overdue or mismatch or state in ("closed", "missing"))
