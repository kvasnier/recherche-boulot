from __future__ import annotations

import json
from datetime import datetime

import httpx
from selectolax.parser import HTMLParser

from jobagent.config import AppSettings
from jobagent.models import RawJob


def ingest_url_as_raw_job(url: str, settings: AppSettings) -> RawJob:
    client = httpx.Client(
        timeout=settings.http_timeout,
        headers={"User-Agent": settings.user_agent},
        follow_redirects=True,
    )
    response = client.get(url)
    response.raise_for_status()
    html_text = response.text
    parser = HTMLParser(html_text)
    job_posting = _extract_job_posting(parser)

    title = _pick_first(
        [
            _from_job_posting(job_posting, "title"),
            _meta_content(parser, "meta[property='og:title']"),
            _meta_content(parser, "meta[name='twitter:title']"),
            parser.css_first("title").text(strip=True) if parser.css_first("title") else None,
        ]
    ) or "Manual URL"
    description = _pick_first(
        [
            _from_job_posting(job_posting, "description"),
            _meta_content(parser, "meta[name='description']"),
            parser.body.text(separator="\n", strip=True) if parser.body else "",
        ]
    ) or ""
    location = _extract_location(job_posting)
    employment_type = _from_job_posting(job_posting, "employmentType")
    date_posted = _parse_date(_from_job_posting(job_posting, "datePosted"))

    return RawJob(
        source="manual_url",
        source_type="manual_url",
        company=_extract_company(job_posting) or _domain_from_url(url),
        title=title,
        location=location,
        employment_type=employment_type,
        url=str(response.url),
        description_raw=description,
        date_posted=date_posted,
        metadata={"ingested_manually": True},
    )


def _extract_job_posting(parser: HTMLParser) -> dict:
    for node in parser.css("script[type='application/ld+json']"):
        text = node.text(strip=True)
        if not text:
            continue
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            continue
        job_posting = _find_job_posting(payload)
        if job_posting is not None:
            return job_posting
    return {}


def _find_job_posting(payload: object) -> dict | None:
    if isinstance(payload, dict):
        if payload.get("@type") == "JobPosting":
            return payload
        graph = payload.get("@graph")
        if isinstance(graph, list):
            for item in graph:
                match = _find_job_posting(item)
                if match is not None:
                    return match
    if isinstance(payload, list):
        for item in payload:
            match = _find_job_posting(item)
            if match is not None:
                return match
    return None


def _meta_content(parser: HTMLParser, selector: str) -> str | None:
    node = parser.css_first(selector)
    if node is None:
        return None
    content = node.attributes.get("content")
    return content.strip() if content else None


def _from_job_posting(job_posting: dict, field: str) -> str | None:
    value = job_posting.get(field)
    if isinstance(value, list):
        return ", ".join(str(item) for item in value if item)
    if isinstance(value, str):
        return value
    return None


def _extract_company(job_posting: dict) -> str | None:
    organization = job_posting.get("hiringOrganization") or {}
    if isinstance(organization, dict):
        name = organization.get("name")
        if isinstance(name, str):
            return name
    return None


def _extract_location(job_posting: dict) -> str | None:
    job_location = job_posting.get("jobLocation") or {}
    if isinstance(job_location, list) and job_location:
        job_location = job_location[0]
    if not isinstance(job_location, dict):
        return None
    address = job_location.get("address") or {}
    if not isinstance(address, dict):
        return None
    parts = [address.get("addressLocality"), address.get("addressRegion"), address.get("addressCountry")]
    cleaned = [part for part in parts if isinstance(part, str) and part.strip()]
    return ", ".join(cleaned) if cleaned else None


def _parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    if len(value) == 10:
        return datetime.fromisoformat(value)
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _domain_from_url(url: str) -> str:
    return url.split("/")[2] if "://" in url else url


def _pick_first(values: list[str | None]) -> str | None:
    for value in values:
        if value:
            return value
    return None
