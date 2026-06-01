from __future__ import annotations

from jobagent.models import JobPosting


SECTOR_LABELS = {
    "defense": "defense",
    "banking": "banque",
    "insurance": "assurance",
    "startup_scaleup": "startup",
    "consulting": "conseil",
    "cloud_data": "cloud/data",
    "critical_industry": "industrie_critique",
    "other": "autre",
}


def classify_sector(job: JobPosting) -> str:
    haystack = " ".join(
        filter(
            None,
            [
                job.source,
                job.company,
                job.title,
                job.location or "",
                job.description_clean,
            ],
        )
    ).lower()
    if _contains_any(
        haystack,
        [
            "thales",
            "mbda",
            "naval group",
            "dassault aviation",
            "helsing",
            "defense",
            "defence",
            "c2",
            "command and control",
            "military",
            "intel",
            "intelligence",
        ],
    ):
        return SECTOR_LABELS["defense"]
    if _contains_any(
        haystack,
        [
            "axa",
            "allianz",
            "cnp assurances",
            "maif",
            "macif",
            "covea",
            "insurance",
            "assurance",
        ],
    ):
        return SECTOR_LABELS["insurance"]
    if _contains_any(
        haystack,
        [
            "bnp paribas",
            "société générale",
            "societe generale",
            "crédit agricole",
            "credit agricole",
            "natixis",
            "bpce",
            "banque",
            "bank",
            "aml",
            "kyc",
            "cib",
            "financial services",
            "model risk",
        ],
    ):
        return SECTOR_LABELS["banking"]
    if _contains_any(
        haystack,
        [
            "mistral",
            "dust",
            "giskard",
            "lighton",
            "anthropic",
            "openai",
            "cohere",
            "poolside",
            "wellfound",
            "station f",
            "french tech",
            "startup",
            "scale-up",
            "scaleup",
            "b2b saas",
        ],
    ):
        return SECTOR_LABELS["startup_scaleup"]
    if _contains_any(
        haystack,
        [
            "bcg",
            "mckinsey",
            "quantumblack",
            "wavestone",
            "capgemini invent",
            "sia partners",
            "artefact",
            "consulting",
            "consultant",
            "advisory",
        ],
    ):
        return SECTOR_LABELS["consulting"]
    if _contains_any(
        haystack,
        [
            "dataiku",
            "databricks",
            "snowflake",
            "palantir",
            "hugging face",
            "google cloud",
            "aws",
            "microsoft",
            "enterprise ai",
            "cloud",
            "platform",
            "saas",
            "data platform",
        ],
    ):
        return SECTOR_LABELS["cloud_data"]
    if _contains_any(
        haystack,
        [
            "edf",
            "engie",
            "rte",
            "totalenergies",
            "air liquide",
            "schneider electric",
            "siemens",
            "renault",
            "stellantis",
            "michelin",
            "sncf",
            "orange",
            "bouygues telecom",
            "critical infrastructure",
            "regulated environment",
            "operational resilience",
            "energy",
            "telecom",
            "cybersecurity",
            "industry",
        ],
    ):
        return SECTOR_LABELS["critical_industry"]
    return SECTOR_LABELS["other"]


def _contains_any(haystack: str, terms: list[str]) -> bool:
    return any(term in haystack for term in terms)
