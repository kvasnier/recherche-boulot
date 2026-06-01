from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from jobagent.models import JobPosting


def canonicalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    query = urlencode(sorted(parse_qsl(parts.query, keep_blank_values=False)))
    return urlunsplit((parts.scheme, parts.netloc.lower(), parts.path.rstrip("/"), query, ""))


def deduplicate_jobs(jobs: list[JobPosting]) -> list[JobPosting]:
    deduped: list[JobPosting] = []
    seen: set[str] = set()
    for job in jobs:
        key = f"{canonicalize_url(job.url)}::{job.content_hash}"
        if key in seen:
            continue
        seen.add(key)
        job.url = canonicalize_url(job.url)
        deduped.append(job)
    return deduped
