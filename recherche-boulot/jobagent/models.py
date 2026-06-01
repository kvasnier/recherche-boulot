from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import Column
from sqlalchemy.dialects.sqlite import JSON
from sqlmodel import Field as SQLField
from sqlmodel import SQLModel


class JobStatus(str, Enum):
    NEW = "new"
    SCORED = "scored"
    ARCHIVED = "archived"
    APPLIED = "applied"
    REJECTED = "rejected"


class Recommendation(str, Enum):
    POSTULER = "postuler"
    ANALYSER = "analyser"
    VEILLE = "veille"
    VEILLE_FAIBLE = "veille_faible"
    ECARTER = "ecarter"


class ScoreBreakdown(BaseModel):
    ai_strategy_transformation: int = Field(ge=0, le=25)
    leadership_management: int = Field(ge=0, le=20)
    technical_ai_credibility: int = Field(ge=0, le=20)
    operational_deployment_scale: int = Field(ge=0, le=15)
    complex_environment: int = Field(ge=0, le=10)
    senior_exposure: int = Field(ge=0, le=10)
    personal_trajectory_fit: int = Field(ge=0, le=10)


class ScoringResult(BaseModel):
    fit_score: int = Field(ge=0, le=100)
    recommendation: Recommendation
    category: str
    fit_reasons: list[str]
    red_flags: list[str]
    missing_information: list[str]
    suggested_application_angle: str
    score_breakdown: ScoreBreakdown


class JobPosting(SQLModel, table=True):
    id: int | None = SQLField(default=None, primary_key=True)
    source: str
    source_type: str
    company: str
    title: str
    location: str | None = None
    remote_policy: str | None = None
    employment_type: str | None = None
    url: str = SQLField(unique=True, index=True)
    description_raw: str = ""
    description_clean: str = ""
    date_posted: datetime | None = None
    date_seen_first: datetime = SQLField(default_factory=datetime.utcnow)
    date_seen_last: datetime = SQLField(default_factory=datetime.utcnow)
    content_hash: str = SQLField(index=True)
    status: JobStatus = SQLField(default=JobStatus.NEW)
    fit_score: int | None = None
    recommendation: Recommendation | None = None
    category: str | None = None
    fit_reasons: list[str] = SQLField(default_factory=list, sa_column=Column(JSON))
    red_flags: list[str] = SQLField(default_factory=list, sa_column=Column(JSON))
    missing_information: list[str] = SQLField(default_factory=list, sa_column=Column(JSON))
    suggested_application_angle: str | None = None
    score_breakdown: dict[str, Any] = SQLField(default_factory=dict, sa_column=Column(JSON))
    scoring_model: str | None = None
    scoring_date: datetime | None = None


class RawJob(BaseModel):
    source: str
    source_type: str
    company: str
    title: str
    location: str | None = None
    remote_policy: str | None = None
    employment_type: str | None = None
    url: str
    description_raw: str = ""
    date_posted: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class SourceChecklistItem(BaseModel):
    name: str
    source_type: str
    company: str
    enabled: bool
    access_method: str
    automatable: str
    manual_actions: list[str]
    risks: list[str]
    implementation_priority: str
