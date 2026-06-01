from __future__ import annotations

import html
import json
from datetime import datetime
from xml.etree import ElementTree

from selectolax.parser import HTMLParser

from jobagent.fetchers.base import BaseFetcher
from jobagent.models import RawJob


SITEMAP_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}


class ThalesSitemapFetcher(BaseFetcher):
    def fetch(self) -> list[RawJob]:
        sitemap_urls = self.source.search_urls or ["https://careers.thalesgroup.com/fr/fr/sitemap_index.xml"]
        job_urls: list[str] = []
        for sitemap_url in sitemap_urls:
            job_urls.extend(_collect_job_urls(self.client, sitemap_url))

        unique_urls = list(dict.fromkeys(url for url in job_urls if "/fr/fr/job/" in url))
        jobs: list[RawJob] = []
        for job_url in unique_urls:
            response = self.client.get(job_url)
            response.raise_for_status()
            job = _parse_job_detail(
                source_name=self.source.name,
                source_type=self.source.type,
                default_company=self.source.company,
                job_url=job_url,
                html_text=response.text,
            )
            if job is not None:
                jobs.append(job)
        return jobs


def _collect_job_urls(client, sitemap_url: str) -> list[str]:
    response = client.get(sitemap_url)
    response.raise_for_status()
    root = ElementTree.fromstring(response.text)
    if root.tag.endswith("sitemapindex"):
        urls: list[str] = []
        for node in root.findall("sm:sitemap/sm:loc", SITEMAP_NS):
            child_url = (node.text or "").strip()
            if child_url:
                urls.extend(_collect_job_urls(client, child_url))
        return urls
    return [
        (node.text or "").strip()
        for node in root.findall("sm:url/sm:loc", SITEMAP_NS)
        if (node.text or "").strip()
    ]


def _parse_job_detail(
    source_name: str,
    source_type: str,
    default_company: str,
    job_url: str,
    html_text: str,
) -> RawJob | None:
    payload = _extract_job_posting_payload(html_text)
    if not payload:
        return None

    address = ((payload.get("jobLocation") or {}).get("address") or {})
    if (address.get("addressCountry") or "").lower() != "france":
        return None

    location_parts = [
        address.get("addressLocality"),
        address.get("addressRegion"),
        address.get("addressCountry"),
    ]
    description_html = payload.get("description", "")
    metadata = {
        "identifier": ((payload.get("identifier") or {}).get("value")),
        "occupationalCategory": payload.get("occupationalCategory"),
        "employmentType": payload.get("employmentType"),
    }
    return RawJob(
        source=source_name,
        source_type=source_type,
        company=((payload.get("hiringOrganization") or {}).get("name")) or default_company,
        title=payload.get("title", ""),
        location=", ".join(part for part in location_parts if part),
        employment_type=_coerce_employment_type(payload.get("employmentType")),
        url=job_url,
        description_raw=_html_to_text(description_html),
        date_posted=_parse_date(payload.get("datePosted")),
        metadata=metadata,
    )


def _extract_job_posting_payload(html_text: str) -> dict:
    parser = HTMLParser(html_text)
    for node in parser.css("script[type='application/ld+json']"):
        content = node.text(strip=True)
        if not content:
            continue
        try:
            payload = json.loads(content)
        except json.JSONDecodeError:
            continue
        match = _find_job_posting(payload)
        if match is not None:
            return match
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


def _html_to_text(value: str) -> str:
    return HTMLParser(html.unescape(value)).text(separator="\n", strip=True)


def _parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    if len(value) == 10:
        return datetime.fromisoformat(value)
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _coerce_employment_type(value: object) -> str | None:
    if isinstance(value, list):
        return ", ".join(str(item) for item in value if item)
    if isinstance(value, str):
        return value
    return None
