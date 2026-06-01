from __future__ import annotations

from datetime import datetime
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree

from jobagent.fetchers.base import BaseFetcher
from jobagent.models import RawJob


class RSSFetcher(BaseFetcher):
    def fetch(self) -> list[RawJob]:
        jobs: list[RawJob] = []
        for search_url in self.source.search_urls:
            response = self.client.get(search_url)
            response.raise_for_status()
            root = ElementTree.fromstring(response.text)
            for item in root.findall(".//item"):
                jobs.append(
                    RawJob(
                        source=self.source.name,
                        source_type=self.source.type,
                        company=self.source.company,
                        title=_text(item, "title"),
                        location=None,
                        url=_text(item, "link"),
                        description_raw=_text(item, "description"),
                        date_posted=_parse_date(_text(item, "pubDate")),
                    )
                )
        return jobs


def _text(node: ElementTree.Element, name: str) -> str:
    child = node.find(name)
    return child.text.strip() if child is not None and child.text else ""


def _parse_date(value: str) -> datetime | None:
    if not value:
        return None
    return parsedate_to_datetime(value)
