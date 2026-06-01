from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from selectolax.parser import HTMLParser

from jobagent.fetchers.base import BaseFetcher
from jobagent.models import RawJob


class MBDACareersFetcher(BaseFetcher):
    def fetch(self) -> list[RawJob]:
        start_url = next(iter(self.source.search_urls), "")
        if not start_url:
            return []

        listing_urls = _expand_listing_urls(self.client.get(start_url).text, start_url)
        jobs_by_url: dict[str, RawJob] = {}
        for listing_url in listing_urls:
            response = self.client.get(listing_url)
            response.raise_for_status()
            parser = HTMLParser(response.text)
            for anchor in parser.css("a.row-offer[href]"):
                href = anchor.attributes.get("href")
                if not href:
                    continue
                job_url = urljoin(listing_url, href)
                jobs_by_url[job_url] = RawJob(
                    source=self.source.name,
                    source_type=self.source.type,
                    company=self.source.company,
                    title=anchor.attributes.get("data-mt-job-name", "").strip(),
                    location=_clean_text(anchor.attributes.get("data-mt-job-location")),
                    employment_type=_clean_text(anchor.attributes.get("data-mt-job-contract")),
                    url=job_url,
                    description_raw="",
                    metadata={
                        "job_id": anchor.attributes.get("data-mt-job-id"),
                        "job_sector": anchor.attributes.get("data-mt-job-sector"),
                        "job_domain": anchor.attributes.get("data-mt-job-domain"),
                        "education_level": anchor.attributes.get("data-mt-job-education-level"),
                        "work_experience": anchor.attributes.get("data-mt-job-work-experience"),
                    },
                )

        jobs: list[RawJob] = []
        for job in jobs_by_url.values():
            response = self.client.get(job.url)
            response.raise_for_status()
            detailed_job = _enrich_job(job, response.text)
            jobs.append(detailed_job)
        return jobs


def _expand_listing_urls(html: str, base_url: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    urls = [base_url]
    page_numbers: set[int] = set()
    for link in soup.select("a.page-link[href]"):
        href = link.get("href", "")
        match = re.search(r"/page/(\d+)", href)
        if match:
            page_numbers.add(int(match.group(1)))
    if not page_numbers:
        return urls
    root = base_url.rstrip("/")
    return [root] + [f"{root}/page/{page_number}" for page_number in sorted(page_numbers)]


def _enrich_job(job: RawJob, html: str) -> RawJob:
    parser = HTMLParser(html)
    details = parser.css_first("section.offer-details")
    description = details.text(separator="\n", strip=True) if details is not None else ""
    detail_attributes = details.attributes if details is not None else {}
    title = _first_text(
        parser,
        [
            "section.offer-details h1",
            "h1",
            "meta[property='og:title']",
        ],
    ) or job.title
    location = detail_attributes.get("data-mt-job-location") or _first_text(
        parser,
        ["section.offer-details .field--name-name"],
    ) or job.location
    employment_type = detail_attributes.get("data-mt-job-contract") or job.employment_type

    metadata = dict(job.metadata)
    metadata["detail_fetched"] = True

    return job.model_copy(
        update={
            "title": title,
            "location": _clean_text(location),
            "employment_type": _clean_text(employment_type),
            "description_raw": description,
            "metadata": metadata,
        }
    )


def _first_text(parser: HTMLParser, selectors: list[str]) -> str | None:
    for selector in selectors:
        node = parser.css_first(selector)
        if node is None:
            continue
        if node.tag == "meta":
            content = node.attributes.get("content")
            if content:
                return content.strip()
            continue
        text = node.text(separator=" ", strip=True)
        if text:
            return text
    return None


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = " ".join(value.split())
    return cleaned or None
