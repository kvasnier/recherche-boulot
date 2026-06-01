from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Literal

from openai import OpenAI

from jobagent.config import ROOT_DIR, ProfileConfig, load_scoring_schema, load_settings
from jobagent.models import JobPosting, JobStatus, Recommendation, ScoreBreakdown, ScoringResult


PROMPT_PATH = ROOT_DIR / "jobagent" / "prompts" / "scoring_prompt.md"


ScoreMode = Literal["auto", "openai", "local"]


def score_job(job: JobPosting, profile: ProfileConfig, mode: ScoreMode = "auto") -> JobPosting:
    if mode == "local":
        result = _score_job_local(job, profile)
        scoring_model = "local-heuristic-v1"
    elif mode == "openai":
        result, scoring_model = _score_job_openai(job, profile)
    else:
        try:
            result, scoring_model = _score_job_openai(job, profile)
        except Exception:
            result = _score_job_local(job, profile)
            scoring_model = "local-heuristic-v1"

    job.fit_score = result.fit_score
    job.recommendation = result.recommendation
    job.category = result.category
    job.fit_reasons = result.fit_reasons
    job.red_flags = sorted(set(job.red_flags + result.red_flags))
    job.missing_information = result.missing_information
    job.suggested_application_angle = result.suggested_application_angle
    job.score_breakdown = result.score_breakdown.model_dump()
    job.scoring_model = scoring_model
    job.scoring_date = datetime.utcnow()
    job.status = JobStatus.SCORED
    return job


def _score_job_openai(job: JobPosting, profile: ProfileConfig) -> tuple[ScoringResult, str]:
    settings = load_settings()
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is missing.")

    client = OpenAI(api_key=settings.openai_api_key)
    system_prompt = _load_prompt()
    user_payload = {
        "profile": profile.model_dump(),
        "job": {
            "title": job.title,
            "company": job.company,
            "location": job.location,
            "remote_policy": job.remote_policy,
            "employment_type": job.employment_type,
            "description_clean": job.description_clean,
            "url": job.url,
        },
        "rules": load_scoring_schema(),
    }
    try:
        response = client.responses.parse(
            model=settings.openai_model,
            input=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(user_payload, ensure_ascii=True)},
            ],
            text_format=ScoringResult,
        )
        result = response.output_parsed
    except AttributeError:
        response = client.responses.create(
            model=settings.openai_model,
            input=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(user_payload, ensure_ascii=True)},
            ],
            text={
                "format": {
                    "type": "json_schema",
                    "name": "job_scoring",
                    "strict": True,
                    "schema": load_scoring_schema(),
                }
            },
        )
        result = ScoringResult.model_validate_json(response.output_text)
    return result, settings.openai_model


def _score_job_local(job: JobPosting, profile: ProfileConfig) -> ScoringResult:
    haystack = " ".join(
        filter(
            None,
            [
                job.title,
                job.company,
                job.location or "",
                job.remote_policy or "",
                job.employment_type or "",
                job.description_clean,
            ],
        )
    ).lower()
    positive_matches = [term for term in profile.positive_keywords if term.lower() in haystack]
    negative_matches = [term for term in profile.negative_keywords if term.lower() in haystack]

    strategy_terms = _count_matches(
        haystack,
        ["strategy", "transformation", "deployment", "adoption", "advis", "change", "scale"],
    )
    leadership_terms = _count_matches(
        haystack,
        ["head", "director", "lead", "manager", "leadership", "team", "stakeholder"],
    )
    technical_terms = _count_matches(
        haystack,
        ["ai", "llm", "rag", "nlp", "computer vision", "data fusion", "decision support"],
    )
    domain_terms = _count_matches(
        haystack,
        ["defense", "defence", "sovereign", "critical", "c2", "command and control", "intelligence"],
    )
    senior_terms = _count_matches(
        haystack,
        ["c-level", "executive", "customer", "client", "partner", "presales", "advisory"],
    )
    trajectory_terms = _count_matches(
        haystack,
        ["deployment", "strategy", "defense", "data science", "artificial intelligence", "innovation"],
    )

    breakdown = ScoreBreakdown(
        ai_strategy_transformation=min(25, strategy_terms * 4 + _bonus_if_title_contains(job.title, ["strategy", "transformation", "deployment"], 6)),
        leadership_management=min(20, leadership_terms * 3 + _bonus_if_title_contains(job.title, ["head", "director", "manager", "lead"], 5)),
        technical_ai_credibility=min(20, technical_terms * 3 + _bonus_if_title_contains(job.title, ["ai", "data", "genai"], 4)),
        defense_sovereignty_operational=min(15, domain_terms * 3 + _bonus_if_title_contains(job.title, ["defense", "sovereign", "c2"], 3)),
        senior_exposure=min(10, senior_terms * 2 + _bonus_if_title_contains(job.title, ["principal", "strategist", "director"], 2)),
        personal_trajectory_fit=min(10, trajectory_terms * 2),
    )
    fit_score = sum(breakdown.model_dump().values())

    penalties = 0
    if any(term in negative_matches for term in ["internship", "stage", "alternance", "junior", "graduate program"]):
        penalties += 35
    if any(term in negative_matches for term in ["software engineer", "backend engineer", "frontend engineer", "ML engineer"]):
        penalties += 20
    if any(term in negative_matches for term in ["sales", "SDR", "account executive", "product marketing"]):
        penalties += 25
    fit_score = max(0, min(100, fit_score - penalties))

    recommendation = _recommendation_from_score(fit_score)
    category = _category_from_score(fit_score, domain_terms, leadership_terms)
    fit_reasons = _fit_reasons(job, positive_matches, breakdown)
    red_flags = _red_flags(job, negative_matches, senior_terms, strategy_terms)
    missing_information = _missing_information(job, haystack)
    suggested_application_angle = _application_angle(job, breakdown, domain_terms)

    return ScoringResult(
        fit_score=fit_score,
        recommendation=recommendation,
        category=category,
        fit_reasons=fit_reasons,
        red_flags=red_flags,
        missing_information=missing_information,
        suggested_application_angle=suggested_application_angle,
        score_breakdown=breakdown,
    )


