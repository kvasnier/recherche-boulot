from __future__ import annotations

import shutil
from pathlib import Path

import typer
from sqlmodel import select

from jobagent.config import CONFIG_DIR, ROOT_DIR, SourceConfig, load_profile, load_settings, load_sources
from jobagent.db import init_db, session_scope, upsert_job
from jobagent.discovery import write_generated_sources, discover_sources
from jobagent.fetchers import FETCHER_REGISTRY
from jobagent.ingest import ingest_url_as_raw_job
from jobagent.models import JobPosting, SourceChecklistItem
from jobagent.pipeline.deduplicate import deduplicate_jobs
from jobagent.pipeline.normalize import normalize_raw_job
from jobagent.pipeline.prefilter import apply_prefilter, evaluate_job
from jobagent.pipeline.report import (
    generate_reports,
    generate_source_checklist,
    generate_source_expansion_checklist,
)
from jobagent.pipeline.score import ScoreMode, score_job

app = typer.Typer(help="Local job search automation for senior AI leadership roles.")


@app.command()
def init() -> None:
    """Initialise la base et les repertoires de travail."""
    init_db()
    (ROOT_DIR / "reports").mkdir(exist_ok=True)
    (ROOT_DIR / "imports" / "linkedin").mkdir(parents=True, exist_ok=True)
    env_path = ROOT_DIR / ".env"
    if not env_path.exists():
        shutil.copy(ROOT_DIR / ".env.example", env_path)
    typer.echo("Initialisation terminee.")


@app.command()
def fetch() -> None:
    """Recupere et stocke les offres depuis les sources configurees."""
    settings = load_settings()
    profile = load_profile()
    source_configs = load_sources().sources
    fetched_jobs: list[JobPosting] = []
    skipped_jobs = 0
    for source in source_configs:
        if not source.enabled:
            continue
        fetcher_cls = FETCHER_REGISTRY.get(source.type)
        if fetcher_cls is None:
            typer.echo(f"Fetcher inconnu pour {source.name}: {source.type}")
            continue
        try:
            raw_jobs = fetcher_cls(source, settings).fetch()
        except Exception as exc:  # pragma: no cover - network dependent
            typer.echo(f"Echec source {source.name}: {exc}")
            continue
        imported_jobs, source_skipped = _process_raw_jobs(raw_jobs, profile)
        fetched_jobs.extend(imported_jobs)
        skipped_jobs += source_skipped
    deduped = deduplicate_jobs(fetched_jobs)
    with session_scope() as session:
        for job in deduped:
            upsert_job(session, job)
    typer.echo(f"{len(deduped)} offres importees. {skipped_jobs} offres exclues avant insertion.")


@app.command()
def score(
    limit: int | None = typer.Option(
        None,
        min=1,
        help="Nombre max d'offres a scorer. Par defaut, score toutes les offres non scorees.",
    ),
    mode: ScoreMode = typer.Option(
        "auto",
        help="Mode de scoring: auto (OpenAI puis local), openai, ou local.",
    ),
) -> None:
    """Score les offres non scorees avec OpenAI ou un fallback local."""
    profile = load_profile()
    with session_scope() as session:
        statement = (
            select(JobPosting)
            .where(JobPosting.fit_score.is_(None))
            .where(JobPosting.status != "rejected")
        )
        if limit is not None:
            statement = statement.limit(limit)
        jobs = list(session.exec(statement))
        if not jobs:
            typer.echo("Aucune offre a scorer.")
            return
        scored_count = 0
        for job in jobs:
            try:
                scored = score_job(job, profile, mode=mode)
            except Exception as exc:
                typer.echo(f"Echec scoring {job.url}: {exc}")
                continue
            session.add(scored)
            scored_count += 1
        session.commit()
    typer.echo(f"{scored_count} offres scorees sur {len(jobs)}.")


@app.command()
def report() -> None:
    """Genere les rapports Markdown, CSV et HTML."""
    with session_scope() as session:
        paths = generate_reports(session, ROOT_DIR / "reports")
    typer.echo(f"Rapports generes: {', '.join(str(path) for path in paths.values())}")


@app.command()
def run() -> None:
    """Execute fetch + score + report."""
    fetch()
    score(mode="auto")
    report()


@app.command()
def reset() -> None:
    """Supprime les artefacts locaux regenerables et reinitialise la base."""
    removed_paths: list[Path] = []
    for path in [
        ROOT_DIR / "jobagent.db",
        ROOT_DIR / "reports" / "job_report.md",
        ROOT_DIR / "reports" / "job_report.csv",
        ROOT_DIR / "reports" / "job_report.html",
    ]:
        if path.exists():
            path.unlink()
            removed_paths.append(path)
    init_db()
    typer.echo(
        "Reset termine. Elements supprimes: "
        + (", ".join(str(path) for path in removed_paths) if removed_paths else "aucun")
    )


@app.command("sources-check")
def sources_check() -> None:
    """Genere une checklist d'acces et d'actions manuelles par source."""
    items = [_build_checklist_item(source) for source in load_sources().sources]
    path = generate_source_checklist(items, ROOT_DIR / "reports")
    typer.echo(f"Checklist generee: {path}")


@app.command("discover-ats")
def discover_ats() -> None:
    """Detecte les ATS probables a partir des domains ou URLs careers et genere `sources.generated.yml`."""
    settings = load_settings()
    discovered = discover_sources(load_sources().sources, settings)
    path = write_generated_sources(discovered)
    typer.echo(f"Configuration generee: {path}")


