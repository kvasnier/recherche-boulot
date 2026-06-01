from __future__ import annotations

from urllib.parse import urljoin

from bs4 import BeautifulSoup

from jobagent.fetchers.base import BaseFetcher
from jobagent.models import RawJob


class GenericHTMLFetcher(BaseFetcher):
    def fetch(self) -> list[RawJob]:
        jobs: list[RawJob] = []
        selectors = self.source.selectors
        card_selector = selectors.get("job_card")
        if not card_selector:
            return jobs
        for search_url in self.source.search_urls:
            response = self.client.get(search_url)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")
            for card in soup.select(card_selector):
                title_node = card.select_one(selectors.get("title", ""))
                location_node = card.select_one(selectors.get("location", ""))
                link_node = card.select_one(selectors.get("url", ""))
                href = ""
                if link_node is not None:
                    href = link_node.get("href", "")
                jobs.append(
                    RawJob(
                        source=self.source.name,
                        source_type=self.source.type,
                        company=self.source.company,
                        title=title_node.get_text(" ", strip=True) if title_node else "",
                        location=location_node.get_text(" ", strip=True) if location_node else None,
                        url=urljoin(search_url, href),
                        description_raw=card.get_text(" ", strip=True),
                    )
                )
        return jobs
