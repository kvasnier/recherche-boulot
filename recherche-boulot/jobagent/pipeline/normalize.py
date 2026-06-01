from __future__ import annotations

import hashlib
import re

from bs4 import BeautifulSoup

from jobagent.models import JobPosting, RawJob


def normalize_raw_job(raw_job: RawJob) -> JobPosting:
    clean_description = clean_html_text(raw_job.description_raw)
    content = "|".join(
        [
            raw_job.company,
            raw_job.title,
            raw_job.location or "",
            clean_description,
        ]
    )
    return JobPosting(
        source=raw_job.source,
        source_type=raw_job.source_type,
        company=raw_job.company,
        title=raw_job.title.strip(),
        location=(raw_job.location or "").strip() or None,
        remote_policy=raw_job.remote_policy,
        employment_type=raw_job.employment_type,
        url=raw_job.url.strip(),
        description_raw=raw_job.description_raw,
        description_clean=clean_description,
        date_posted=raw_job.date_posted,
        content_hash=hashlib.sha256(content.encode("utf-8")).hexdigest(),
    )


def clean_html_text(value: str) -> str:
    if not value:
        return ""
    text = BeautifulSoup(value, "html.parser").get_text(" ", strip=True)
    text = re.sub(r"\s+", " ", text)
    return text.strip()
