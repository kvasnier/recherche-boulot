from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime

from sqlmodel import Session, SQLModel, create_engine, select

from jobagent.config import load_settings
from jobagent.models import JobPosting


settings = load_settings()
engine = create_engine(settings.db_url, echo=False)


def init_db() -> None:
    SQLModel.metadata.create_all(engine)


@contextmanager
def session_scope() -> Session:
    with Session(engine) as session:
        yield session


def get_job_by_url(session: Session, url: str) -> JobPosting | None:
    statement = select(JobPosting).where(JobPosting.url == url)
    return session.exec(statement).first()


def upsert_job(session: Session, job: JobPosting) -> JobPosting:
    existing = get_job_by_url(session, job.url)
    now = datetime.utcnow()
    if existing:
        existing.title = job.title
        existing.company = job.company
        existing.location = job.location
        existing.remote_policy = job.remote_policy
        existing.employment_type = job.employment_type
        existing.description_raw = job.description_raw
        existing.description_clean = job.description_clean
        existing.date_posted = job.date_posted
        existing.content_hash = job.content_hash
        existing.date_seen_last = now
        session.add(existing)
        session.commit()
        session.refresh(existing)
        return existing
    job.date_seen_first = now
    job.date_seen_last = now
    session.add(job)
    session.commit()
    session.refresh(job)
    return job
