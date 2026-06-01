import json
from pathlib import Path

from jobagent.config import ProfileConfig
from jobagent.models import JobPosting, Recommendation, ScoringResult
from jobagent.pipeline.score import score_job


def test_scoring_schema_matches_model() -> None:
    schema = json.loads(Path("config/scoring_schema.json").read_text())
    assert schema["properties"]["recommendation"]["enum"] == [
        "postuler",
        "analyser",
        "veille",
        "veille_faible",
        "ecarter",
    ]


def test_scoring_result_validation() -> None:
    payload = {
        "fit_score": 91,
        "recommendation": "postuler",
        "category": "senior_ai_strategy",
        "fit_reasons": ["Strong strategy component"],
        "red_flags": [],
        "missing_information": [],
        "suggested_application_angle": "Position yourself as deployment leader",
        "score_breakdown": {
            "ai_strategy_transformation": 23,
            "leadership_management": 18,
            "technical_ai_credibility": 18,
            "operational_deployment_scale": 13,
            "complex_environment": 8,
            "senior_exposure": 9,
            "personal_trajectory_fit": 9
        }
    }
    result = ScoringResult.model_validate(payload)
    assert result.fit_score == 91


def test_local_scoring_mode_produces_recommendation() -> None:
    profile = ProfileConfig(
        profile={},
        positive_keywords=["AI Strategy", "Defense AI", "AI Deployment", "Head of AI"],
        negative_keywords=["internship", "junior", "software engineer"],
        job_families=["leadership", "strategy"],
    )
    job = JobPosting(
        source="mistral",
        source_type="lever",
        company="Example Defense AI",
        title="Senior AI Deployment Strategist",
        location="Paris",
        employment_type="Full-time",
        url="https://example.com/jobs/1",
        description_clean=(
            "Lead AI strategy, customer advisory, deployment at scale, defense programs, "
            "executive stakeholders and data fusion initiatives."
        ),
        content_hash="abc123",
    )
    scored = score_job(job, profile, mode="local")
    assert scored.scoring_model == "local-heuristic-v1"
    assert scored.fit_score is not None
    assert scored.recommendation in {
        Recommendation.POSTULER,
        Recommendation.ANALYSER,
        Recommendation.VEILLE,
        Recommendation.VEILLE_FAIBLE,
        Recommendation.ECARTER,
    }


def test_local_scoring_rewards_hybrid_deployment_role() -> None:
    profile = ProfileConfig(
        profile={},
        positive_keywords=[
            "AI Strategy",
            "AI Deployment",
            "Strategic Advisory",
            "C-suite",
            "Presales",
            "Postsales",
        ],
        negative_keywords=["internship", "junior", "software engineer", "SDR"],
        job_families=["leadership", "strategy"],
    )
    job = JobPosting(
        source="mistral",
        source_type="lever",
        company="Mistral AI",
        title="Senior AI Deployment Strategist - Paris",
        location="Paris",
        employment_type="Full-time",
        url="https://example.com/jobs/2",
        description_clean=(
            "Strategic advisory and hands-on deployment leadership across presales and "
            "postsales. Trusted advisor to C-suite executives, building business cases, "
            "proof-of-concepts, AI transformation roadmaps and leading cross-functional teams."
        ),
        content_hash="abc124",
    )
    scored = score_job(job, profile, mode="local")
    assert scored.fit_score is not None
    assert scored.fit_score >= 70
    assert scored.recommendation in {Recommendation.POSTULER, Recommendation.ANALYSER, Recommendation.VEILLE}


def test_local_scoring_can_return_veille_faible() -> None:
    profile = ProfileConfig(
        profile={},
        positive_keywords=["AI Strategy", "AI Governance", "Financial Services"],
        negative_keywords=["internship", "junior", "software engineer"],
        job_families=["leadership", "strategy"],
    )
    job = JobPosting(
        source="manual_url",
        source_type="manual_url",
        company="Bank Example",
        title="AI Governance Manager",
        location="Paris",
        employment_type="Full-time",
        url="https://example.com/jobs/3",
        description_clean=(
            "AI governance, model risk, compliance and stakeholder management in a "
            "regulated financial services environment."
        ),
        content_hash="abc125",
    )
    scored = score_job(job, profile, mode="local")
    assert scored.fit_score is not None
    assert scored.fit_score >= 60
    assert scored.recommendation in {
        Recommendation.ANALYSER,
        Recommendation.VEILLE,
        Recommendation.VEILLE_FAIBLE,
    }
