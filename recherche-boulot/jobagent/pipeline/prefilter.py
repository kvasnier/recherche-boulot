from __future__ import annotations

from dataclasses import dataclass

from jobagent.config import ProfileConfig
from jobagent.models import JobPosting, JobStatus


@dataclass
class PrefilterDecision:
    keep: bool
    excluded: bool
    positive_matches: list[str]
    negative_matches: list[str]


def evaluate_job(job: JobPosting, profile: ProfileConfig) -> PrefilterDecision:
    haystack = " ".join(
        filter(None, [job.title, job.company, job.location or "", job.description_clean])
    ).lower()
    positive = [term for term in profile.positive_keywords if term.lower() in haystack]
    negative = [term for term in profile.negative_keywords if term.lower() in haystack]
    excluded = _is_excluded_role(negative, haystack)
    keep = (_has_base_fit_signal(haystack, positive, profile.job_families) or bool(positive)) and not excluded
    return PrefilterDecision(
        keep=keep,
        excluded=excluded,
        positive_matches=positive,
        negative_matches=negative,
    )


def apply_prefilter(job: JobPosting, profile: ProfileConfig) -> JobPosting:
    decision = evaluate_job(job, profile)
    if decision.negative_matches:
        job.red_flags = sorted(set(job.red_flags + decision.negative_matches))
    if not decision.keep:
        job.status = JobStatus.REJECTED
        if not job.category:
            job.category = "prefilter_rejected"
    return job


def _is_excluded_role(matches: list[str], haystack: str) -> bool:
    if not matches:
        matches = []

    strong_exclusions = {"internship", "stage", "alternance", "junior", "graduate program"}
    if any(term in strong_exclusions for term in matches):
        return True

    if _is_pure_engineering_role(matches, haystack):
        return True
    if _is_individual_contributor_data_science_role(haystack):
        return True
    if _is_pure_commercial_role(matches, haystack):
        return True
    return False


def _is_pure_engineering_role(matches: list[str], haystack: str) -> bool:
    pure_engineering = {"software engineer", "backend engineer", "frontend engineer", "ML engineer"}
    has_engineering_signal = any(term in pure_engineering for term in matches)
    engineering_terms = [
        "software engineer",
        "backend engineer",
        "frontend engineer",
        "ml engineer",
        "machine learning engineer",
        "full stack engineer",
    ]
    has_engineering_signal = has_engineering_signal or any(term in haystack for term in engineering_terms)
    leadership_terms = ["manager", "head", "director", "leadership", "strategy", "principal"]
    return has_engineering_signal and not any(term in haystack for term in leadership_terms)


def _is_individual_contributor_data_science_role(haystack: str) -> bool:
    ic_data_science_terms = [
        "data scientist",
        "research scientist",
        "applied scientist",
        "research engineer",
    ]
    leadership_terms = ["manager", "management", "head", "director", "lead", "principal", "strategy"]
    return any(term in haystack for term in ic_data_science_terms) and not any(
        term in haystack for term in leadership_terms
    )


def _is_pure_commercial_role(matches: list[str], haystack: str) -> bool:
    commercial_title_terms = [
        "account executive",
        "business development representative",
        "sales development representative",
        "sdr",
        "account manager",
        "sales manager",
        "business development manager",
        "product marketing",
    ]
    has_commercial_title = any(term in haystack for term in commercial_title_terms)
    hybrid_terms = [
        "ai",
        "strategy",
        "deployment",
        "advisory",
        "transformation",
        "solution",
        "technical",
        "presales",
        "postsales",
        "customer",
        "c-suite",
        "change management",
        "adoption",
    ]
    return has_commercial_title and not any(term in haystack for term in hybrid_terms)


def _has_base_fit_signal(haystack: str, positive_matches: list[str], job_families: list[str]) -> bool:
    if positive_matches:
        return True
    broad_terms = [
        "ai strategy",
        "ai transformation",
        "ai deployment",
        "deployment",
        "transformation",
        "governance",
        "model risk",
        "responsible ai",
        "head of ai",
        "head of data science",
        "director ai",
        "strategic advisory",
        "enterprise ai",
        "forward deployed",
        "solution strategy",
        "regulated environment",
        "operational resilience",
        "financial services",
        "insurance transformation",
        "industrial ai",
    ]
    if any(term in haystack for term in broad_terms):
        return True
    return any(family.lower() in haystack for family in job_families)