def _load_prompt() -> str:
    return Path(PROMPT_PATH).read_text(encoding="utf-8")


def _count_matches(haystack: str, terms: list[str]) -> int:
    return sum(1 for term in terms if term in haystack)


def _bonus_if_title_contains(title: str, terms: list[str], bonus: int) -> int:
    lowered_title = title.lower()
    return bonus if any(term in lowered_title for term in terms) else 0


def _recommendation_from_score(score: int) -> Recommendation:
    if score >= 90:
        return Recommendation.POSTULER
    if score >= 80:
        return Recommendation.ANALYSER
    if score >= 70:
        return Recommendation.VEILLE
    return Recommendation.ECARTER


def _category_from_score(score: int, domain_terms: int, leadership_terms: int) -> str:
    if domain_terms >= 2 and leadership_terms >= 2:
        return "defense_ai_leadership"
    if score >= 80:
        return "senior_ai_strategy"
    if score >= 70:
        return "interesting_watchlist"
    return "low_fit"


def _fit_reasons(job: JobPosting, positive_matches: list[str], breakdown: ScoreBreakdown) -> list[str]:
    reasons: list[str] = []
    if breakdown.ai_strategy_transformation >= 16:
        reasons.append("Composante forte de strategie IA, transformation ou deploiement")
    if breakdown.leadership_management >= 12:
        reasons.append("Dimension leadership ou management explicite")
    if breakdown.technical_ai_credibility >= 12:
        reasons.append("Credibilite technique IA visible dans le poste")
    if breakdown.defense_sovereignty_operational >= 9:
        reasons.append("Contexte defense, souverainete ou operations critiques")
    reasons.extend(f"Mot-cle positif detecte: {term}" for term in positive_matches[:3])
    if not reasons:
        reasons.append(f"Intitule potentiellement pertinent: {job.title}")
    return reasons[:5]


def _red_flags(
    job: JobPosting,
    negative_matches: list[str],
    senior_terms: int,
    strategy_terms: int,
) -> list[str]:
    flags = [f"Mot-cle negatif detecte: {term}" for term in negative_matches[:4]]
    if senior_terms == 0:
        flags.append("Exposition senior, client ou C-level peu explicite")
    if strategy_terms == 0:
        flags.append("Dimension strategie ou transformation peu explicite")
    if not job.location:
        flags.append("Localisation non precisee")
    return flags[:5]


def _missing_information(job: JobPosting, haystack: str) -> list[str]:
    missing: list[str] = []
    if not job.location:
        missing.append("Localisation exacte ou politique hybride/remote")
    if not job.employment_type:
        missing.append("Type de contrat")
    if "manager" not in haystack and "director" not in haystack and "head" not in haystack:
        missing.append("Taille d'equipe ou responsabilite manageriale")
    if "client" not in haystack and "customer" not in haystack and "stakeholder" not in haystack:
        missing.append("Niveau d'interaction avec clients ou decideurs senior")
    return missing[:4]


def _application_angle(job: JobPosting, breakdown: ScoreBreakdown, domain_terms: int) -> str:
    if domain_terms >= 2:
        return (
            "Mettre en avant la combinaison defense, IA operationnelle, transformation et "
            "pilotage d'equipes pluridisciplinaires."
        )
    if breakdown.ai_strategy_transformation >= 16:
        return (
            "Se positionner sur la strategie IA, l'adoption a l'echelle et le passage "
            "de la vision aux deploiements concrets."
        )
    return (
        f"Articuler la candidature autour du role {job.title}, de la credibilite IA senior "
        "et de l'impact operationnel."
    )
