"""Environment configuration of the MCP server."""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

from socaity_cli.credentials import DEFAULT_BACKEND_URL, get_api_key


def _float_env(name: str, default: float) -> float:
    raw = os.getenv(name)
    return float(raw) if raw else default


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    return int(raw) if raw else default


@dataclass(frozen=True)
class Settings:
    """Server configuration, read once at startup.

    Attributes:
        backend_url: Base URL of the socaity backend the server talks to.
        local_api_key: Credential used when the transport carries none (stdio on a
            developer machine). Never used to serve an authenticated HTTP caller.
        token_cache_ttl_s: How long a verified API key stays trusted before the
            server revalidates it against the backend.
        list_page_size: Page size for MCP list operations (tools, resources).
        job_poll_interval_s: Delay between progress samples of a running job.
        job_timeout_s: Hard limit for a single ``run_service`` call.
    """

    backend_url: str
    local_api_key: Optional[str]
    token_cache_ttl_s: float
    list_page_size: int
    job_poll_interval_s: float
    job_timeout_s: float

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            backend_url=os.getenv("SOCAITY_BACKEND_URL", DEFAULT_BACKEND_URL),
            local_api_key=get_api_key(),
            token_cache_ttl_s=_float_env("SOCAITY_MCP_TOKEN_CACHE_TTL_S", 300.0),
            list_page_size=_int_env("SOCAITY_MCP_LIST_PAGE_SIZE", 50),
            job_poll_interval_s=_float_env("SOCAITY_MCP_JOB_POLL_INTERVAL_S", 1.0),
            job_timeout_s=_float_env("SOCAITY_MCP_JOB_TIMEOUT_S", 1800.0),
        )


settings = Settings.from_env()
