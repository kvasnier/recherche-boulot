from __future__ import annotations

from abc import ABC, abstractmethod

import httpx

from jobagent.config import AppSettings, SourceConfig
from jobagent.models import RawJob


class BaseFetcher(ABC):
    def __init__(self, source: SourceConfig, settings: AppSettings):
        self.source = source
        self.settings = settings
        self.client = httpx.Client(
            timeout=settings.http_timeout,
            headers={"User-Agent": settings.user_agent},
            follow_redirects=True,
        )

    @abstractmethod
    def fetch(self) -> list[RawJob]:
        raise NotImplementedError
