from __future__ import annotations

from email import policy
from email.parser import BytesParser
from pathlib import Path
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from jobagent.fetchers.base import BaseFetcher
from jobagent.models import RawJob


class LinkedInEmailFetcher(BaseFetcher):
    def fetch(self) -> list[RawJob]:
        import_dir = Path(self.source.import_dir or self.settings.email_import_dir)
        if not import_dir.exists():
            return []
        jobs: list[RawJob] = []
        for path in sorted(import_dir.glob("*")):
            if path.suffix == ".eml":
                jobs.extend(_parse_eml(path, self.source))
            elif path.suffix in {".html", ".htm"}:
                jobs.extend(_parse_html(path.read_text(encoding="utf-8"), self.source))
        return jobs


def _parse_eml(path: Path, source) -> list[RawJob]:
    message = BytesParser(policy=policy.default).parsebytes(path.read_bytes())
    html_payload = ""
    for part in message.walk():
        if part.get_content_type() == "text/html":
            html_payload = part.get_content()
            break
    return _parse_html(html_payload, source)


def _parse_html(html: str, source) -> list[RawJob]:
    soup = BeautifulSoup(html, "html.parser")
    jobs: list[RawJob] = []
    seen_urls: set[str] = set()
    for link in soup.find_all("a", href=True):
        href = link["href"]
        if not _is_supported_alert_link(href) or href in seen_urls:
            continue
        seen_urls.add(href)
        title = link.get_text(" ", strip=True)
        domain = urlparse(href).netloc
        jobs.append(
            RawJob(
                source=source.name,
                source_type=source.type,
                company=domain,
                title=title or "LinkedIn alert",
                url=href,
                description_raw=title,
            )
        )
    return jobs


def _is_supported_alert_link(href: str) -> bool:
    supported_domains = [
        "linkedin.com/jobs/view",
        "welcometothejungle.com",
        "apec.fr",
        "efinancialcareers",
        "hellowork.com",
        "lesjeudis.com",
        "francetravail.fr",
        "indeed.com",
        "indeed.fr",
    ]
    return any(domain in href for domain in supported_domains)
