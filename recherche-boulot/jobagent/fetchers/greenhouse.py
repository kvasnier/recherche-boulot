from __future__ import annotations

from datetime import datetime

from jobagent.fetchers.base import BaseFetcher
from jobagent.models import RawJob


class GreenhouseFetcher(BaseFetcher):
    def fetch(self) -> list[RawJob]:
        if not self.source.board_token:
            return []
        url = f"https://boards-api.greenhouse.io/v1/boards/{self.source.board_token}/jobs?content=true"
        response = self.client.get(url)
        response.raise_for_status()
        payload = response.json()
        jobs: list[RawJob] = []
        for item in payload.get("jobs", []):
            metadata = _metadata_to_dict(item.get("metadata") or [])
            jobs.append(
                RawJob(
                    source=self.source.name,
                    source_type=self.source.type,
                    company=item.get("company_name") or self.source.company,
                    title=item.get("title", ""),
                    location=(item.get("location") or {}).get("name"),
                    remote_policy=metadata.get("Remote?"),
                    url=item.get("absolute_url", ""),
                    description_raw=item.get("content") or "",
                    date_posted=_parse_date(item.get("first_published") or item.get("updated_at")),
                    metadata=item,
                )
            )
        return jobs


def _parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _metadata_to_dict(items: list[dict]) -> dict[str, str]:
    output: dict[str, str] = {}
    for item in items:
        name = item.get("name")
        value = item.get("value")
        if name and isinstance(value, str):
            output[name] = value
    return output
