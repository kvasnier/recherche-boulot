from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from openai import OpenAI

from jobagent.config import ROOT_DIR, ProfileConfig, load_scoring_schema, load_settings
from jobagent.models import JobPosting, JobStatus, ScoringResult


PROMPT_PATH = ROOT_DIR / "jobagent" / "prompts" / "scoring_prompt.md"


def score_job(job: JobPosting, profile: ProfileConfig) -> JobPosting:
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

    job.fit_score = result.fit_score
    job.recommendation = result.recommendation
    job.category = result.category
    job.fit_reasons = result.fit_reasons
    job.red_flags = sorted(set(job.red_flags + result.red_flags))
    job.missing_information = result.missing_information
    job.suggested_application_angle = result.suggested_application_angle
    job.score_breakdown = result.score_breakdown.model_dump()
    job.scoring_model = settings.openai_model
    job.scoring_date = datetime.utcnow()
    job.status = JobStatus.SCORED
    return job


def _load_prompt() -> str:
    return Path(PROMPT_PATH).read_text(encoding="utf-8")
