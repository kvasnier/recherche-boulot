from __future__ import annotations

import json
import re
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
        parser = HTMLParser(response.text)
        jobs: list[RawJob] = []
        for script in parser.css("script"):
            text = script.text() or ""
            if "jobPostings" not in text:
                continue
            match = re.search(r'"jobPostings":(\[.*?\])', text)
            if not match:
                continue
            for item in json.loads(match.group(1)):
                jobs.append(
                    RawJob(
                        source=self.source.name,
                        source_type=self.source.type,
                        company=self.source.company,
                        title=item.get("title", ""),
                        location=_join_location(item.get("locationName")),
                        remote_policy=item.get("workplaceType"),
                        employment_type=item.get("employmentType"),
                        url=f"https://jobs.ashbyhq.com/{self.source.company_slug}/{item.get('id')}",
                        description_raw=item.get("description", ""),
                        date_posted=_parse_date(item.get("publishedDate")),
                        metadata=item,
                    )
                )
            break
        return jobs


def _join_location(value: str | None) -> str | None:
    return value or None


def _parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))
