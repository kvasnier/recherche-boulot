import json
from pathlib import Path

from jobagent.models import ScoringResult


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
