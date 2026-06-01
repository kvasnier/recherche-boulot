from jobagent.fetchers.ashby import _extract_app_data, _join_location
from jobagent.fetchers.greenhouse import _metadata_to_dict
from jobagent.fetchers.mbda import _expand_listing_urls
from jobagent.fetchers.thales import _extract_job_posting_payload, _parse_job_detail
from jobagent.discovery import _detect_ats_from_response
from jobagent.config import SourceConfig


def test_greenhouse_metadata_to_dict() -> None:
    payload = [
        {"name": "Remote?", "value": "Yes"},
        {"name": "Department", "value": "Strategy"},
        {"name": "Ignored", "value": None},
    ]
    assert _metadata_to_dict(payload) == {"Remote?": "Yes", "Department": "Strategy"}


def test_extract_app_data_from_ashby_html() -> None:
    html = """
    <html>
      <script>
        window.__appData = {"jobBoard":{"jobPostings":[{"id":"abc","title":"AI Strategist","locationName":"Paris","secondaryLocations":[{"locationName":"Remote"}]}]}};
      </script>
    </html>
    """
    payload = _extract_app_data(html)
    posting = payload["jobBoard"]["jobPostings"][0]
    assert posting["title"] == "AI Strategist"
    assert _join_location(posting) == "Paris / Remote"


def test_expand_mbda_listing_urls_from_pagination() -> None:
    html = """
    <html>
      <a class="page-link" href="/country-fr/careers/job-vacancies/page/2">2</a>
      <a class="page-link" href="/country-fr/careers/job-vacancies/page/4">4</a>
    </html>
    """
    urls = _expand_listing_urls(html, "https://www.mbda-systems.com/country-fr/careers/job-vacancies")
    assert urls == [
        "https://www.mbda-systems.com/country-fr/careers/job-vacancies",
        "https://www.mbda-systems.com/country-fr/careers/job-vacancies/page/2",
        "https://www.mbda-systems.com/country-fr/careers/job-vacancies/page/4",
    ]


def test_extract_job_posting_payload_from_thales_ld_json() -> None:
    html = """
    <html>
      <script type="application/ld+json">
        {
          "@context": "http://schema.org",
          "@type": "JobPosting",
          "title": "AI Strategy Lead",
          "datePosted": "2026-05-20",
          "employmentType": ["FULL_TIME"],
          "jobLocation": {
            "@type": "Place",
            "address": {
              "@type": "PostalAddress",
              "addressCountry": "France",
              "addressLocality": "Paris",
              "addressRegion": "Ile-de-France"
            }
          },
          "description": "<p>Trusted advisor for AI deployment.</p>",
          "hiringOrganization": {"@type": "Organization", "name": "Thales"}
        }
      </script>
    </html>
    """
    payload = _extract_job_posting_payload(html)
    assert payload["title"] == "AI Strategy Lead"
    assert payload["jobLocation"]["address"]["addressCountry"] == "France"


def test_parse_thales_job_detail_rejects_non_france() -> None:
    html = """
    <html>
      <script type="application/ld+json">
        {
          "@context": "http://schema.org",
          "@type": "JobPosting",
          "title": "AI Strategy Lead",
          "datePosted": "2026-05-20",
          "employmentType": ["FULL_TIME"],
          "jobLocation": {
            "@type": "Place",
            "address": {
              "@type": "PostalAddress",
              "addressCountry": "Canada",
              "addressLocality": "Montreal",
              "addressRegion": "Quebec"
            }
          },
          "description": "<p>Trusted advisor for AI deployment.</p>",
          "hiringOrganization": {"@type": "Organization", "name": "Thales"}
        }
      </script>
    </html>
    """
    job = _parse_job_detail("thales", "thales_sitemap", "Thales", "https://example.com/job", html)
    assert job is None


def test_discover_ats_detects_lever() -> None:
    source = SourceConfig(name="mistral", type="generic_html", company="Mistral", domains=["mistral.ai"])
    discovered = _detect_ats_from_response(
        source,
        "https://jobs.lever.co/mistral",
        "<html><body>jobs.lever.co/mistral</body></html>",
    )
    assert discovered is not None
    assert discovered.type == "lever"
    assert discovered.company_slug == "mistral"