@app.command("ingest-url")
def ingest_url(url: str, score_now: bool = typer.Option(True, help="Scorer immediatement l'offre ingeree.")) -> None:
    """Ingere une fiche d'offre individuelle et la stocke en base."""
    settings = load_settings()
    profile = load_profile()
    raw_job = ingest_url_as_raw_job(url, settings)
    jobs, skipped_jobs = _process_raw_jobs([raw_job], profile)
    if skipped_jobs:
        typer.echo("Offre exclue avant insertion.")
        return
    if not jobs:
        typer.echo("Aucune offre ingeree.")
        return
    job = jobs[0]
    if score_now and job.status != "rejected":
        job = score_job(job, profile, mode="auto")
    with session_scope() as session:
        stored = upsert_job(session, job)
    typer.echo(
        f"Offre ingeree: {stored.title} ({stored.company}) - "
        f"{stored.recommendation.value if stored.recommendation else 'non_scoree'}"
    )


@app.command("source-expansion-checklist")
def source_expansion_checklist() -> None:
    """Genere une checklist dediee a l'elargissement des sources et alertes."""
    path = generate_source_expansion_checklist(ROOT_DIR / "reports")
    typer.echo(f"Checklist generee: {path}")


def _build_checklist_item(source) -> SourceChecklistItem:
    if "cloudflare-blocked" in source.tags:
        return SourceChecklistItem(
            name=source.name,
            source_type=source.type,
            company=source.company,
            enabled=source.enabled,
            access_method="Page publique mais protection anti-bot / Cloudflare sur le site cible, y compris sur les fiches jobs ou sitemaps",
            automatable="non",
            manual_actions=[
                "Passer par les alertes ou URLs filtrees manuelles",
                "Verifier les conditions d'utilisation avant tout scraping",
                "Fournir un export HTML ou une liste d'URLs publiques si besoin",
            ],
            risks=["Blocage serveur cote site", "Aucun contournement anti-bot autorise"],
            implementation_priority="moyenne",
        )
    if source.type == "thales_sitemap":
        return SourceChecklistItem(
            name=source.name,
            source_type=source.type,
            company=source.company,
            enabled=source.enabled,
            access_method="Sitemaps publics Thales, puis lecture des fiches jobs publiques",
            automatable="oui",
            manual_actions=[
                "Verifier que le sitemap index repond encore",
                "Verifier que les fiches jobs restent exposees en JSON-LD",
            ],
            risks=["Changement de structure sitemap", "Variation du JSON-LD des fiches jobs"],
            implementation_priority="haute",
        )
    if source.type == "mbda_careers":
        return SourceChecklistItem(
            name=source.name,
            source_type=source.type,
            company=source.company,
            enabled=source.enabled,
            access_method="Pages publiques MBDA cote serveur avec pagination et fiches detail",
            automatable="oui",
            manual_actions=[
                "Verifier que la pagination careers reste stable",
                "Verifier que les fiches conservent les attributs data-mt-job-*",
            ],
            risks=["Changement de pagination HTML", "Changement des attributs de metadonnees de fiches"],
            implementation_priority="haute",
        )
    if source.type == "linkedin_email":
        return SourceChecklistItem(
            name=source.name,
            source_type=source.type,
            company=source.company,
            enabled=source.enabled,
            access_method="Parser des alertes exportees .eml/.html depuis Gmail ou un dossier local",
            automatable="partiellement",
            manual_actions=[
                "Creer des alertes LinkedIn avec requetes larges",
                "Activer les emails LinkedIn",
                "Exporter les emails dans le dossier d'import",
            ],
            risks=["Pas de scraping direct LinkedIn", "Qualite dependante des emails recus"],
            implementation_priority="haute",
        )
    if source.type == "generic_html":
        return SourceChecklistItem(
            name=source.name,
            source_type=source.type,
            company=source.company,
            enabled=source.enabled,
            access_method="Scraping leger de pages publiques avec selecteurs CSS configures",
            automatable="partiellement",
            manual_actions=[
                "Verifier les conditions d'utilisation",
                "Completer les URLs de recherche",
                "Renseigner les selecteurs CSS",
            ],
            risks=["Structure HTML changeante", "Aucun contournement anti-bot autorise"],
            implementation_priority="moyenne",
        )
    if source.type in {"lever", "greenhouse", "ashby", "smartrecruiters", "teamtailor", "recruitee"}:
        return SourceChecklistItem(
            name=source.name,
            source_type=source.type,
            company=source.company,
            enabled=source.enabled,
            access_method="Endpoint public de job board",
            automatable="oui",
            manual_actions=[
                "Verifier le slug ou board token",
                "Tester le endpoint public",
                "Completer la configuration dans sources.yml",
            ],
            risks=["Le provider peut changer", "Certaines entreprises desactivent les endpoints publics"],
            implementation_priority="haute",
        )
    return SourceChecklistItem(
        name=source.name,
        source_type=source.type,
        company=source.company,
        enabled=source.enabled,
        access_method="A definir",
        automatable="non",
        manual_actions=["Documenter la source"],
        risks=["Source non qualifiee"],
        implementation_priority="basse",
    )


def _process_raw_jobs(raw_jobs, profile) -> tuple[list[JobPosting], int]:
    fetched_jobs: list[JobPosting] = []
    skipped_jobs = 0
    for raw_job in raw_jobs:
        normalized = normalize_raw_job(raw_job)
        decision = evaluate_job(normalized, profile)
        if decision.excluded:
            skipped_jobs += 1
            continue
        fetched_jobs.append(apply_prefilter(normalized, profile))
    return fetched_jobs, skipped_jobs


if __name__ == "__main__":
    app()
