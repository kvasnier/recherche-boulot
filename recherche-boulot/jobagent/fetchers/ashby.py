from __future__ import annotations

import json
from datetime import datetime

from selectolax.parser import HTMLParser

from jobagent.fetchers.base import BaseFetcher
from jobagent.models import RawJob


class AshbyFetcher(BaseFetcher):
    def fetch(self) -> list[RawJob]:
        if not self.source.company_slug:
            return []
        url = f"https://jobs.ashbyhq.com/{self.source.company_slug}"
        response = self.client.get(url)
        response.raise_for_status()
        payload = _extract_app_data(response.text)
        parser = HTMLParser(response.text)
        jobs: list[RawJob] = []
        for item in (payload.get("jobBoard") or {}).get("jobPostings", []):
            job_url = f"https://jobs.ashbyhq.com/{self.source.company_slug}/{item.get('id')}"
            description = _extract_job_description(parser, item.get("id"))
            jobs.append(
                RawJob(
                    source=self.source.name,
                    source_type=self.source.type,
                    company=self.source.company,
                    title=item.get("title", ""),
                    location=_join_location(item),
                    remote_policy=item.get("workplaceType"),
                    employment_type=item.get("employmentType"),
                    url=job_url,
                    description_raw=description,
                    date_posted=_parse_date(item.get("publishedDate") or item.get("updatedAt")),
                    metadata=item,
                )
            )
        return jobs


def _extract_app_data(html: str) -> dict:
    marker = "window.__appData = "
    start = html.find(marker)
    if start == -1:
        return {}
    start += len(marker)
    decoder = json.JSONDecoder()
    try:
        payload, _ = decoder.raw_decode(html[start:])
    except json.JSONDecodeError:
        return {}
    if isinstance(payload, dict):
        return payload
    return {}


def _join_location(item: dict) -> str | None:
    locations = [item.get("locationName")]
    for secondary in item.get("secondaryLocations") or []:
        name = secondary.get("locationName")
        if name:
            locations.append(name)
    cleaned = [location for location in locations if location]
    return " / ".join(cleaned) if cleaned else None


def _extract_job_description(parser: HTMLParser, job_id: str | None) -> str:
    if not job_id:
        return ""
    target = parser.css_first(f'a[href$="/{job_id}"]')
    if target is not None:
        return target.text(strip=True)
    return ""


def _parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))
