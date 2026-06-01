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
            "defense_sovereignty_operational": 14,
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
        Recommendation.ECARTER,
    }
