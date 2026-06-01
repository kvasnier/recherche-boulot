from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field


ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT_DIR / "config"


class AppSettings(BaseModel):
    db_url: str = "sqlite:///jobagent.db"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4.1-mini"
    http_timeout: int = 20
    user_agent: str = "job-search-agent/0.1 (+local research automation)"
    email_import_dir: str = "./imports/linkedin"


class SourceConfig(BaseModel):
    name: str
    type: str
    company: str
    enabled: bool = True
    company_slug: str | None = None
    board_token: str | None = None
    company_identifier: str | None = None
    search_urls: list[str] = Field(default_factory=list)
    career_urls: list[str] = Field(default_factory=list)
    domains: list[str] = Field(default_factory=list)
    selectors: dict[str, str] = Field(default_factory=dict)
    import_dir: str | None = None
    ats_hint: str | None = None
    query_families: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class SourcesFile(BaseModel):
    sources: list[SourceConfig]
    query_families: list[str] = Field(default_factory=list)


class ProfileConfig(BaseModel):
    profile: dict[str, Any]
    positive_keywords: list[str]
    negative_keywords: list[str]
    job_families: list[str]


def load_settings() -> AppSettings:
    load_dotenv(ROOT_DIR / ".env")
    from os import getenv

    return AppSettings(
        db_url=getenv("JOBAGENT_DB_URL", "sqlite:///jobagent.db"),
        openai_api_key=getenv("OPENAI_API_KEY"),
        openai_model=getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        http_timeout=int(getenv("JOBAGENT_HTTP_TIMEOUT", "20")),
        user_agent=getenv(
            "JOBAGENT_USER_AGENT",
            "job-search-agent/0.1 (+local research automation)",
        ),
        email_import_dir=getenv("JOBAGENT_EMAIL_IMPORT_DIR", "./imports/linkedin"),
    )


def load_sources(path: Path | None = None) -> SourcesFile:
    source_path = path or CONFIG_DIR / "sources.yml"
    return SourcesFile.model_validate(yaml.safe_load(source_path.read_text()))


def load_profile(path: Path | None = None) -> ProfileConfig:
    profile_path = path or CONFIG_DIR / "profile.yml"
    return ProfileConfig.model_validate(yaml.safe_load(profile_path.read_text()))


def load_scoring_schema(path: Path | None = None) -> dict[str, Any]:
    schema_path = path or CONFIG_DIR / "scoring_schema.json"
    return json.loads(schema_path.read_text())
