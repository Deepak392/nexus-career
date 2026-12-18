"""Read labeled facts for IPC review. Never follow article or application URLs."""
import json
import logging
import re
from datetime import datetime
from zoneinfo import ZoneInfo
from html.parser import HTMLParser
from urllib.parse import urlencode, urlsplit, urlunsplit

from django.core.exceptions import ValidationError

from . import radar

logger = logging.getLogger(__name__)


class Facts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = {}
        self.links = []
        self.row = []
        self.cell = None
        self.href = None
        self.label = []

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        elif tag in ("td", "th"):
            self.cell = []
        elif tag == "a":
            self.href = dict(attrs).get("href")
            self.label = []
        elif tag == "br":
            self.handle_data(" ")

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)
        if self.href:
            self.label.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and len(self.row) == 2:
            key, value = self.row
            if value and not re.match(r"^(?:not (?:specified|disclosed|available)|N/A|TBD|ASAP)\b", value, re.I):
                self.rows.setdefault(key.casefold().rstrip(": "), value)
        elif tag == "a" and self.href:
            if re.search(r"\b(apply|application|register|registration)\b", " ".join(self.label), re.I):
                self.links.append(self.href)
            self.href = None

    def pick(self, *keys):
        return next((self.rows[k] for k in keys if k in self.rows), "")


def application_url(links, company):
    candidates = set()
    for href in links:
        try:
            parts = urlsplit(radar.clean_link(href))
        except (ValidationError, ValueError):
            continue
        host = parts.hostname
        domains = ("myworkdayjobs.com", "oraclecloud.com", "greenhouse.io", "lever.co",
                   "smartrecruiters.com", "ashbyhq.com", "successfactors.com")
        brand = re.split(r"[\s,]+", company.lower())[0]
        if not (host.endswith(tuple("." + d for d in domains))
                or (len(brand) >= 3 and host.split(".")[-2] == brand)
                or (brand == "amazon" and host == "atoz.amazon")):
            continue
        if not parts.path.strip("/"):
            continue
        query = "&".join(part for part in parts.query.split("&")
                         if not re.match(r"^(?:utm_\w+|adobe_mc|cmpid|gh_src)=", part, re.I))
        candidates.add(urlunsplit(parts._replace(query=query)))
    return candidates.pop() if len(candidates) == 1 else ""


def exact_deadline(value):
    try:
        stamp = datetime.fromisoformat(value)
        if stamp.tzinfo:
            return stamp.isoformat()
    except ValueError:
        pass
    # Never infer a closing time from a calendar date or the posting date.
    if value.endswith(" IST"):
        for fmt in ("%d %B %Y %I:%M %p", "%d %b %Y %I:%M %p", "%d %B %Y %H:%M", "%d %b %Y %H:%M"):
            try:
                stamp = datetime.strptime(value[:-4].replace(",", ""), fmt)
                return stamp.replace(tzinfo=ZoneInfo("Asia/Kolkata")).isoformat()
            except ValueError:
                continue
    return None


def extract(content):
    table = Facts()
    table.feed(content)
    pick = table.pick
    company = pick("company", "company name", "employer")
    title = pick("job role", "role", "position", "job title", "designation")
    location = pick("job location", "job locations", "location", "work location")
    if not location and pick("work mode", "work model").lower() == "remote":
        location = "Remote"
    info = {"company": company, "title": title, "location": location,
            "url": application_url(table.links, company)}
    kind = pick("job type", "employment type")
    if re.search(r"\bintern(?:ship)?\b", kind + " " + title, re.I):
        info["kind"] = "INTERNSHIP"
    elif re.fullmatch(r"full[ -]time|permanent|job", kind, re.I):
        info["kind"] = "JOB"

    notes = []
    batch = pick("eligible batch", "eligible batches", "graduation year", "batch")
    if batch:
        notes.append("Eligible batch: " + batch[:100])
        years = re.findall(r"\b20\d\d\b", batch)
        if years and "2027" not in years:
            info["batch_warning"] = "The listed batch differs from 2027. Confirm eligibility directly with the employer."
    deadline = pick("last date", "last date to apply", "application deadline", "deadline")
    if deadline:
        info["deadline"] = exact_deadline(deadline)
        if not info["deadline"]:
            notes.append("Check deadline and time zone: " + deadline[:100])
    cgpa = pick("minimum cgpa", "cgpa", "academic requirement")
    match = re.fullmatch(r"(?:minimum\s+)?(\d{1,2}(?:\.\d{1,2})?)\s*(?:/10|cgpa)?", cgpa, re.I)
    if match and float(match[1]) <= 10:
        info["cgpa"] = match[1]
    elif cgpa:
        notes.append("Academic requirement: " + cgpa[:150])

    degree = pick("degree programmes", "eligible degrees", "qualification", "degree")
    codes = re.findall(r"\b[BM]\.?(?:Tech|Sc|E|CA|BA)\b", degree)
    if codes and not re.search(r"\b(?:equivalent|other|any)\b", degree, re.I):
        info["degree_programmes"] = ", ".join(dict.fromkeys(code.replace(".", "") for code in codes))
    if degree and degree != info.get("degree_programmes"):
        notes.append("Qualification: " + degree[:160])
    for key, label, value in [
        ("departments", "Branches", pick("departments", "eligible branches", "branches")),
        ("required_skills", "Skills", pick("required skills", "mandatory skills", "skills required")),
    ]:
        if value and len(value) <= 160 and not re.search(r"\b(or|related|preferred|optional|any|and)\b|[/;]", value, re.I):
            info[key] = value
        elif value:
            notes.append(label + ": " + value[:160])
    if pick("experience"):
        notes.append("Experience: " + pick("experience")[:100])
    info["notes"] = notes
    return {k: v for k, v in info.items() if v and (k not in ("company", "location", "title")
                                                  or len(v) <= (200 if k == "title" else 150))}


def load(sources):
    # One bounded WordPress request per sync, including older drafts still missing details.
    wanted = {url for url in sources if re.fullmatch(r"/[a-z0-9-]{1,200}/", urlsplit(url).path)}
    if not wanted:
        return {}
    query = urlencode({"slug": ",".join(urlsplit(s).path.strip("/") for s in sorted(wanted)),
                       "per_page": len(wanted), "_fields": "link,content"})
    result = {}
    try:
        posts = json.loads(radar.request_bytes("/wp-json/wp/v2/posts?" + query, 2_000_000))
        if not isinstance(posts, list):
            return {}
        for post in posts:
            if not isinstance(post, dict) or not isinstance(post.get("content"), dict):
                continue
            url, body = post.get("link"), post["content"].get("rendered")
            if isinstance(url, str) and url in wanted and isinstance(body, str):
                details = extract(body)
                if details:
                    result[url] = details
    except Exception:
        logger.warning("Source details unavailable. Keeping RSS drafts for later review.", exc_info=True)
    return result
