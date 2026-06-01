from __future__ import annotations

from datetime import datetime

from jobagent.fetchers.base import BaseFetcher
from jobagent.models import RawJob


class SmartRecruitersFetcher(BaseFetcher):
    def fetch(self) -> list[RawJob]:
        identifier = self.source.company_identifier or self.source.company_slug
        if not identifier:
            return []
        jobs: list[RawJob] = []
        offset = 0
        limit = 100
        while True:
            url = (
                "https://api.smartrecruiters.com/v1/companies/"
                f"{identifier}/postings?limit={limit}&offset={offset}"
            )
            response = self.client.get(url)
            response.raise_for_status()
            payload = response.json()
            content = payload.get("content") or []
            for item in content:
                location = item.get("location") or {}
                sections = (item.get("jobAd") or {}).get("sections") or []
                description = " ".join(section.get("text", "") for section in sections if isinstance(section, dict))
                jobs.append(
                    RawJob(
                        source=self.source.name,
                        source_type=self.source.type,
                        company=item.get("company", {}).get("name") or self.source.company,
                        title=item.get("name", ""),
                        location=_join_location(location),
                        employment_type=item.get("typeOfEmployment", {}).get("label"),
                        url=item.get("ref"),
                        description_raw=description,
                        date_posted=_parse_date(item.get("releasedDate")),
                        metadata=item,
                    )
                )
            if len(content) < limit:
                break
            offset += limit
        return jobs


def _join_location(location: dict) -> str | None:
    parts = [location.get("city"), location.get("region"), location.get("country")]
    cleaned = [part for part in parts if isinstance(part, str) and part.strip()]
    return ", ".join(cleaned) if cleaned else None


def _parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))
