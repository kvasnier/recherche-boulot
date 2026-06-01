from jobagent.config import ProfileConfig
from jobagent.models import JobPosting, JobStatus
from jobagent.pipeline.prefilter import apply_prefilter, evaluate_job


PROFILE = ProfileConfig(
    profile={},
    positive_keywords=["AI Strategy", "Defense AI", "Head of AI"],
    negative_keywords=["internship", "software engineer", "junior"],
    job_families=["leadership"],
)


def test_prefilter_keeps_relevant_senior_role() -> None:
    job = JobPosting(
        source="x",
        source_type="lever",
        company="Example",
        title="Head of AI Strategy",
        location="Paris",
        url="https://example.com/1",
        description_clean="Defense AI program with C-level exposure",
        content_hash="1",
    )
    decision = evaluate_job(job, PROFILE)
    assert decision.keep is True
    assert "AI Strategy" in decision.positive_matches


def test_prefilter_rejects_junior_role() -> None:
    job = JobPosting(
        source="x",
        source_type="lever",
        company="Example",
        title="Junior Software Engineer",
        url="https://example.com/2",
        description_clean="internship on backend platform",
        content_hash="2",
    )
    processed = apply_prefilter(job, PROFILE)
    assert processed.status == JobStatus.REJECTED
