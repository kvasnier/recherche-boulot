from __future__ import annotations

from datetime import datetime

from jobagent.fetchers.base import BaseFetcher
from jobagent.models import RawJob


class LeverFetcher(BaseFetcher):
    def fetch(self) -> list[RawJob]:
        if not self.source.company_slug:
            return []
        url = f"https://api.lever.co/v0/postings/{self.source.company_slug}?mode=json"
        response = self.client.get(url)
        response.raise_for_status()
        payload = response.json()
        jobs: list[RawJob] = []
        for item in payload:
            jobs.append(
                RawJob(
                    source=self.source.name,
                    source_type=self.source.type,
                    company=self.source.company,
                    title=item.get("text", ""),
                    location=(item.get("categories") or {}).get("location"),
                    employment_type=(item.get("categories") or {}).get("commitment"),
                    url=item.get("hostedUrl", ""),
                    description_raw=item.get("descriptionPlain") or item.get("description") or "",
                    date_posted=_parse_timestamp(item.get("createdAt")),
                    metadata=item,
                )
            )
        return jobs


def _parse_timestamp(value: int | None) -> datetime | None:
    if not value:
        return None
    return datetime.utcfromtimestamp(value / 1000)
