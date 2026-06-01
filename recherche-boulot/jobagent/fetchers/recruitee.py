from __future__ import annotations

from datetime import datetime

from jobagent.fetchers.base import BaseFetcher
from jobagent.models import RawJob


class RecruiteeFetcher(BaseFetcher):
    def fetch(self) -> list[RawJob]:
        slug = self.source.company_slug
        if not slug:
            return []
        url = f"https://{slug}.recruitee.com/api/offers/"
        response = self.client.get(url)
        response.raise_for_status()
        payload = response.json()
        jobs: list[RawJob] = []
        for item in payload.get("offers", []):
            careers_url = item.get("careers_url") or item.get("url") or ""
            jobs.append(
                RawJob(
                    source=self.source.name,
                    source_type=self.source.type,
                    company=item.get("company_name") or self.source.company,
                    title=item.get("title", ""),
                    location=((item.get("location") or {}).get("name")),
                    employment_type=item.get("employment_type"),
                    url=careers_url,
                    description_raw=item.get("description") or "",
                    date_posted=_parse_date(item.get("created_at") or item.get("updated_at")),
                    metadata=item,
                )
            )
        return jobs


def _parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))
