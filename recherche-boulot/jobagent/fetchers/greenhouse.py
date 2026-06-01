from __future__ import annotations

from datetime import datetime

from jobagent.fetchers.base import BaseFetcher
from jobagent.models import RawJob


class GreenhouseFetcher(BaseFetcher):
    def fetch(self) -> list[RawJob]:
        if not self.source.board_token:
            return []
        url = f"https://boards-api.greenhouse.io/v1/boards/{self.source.board_token}/jobs"
        response = self.client.get(url)
        response.raise_for_status()
        payload = response.json()
        jobs: list[RawJob] = []
        for item in payload.get("jobs", []):
            jobs.append(
                RawJob(
                    source=self.source.name,
                    source_type=self.source.type,
                    company=self.source.company,
                    title=item.get("title", ""),
                    location=(item.get("location") or {}).get("name"),
                    url=item.get("absolute_url", ""),
                    description_raw=item.get("content", ""),
                    date_posted=_parse_date(item.get("updated_at")),
                    metadata=item,
                )
            )
        return jobs


def _parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))
