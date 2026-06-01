from jobagent.config import ProfileConfig
from jobagent.models import JobPosting, JobStatus
from jobagent.pipeline.prefilter import apply_prefilter, evaluate_job


PROFILE = ProfileConfig(
    profile={},
    positive_keywords=["AI Strategy", "Defense AI", "Head of AI"],
    negative_keywords=[
        "internship",
        "software engineer",
        "junior",
        "sales",
        "account executive",
        "product marketing",
        "business development",
    ],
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
    assert decision.excluded is False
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


def test_prefilter_excludes_individual_contributor_data_scientist() -> None:
    job = JobPosting(
        source="x",
        source_type="lever",
        company="Example",
        title="Senior Data Scientist",
        url="https://example.com/3",
        description_clean="Build NLP models and experiments as individual contributor.",
        content_hash="3",
    )
    decision = evaluate_job(job, PROFILE)
    assert decision.excluded is True
    assert decision.keep is False


def test_prefilter_excludes_pure_commercial_role() -> None:
    job = JobPosting(
        source="x",
        source_type="lever",
        company="Example",
        title="Account Executive",
        url="https://example.com/4",
        description_clean="Own sales pipeline and commercial targets for enterprise accounts.",
        content_hash="4",
    )
    decision = evaluate_job(job, PROFILE)
    assert decision.excluded is True
    assert decision.keep is False


def test_prefilter_keeps_hybrid_customer_facing_ai_role() -> None:
    job = JobPosting(
        source="x",
        source_type="lever",
        company="Example",
        title="Senior AI Deployment Strategist",
        url="https://example.com/5",
        description_clean=(
            "Customer-facing strategic advisory, presales and postsales leadership, "
            "AI deployment, C-suite workshops and cross-functional delivery."
        ),
        content_hash="5",
    )
    decision = evaluate_job(job, PROFILE)
    assert decision.excluded is False
    assert decision.keep is True


def test_prefilter_keeps_regulated_ai_governance_role() -> None:
    job = JobPosting(
        source="x",
        source_type="manual_url",
        company="Example Bank",
        title="AI Governance Manager",
        url="https://example.com/6",
        description_clean="Model risk, compliance, AI governance and senior stakeholder management.",
        content_hash="6",
    )
    decision = evaluate_job(job, PROFILE)
    assert decision.excluded is False
    assert decision.keep is True
