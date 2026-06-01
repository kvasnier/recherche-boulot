from __future__ import annotations

from pathlib import Path

from sqlmodel import Session, select

from jobagent.models import JobPosting, SourceChecklistItem
from jobagent.reports.csv import render_csv
from jobagent.reports.html import render_html
from jobagent.reports.markdown import (
    render_markdown,
    render_source_checklist,
    render_source_expansion_checklist,
)


def generate_reports(session: Session, output_dir: Path) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    jobs = list(session.exec(select(JobPosting).order_by(JobPosting.fit_score.desc())))
    markdown_path = output_dir / "job_report.md"
    csv_path = output_dir / "job_report.csv"
    html_path = output_dir / "job_report.html"
    markdown_path.write_text(render_markdown(jobs), encoding="utf-8")
    csv_path.write_text(render_csv(jobs), encoding="utf-8")
    html_path.write_text(render_html(jobs), encoding="utf-8")
    return {"markdown": markdown_path, "csv": csv_path, "html": html_path}


def generate_source_checklist(items: list[SourceChecklistItem], output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "source_access_checklist.md"
    path.write_text(render_source_checklist(items), encoding="utf-8")
    return path


def generate_source_expansion_checklist(output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "source_expansion_checklist.md"
    path.write_text(render_source_expansion_checklist(), encoding="utf-8")
    return path
