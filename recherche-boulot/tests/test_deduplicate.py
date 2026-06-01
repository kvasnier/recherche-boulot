from jobagent.models import JobPosting
from jobagent.pipeline.deduplicate import canonicalize_url, deduplicate_jobs


def test_canonicalize_url_sorts_query_params() -> None:
    url = "https://example.com/jobs/42?b=2&a=1"
    assert canonicalize_url(url) == "https://example.com/jobs/42?a=1&b=2"


def test_deduplicate_jobs_removes_duplicates() -> None:
    first = JobPosting(
        source="x",
        source_type="lever",
        company="Example",
        title="Head of AI",
        url="https://example.com/jobs/42?a=1&b=2",
        content_hash="abc",
    )
    second = JobPosting(
        source="x",
        source_type="lever",
        company="Example",
        title="Head of AI",
        url="https://example.com/jobs/42?b=2&a=1",
        content_hash="abc",
    )
    assert len(deduplicate_jobs([first, second])) == 1
