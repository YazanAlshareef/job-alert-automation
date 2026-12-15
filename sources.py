"""Fetch postings from public sources that allow it. No scraping, no logins."""
import hashlib
import html
import re
import time

import requests
from defusedxml import ElementTree as ET

UA = "job-alert-automation/0.1 (personal job digest; github.com/YazanAlshareef/job-alert-automation)"
TIMEOUT = 20
MAX_BYTES = 5_000_000  # a feed bigger than this is not a job list
RETRY_STATUS = (429, 500, 502, 503, 504)


def clean(text, limit=1200):
    text = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    return re.sub(r"\s+", " ", text).strip()[:limit]


def make(source, title, company, url, location, description):
    pid = hashlib.sha1(url.encode()).hexdigest()[:12]
    return {"id": pid, "source": source, "title": clean(title, 200), "company": clean(company, 100),
            "url": url, "location": clean(location, 100), "description": clean(description)}


def build(source, rows, pick):
    """make() each row; skip a row with missing or malformed fields instead of failing the whole source."""
    out = []
    for j in rows:
        try:
            title, company, url, location, description = pick(j)
            if not url:  # an empty url would hash to the same id for every such item
                continue
            out.append(make(source, title, company, url, location, description))
        except (KeyError, TypeError, AttributeError):
            continue
    return out


def get(url, params=None, retries=3):
    """GET with our User-Agent, timeout and size cap. Retries 429/5xx and network errors with backoff;
    raises on an HTTP error status."""
    for attempt in range(retries):
        last = attempt == retries - 1
        try:
            r = requests.get(url, params=params, headers={"User-Agent": UA}, timeout=TIMEOUT)
        except (requests.ConnectionError, requests.Timeout):
            if last:
                raise
        else:
            if r.status_code not in RETRY_STATUS or last:
                r.raise_for_status()
                if len(r.content) > MAX_BYTES:
                    raise ValueError(f"response too large ({len(r.content)} bytes)")
                return r
        time.sleep(2 ** (attempt + 1))


def remotive(cfg):
    # Remotive terms: link back to the job url, do not repost elsewhere, call it a few times a day at most.
    r = get("https://remotive.com/api/remote-jobs",
            params={"category": cfg.get("category", "data"), "limit": cfg.get("limit", 50)})
    return build("remotive", r.json()["jobs"], lambda j: (
        j["title"], j["company_name"], j["url"], j.get("candidate_required_location", ""), j["description"]))


def arbeitnow(cfg):
    r = get("https://www.arbeitnow.com/api/job-board-api")
    return build("arbeitnow", r.json()["data"][: cfg.get("limit", 100)], lambda j: (
        j["title"], j["company_name"], j["url"], j.get("location", ""), j["description"]))


def rss_fields(item):
    title = item.findtext("title") or ""
    company, sep, role = title.partition(": ")  # WWR titles look like "Company: Role"
    if not sep:
        company, role = "", title
    return (role, company, item.findtext("link") or "",
            item.findtext("region") or "", item.findtext("description") or "")


def rss(cfg):
    r = get(cfg["url"])
    return build(cfg.get("name", "rss"), ET.fromstring(r.content).iter("item"), rss_fields)


FETCHERS = {"remotive": remotive, "arbeitnow": arbeitnow, "rss": rss}


def fetch_all(sources):
    """sources: list of {"type": ..., ...}. One failing source never kills the run."""
    jobs, errors = [], []
    for cfg in sources:
        try:
            jobs += FETCHERS[cfg["type"]](cfg)
        except Exception as e:  # noqa: BLE001 - report and continue
            errors.append(f"{cfg.get('type')}: {type(e).__name__}: {e}")
    return jobs, errors


def dedupe(jobs, seen):
    """Drop ids already in `seen` and repeats inside this batch (same url or same company+title)."""
    out, keys = [], set()
    for j in jobs:
        key = (j["company"].lower(), j["title"].lower())
        if j["id"] in seen or j["id"] in keys or key in keys:
            continue
        keys.update([j["id"], key])
        out.append(j)
    return out
