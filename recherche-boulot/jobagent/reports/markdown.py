from __future__ import annotations

from datetime import datetime

from jobagent.models import JobPosting, Recommendation, SourceChecklistItem
from jobagent.pipeline.sector import classify_sector


def render_markdown(jobs: list[JobPosting]) -> str:
    groups = _group_jobs_by_recommendation(jobs)
    lines = [
        "# Job Search Report",
        "",
        f"Genere le {datetime.utcnow().isoformat()}Z",
        "",
        "## Resume executif",
        "",
        f"- Offres totales: {len(jobs)}",
        f"- A postuler: {len(groups['postuler'])}",
        f"- A analyser: {len(groups['analyser'])}",
        f"- En veille active: {len(groups['veille'])}",
        f"- En veille faible: {len(groups['veille_faible'])}",
        f"- Ecartees: {len(groups['ecarter'])}",
        "",
    ]
    sections = [
        ("Top offres a postuler", groups["postuler"]),
        ("Offres a analyser", groups["analyser"]),
        ("Offres en veille active", groups["veille"]),
        ("Offres en veille faible", groups["veille_faible"]),
        ("Offres ecartees", groups["ecarter"]),
        ("Offres non scorees", groups["non_scored"]),
    ]
    for title, section_jobs in sections:
        lines.extend([f"## {title}", ""])
        if not section_jobs:
            lines.extend(["Aucune offre.", ""])
            continue
        for job in section_jobs:
            lines.extend(_render_job(job))
    return "\n".join(lines).strip() + "\n"


def _render_job(job: JobPosting) -> list[str]:
    return [
        f"### {job.title} - {job.company}",
        "",
        f"- Localisation: {job.location or 'Non precisee'}",
        f"- Secteur: {classify_sector(job)}",
        f"- Lien: {job.url}",
        f"- Score: {job.fit_score if job.fit_score is not None else 'N/A'}",
        f"- Recommandation: {job.recommendation.value if job.recommendation else 'non_scoree'}",
        f"- Raisons du fit: {', '.join(job.fit_reasons) if job.fit_reasons else 'Aucune'}",
        f"- Points de vigilance: {', '.join(job.red_flags) if job.red_flags else 'Aucun'}",
        f"- Angle de candidature: {job.suggested_application_angle or 'A definir'}",
        "",
    ]


def _group_jobs_by_recommendation(jobs: list[JobPosting]) -> dict[str, list[JobPosting]]:
    groups = {
        Recommendation.POSTULER.value: [],
        Recommendation.ANALYSER.value: [],
        Recommendation.VEILLE.value: [],
        Recommendation.VEILLE_FAIBLE.value: [],
        Recommendation.ECARTER.value: [],
        "non_scored": [],
    }
    for job in jobs:
        if job.recommendation is None:
            groups["non_scored"].append(job)
            continue
        groups[job.recommendation.value].append(job)
    return groups


def render_source_checklist(items: list[SourceChecklistItem]) -> str:
    lines = ["# Source Access Checklist", ""]
    for item in items:
        lines.extend(
            [
                f"## {item.company} ({item.name})",
                "",
                f"- Type: {item.source_type}",
                f"- Active: {'oui' if item.enabled else 'non'}",
                f"- Methode d'acces: {item.access_method}",
                f"- Automatisable: {item.automatable}",
                f"- Priorite: {item.implementation_priority}",
                f"- Actions manuelles: {', '.join(item.manual_actions)}",
                f"- Risques / limites: {', '.join(item.risks)}",
                "",
            ]
        )
    return "\n".join(lines).strip() + "\n"


def render_source_expansion_checklist() -> str:
    actions = [
        "creer alertes LinkedIn larges",
        "creer alertes Welcome to the Jungle",
        "creer alertes Apec",
        "creer alertes eFinancialCareers",
        "recuperer les URLs careers des entreprises cibles",
        "identifier les ATS utilises",
        "remplir les slugs Lever / Greenhouse / Ashby / SmartRecruiters",
        "verifier les conditions d’utilisation avant scraping",
    ]
    lines = ["# Source Expansion Checklist", ""]
    for action in actions:
        lines.append(f"- [ ] {action}")
    lines.append("")
    return "\n".join(lines)
