from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urlparse

import yaml
from selectolax.parser import HTMLParser

from jobagent.config import ROOT_DIR, AppSettings, SourceConfig


GENERATED_SOURCES_PATH = ROOT_DIR / "config" / "sources.generated.yml"


@dataclass
class DiscoveredSource:
    name: str
    type: str
    company: str
    enabled: bool
    career_urls: list[str]
    domains: list[str]
    company_slug: str | None = None
    board_token: str | None = None
    company_identifier: str | None = None
    ats_hint: str | None = None
    tags: list[str] | None = None


def discover_sources(source_configs: list[SourceConfig], settings: AppSettings) -> list[DiscoveredSource]:
    import httpx

    client = httpx.Client(
        timeout=settings.http_timeout,
        headers={"User-Agent": settings.user_agent},
        follow_redirects=True,
    )
    discovered: list[DiscoveredSource] = []
    for source in source_configs:
        candidates = source.career_urls or source.search_urls or _career_urls_from_domains(source.domains)
        if not candidates:
            continue
        match = None
        for url in candidates:
            try:
                response = client.get(url)
                response.raise_for_status()
            except Exception:
                continue
            match = _detect_ats_from_response(source, str(response.url), response.text)
            if match is not None:
                discovered.append(match)
                break
        if match is None:
            discovered.append(
                DiscoveredSource(
                    name=source.name,
                    type="generic_html",
                    company=source.company,
                    enabled=False,
                    career_urls=candidates,
                    domains=source.domains,
                    ats_hint=source.ats_hint or "generic_html",
                    tags=sorted(set(source.tags + ["generated", "needs-manual-selectors"])),
                )
            )
    return discovered


def write_generated_sources(sources: list[DiscoveredSource], path: Path = GENERATED_SOURCES_PATH) -> Path:
    payload = {"sources": [asdict(source) for source in sources]}
    path.write_text(yaml.safe_dump(payload, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return path


def _detect_ats_from_response(source: SourceConfig, url: str, html: str) -> DiscoveredSource | None:
    haystack = html.lower()
    if "api.lever.co" in haystack or "jobs.lever.co" in url:
        slug = _slug_from_url(url, "jobs.lever.co")
        return DiscoveredSource(
            name=source.name,
            type="lever",
            company=source.company,
            enabled=False,
            career_urls=[url],
            domains=source.domains,
            company_slug=slug,
            ats_hint="lever",
            tags=sorted(set(source.tags + ["generated", "ats:lever"])),
        )
    if "boards-api.greenhouse.io" in haystack or "greenhouse.io" in url:
        token = _extract_greenhouse_board_token(url, html)
        return DiscoveredSource(
            name=source.name,
            type="greenhouse",
            company=source.company,
            enabled=False,
            career_urls=[url],
            domains=source.domains,
            board_token=token,
            ats_hint="greenhouse",
            tags=sorted(set(source.tags + ["generated", "ats:greenhouse"])),
        )
    if "ashbyhq.com" in haystack or "jobs.ashbyhq.com" in url:
        slug = _slug_from_url(url, "jobs.ashbyhq.com")
        return DiscoveredSource(
            name=source.name,
            type="ashby",
            company=source.company,
            enabled=False,
            career_urls=[url],
            domains=source.domains,
            company_slug=slug,
            ats_hint="ashby",
            tags=sorted(set(source.tags + ["generated", "ats:ashby"])),
        )
    if "smartrecruiters.com" in haystack or "smartrecruiters.com" in url:
        identifier = _extract_smartrecruiters_identifier(url)
        return DiscoveredSource(
            name=source.name,
            type="smartrecruiters",
            company=source.company,
            enabled=False,
            career_urls=[url],
            domains=source.domains,
            company_identifier=identifier,
            ats_hint="smartrecruiters",
            tags=sorted(set(source.tags + ["generated", "ats:smartrecruiters"])),
        )
    if "teamtailor" in haystack or "teamtailor" in urlparse(url).netloc:
        return DiscoveredSource(
            name=source.name,
            type="teamtailor",
            company=source.company,
            enabled=False,
            career_urls=[url],
            domains=source.domains,
            ats_hint="teamtailor",
            tags=sorted(set(source.tags + ["generated", "ats:teamtailor"])),
        )
    if "recruitee" in haystack or "recruitee.com" in url:
        slug = urlparse(url).netloc.split(".")[0]
        return DiscoveredSource(
            name=source.name,
            type="recruitee",
            company=source.company,
            enabled=False,
            career_urls=[url],
            domains=source.domains,
            company_slug=slug,
            ats_hint="recruitee",
            tags=sorted(set(source.tags + ["generated", "ats:recruitee"])),
        )
    if "myworkdayjobs.com" in haystack or "myworkdayjobs.com" in url:
        return DiscoveredSource(
            name=source.name,
            type="generic_html",
            company=source.company,
            enabled=False,
            career_urls=[url],
            domains=source.domains,
            ats_hint="workday",
            tags=sorted(set(source.tags + ["generated", "ats:workday", "manual-feed"])),
        )
    parser = HTMLParser(html)
    if parser.css_first("script[type='application/ld+json']") is not None:
        return DiscoveredSource(
            name=source.name,
            type="generic_html",
            company=source.company,
            enabled=False,
            career_urls=[url],
            domains=source.domains,
            ats_hint="generic_html",
            tags=sorted(set(source.tags + ["generated", "ats:generic_html"])),
        )
    return None


def _career_urls_from_domains(domains: list[str]) -> list[str]:
    candidates: list[str] = []
    for domain in domains:
        normalized = domain.replace("https://", "").replace("http://", "").strip("/")
        if not normalized:
            continue
        candidates.extend(
            [
                f"https://{normalized}",
                f"https://{normalized}/careers",
                f"https://{normalized}/jobs",
                f"https://{normalized}/careers/jobs",
            ]
        )
    return list(dict.fromkeys(candidates))


def _slug_from_url(url: str, expected_host: str) -> str | None:
    parsed = urlparse(url)
    if expected_host not in parsed.netloc:
        return None
    parts = [part for part in parsed.path.split("/") if part]
    return parts[0] if parts else None


def _extract_greenhouse_board_token(url: str, html: str) -> str | None:
    parsed = urlparse(url)
    parts = [part for part in parsed.path.split("/") if part]
    if "greenhouse.io" in parsed.netloc and parts:
        return parts[-1]
    parser = HTMLParser(html)
    for script in parser.css("script"):
        text = script.text(strip=True)
        marker = "boards-api.greenhouse.io/v1/boards/"
        if marker in text:
            return text.split(marker, 1)[1].split("/", 1)[0]
    return None


def _extract_smartrecruiters_identifier(url: str) -> str | None:
    parsed = urlparse(url)
    parts = [part for part in parsed.path.split("/") if part]
    if not parts:
        return None
    if parts[0].lower() == "smartrecruiters":
        return parts[1] if len(parts) > 1 else None
    return parts[-1]
