from __future__ import annotations

from urllib.parse import urljoin

from bs4 import BeautifulSoup

from jobagent.fetchers.base import BaseFetcher
from jobagent.models import RawJob


class TeamtailorFetcher(BaseFetcher):
    def fetch(self) -> list[RawJob]:
        start_url = next(iter(self.source.career_urls or self.source.search_urls), "")
        if not start_url:
            return []
        response = self.client.get(start_url)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        jobs: dict[str, RawJob] = {}
        for link in soup.find_all("a", href=True):
            href = link["href"]
            absolute_url = urljoin(start_url, href)
            if "/jobs/" not in absolute_url:
                continue
            title = link.get_text(" ", strip=True)
            if not title:
                continue
            jobs[absolute_url] = RawJob(
                source=self.source.name,
                source_type=self.source.type,
                company=self.source.company,
                title=title,
                url=absolute_url,
                description_raw=title,
            )
        return list(jobs.values())
