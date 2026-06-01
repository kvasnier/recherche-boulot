from __future__ import annotations

from dataclasses import dataclass

from jobagent.config import ProfileConfig
from jobagent.models import JobPosting, JobStatus


@dataclass
class PrefilterDecision:
    keep: bool
    positive_matches: list[str]
    negative_matches: list[str]


def evaluate_job(job: JobPosting, profile: ProfileConfig) -> PrefilterDecision:
    haystack = " ".join(
        filter(None, [job.title, job.company, job.location or "", job.description_clean])
    ).lower()
    positive = [term for term in profile.positive_keywords if term.lower() in haystack]
    negative = [term for term in profile.negative_keywords if term.lower() in haystack]
    keep = bool(positive) and not _is_strong_negative(negative, haystack)
    return PrefilterDecision(keep=keep, positive_matches=positive, negative_matches=negative)


def apply_prefilter(job: JobPosting, profile: ProfileConfig) -> JobPosting:
    decision = evaluate_job(job, profile)
    if decision.negative_matches:
        job.red_flags = sorted(set(job.red_flags + decision.negative_matches))
    if not decision.keep:
        job.status = JobStatus.REJECTED
        if not job.category:
            job.category = "prefilter_rejected"
    return job


def _is_strong_negative(matches: list[str], haystack: str) -> bool:
    if not matches:
        return False
    if any(term in {"internship", "stage", "alternance", "junior", "graduate program"} for term in matches):
        return True
    pure_engineering = {"software engineer", "backend engineer", "frontend engineer", "ML engineer"}
    return any(term in pure_engineering for term in matches) and "manager" not in haystack
