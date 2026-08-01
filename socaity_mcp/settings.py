"""Environment configuration of the MCP server."""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from typing import Optional

from socaity_cli.credentials import DEFAULT_BACKEND_URL

logger = logging.getLogger(__name__)

# Test-stage defaults for the OAuth flow. Prod deployments override both via env;
# an empty string disables OAuth entirely.
TEST_SUPABASE_PROJECT_URL = "https://stxwblirjuezqveugcjx.supabase.co"
TEST_MCP_BASE_URL = "https://testsocaitymcp341619d7-test-socaity-mcp.functions.fnc.fr-par.scw.cloud"

_DEBUG_AUTH_WARNING = (
    "Running MCP with local debug auth (TEST_SOCAITY_API_KEY is set). Remove the variable for production."
)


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
        test_socaity_api_key: Debug-only credential for stdio and in-memory runs.
            Never set on production deployments.
        token_cache_ttl_s: How long a verified API key stays trusted before the
            server revalidates it against the backend.
        list_page_size: Page size for MCP list operations (tools, resources).
        job_poll_interval_s: Delay between progress samples of a running job.
        job_timeout_s: Hard limit for a single ``run_service`` call.
        supabase_project_url: Supabase project acting as the OAuth authorization
            server. Defaults to the test project; set explicitly on prod.
            OAuth stays disabled when set to an empty string.
        public_base_url: Public URL of this server, required for the OAuth
            protected-resource metadata behind a proxy or serverless host.
            Defaults to the test container; set explicitly on prod.
        supabase_jwt_algorithm: Signing algorithm of the Supabase project (ES256
            or RS256); must match the dashboard's JWT key configuration.
        agent_key_cache_ttl_s: How long an exchanged ``tk_`` key is reused for an
            OAuth subject before a fresh one is minted.
    """

    backend_url: str
    test_socaity_api_key: Optional[str]
    token_cache_ttl_s: float
    list_page_size: int
    job_poll_interval_s: float
    job_timeout_s: float
    supabase_project_url: Optional[str]
    public_base_url: Optional[str]
    supabase_jwt_algorithm: str
    agent_key_cache_ttl_s: float

    @property
    def oauth_enabled(self) -> bool:
        return bool(self.supabase_project_url and self.public_base_url)

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            backend_url=os.getenv("SOCAITY_BACKEND_URL", DEFAULT_BACKEND_URL),
            test_socaity_api_key=os.getenv("TEST_SOCAITY_API_KEY") or None,
            token_cache_ttl_s=_float_env("SOCAITY_MCP_TOKEN_CACHE_TTL_S", 300.0),
            list_page_size=_int_env("SOCAITY_MCP_LIST_PAGE_SIZE", 50),
            job_poll_interval_s=_float_env("SOCAITY_MCP_JOB_POLL_INTERVAL_S", 1.0),
            job_timeout_s=_float_env("SOCAITY_MCP_JOB_TIMEOUT_S", 1800.0),
            supabase_project_url=os.getenv("SUPABASE_PROJECT_URL", TEST_SUPABASE_PROJECT_URL).rstrip("/") or None,
            public_base_url=os.getenv("SOCAITY_MCP_BASE_URL", TEST_MCP_BASE_URL).rstrip("/") or None,
            supabase_jwt_algorithm=os.getenv("SUPABASE_JWT_ALGORITHM", "ES256"),
            agent_key_cache_ttl_s=_float_env("SOCAITY_MCP_AGENT_KEY_TTL_S", 86400.0),
        )


settings = Settings.from_env()
if settings.test_socaity_api_key:
    logger.warning(_DEBUG_AUTH_WARNING)
