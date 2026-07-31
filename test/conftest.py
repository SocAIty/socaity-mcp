"""Test setup.

The environment is prepared before ``socaity_mcp`` is imported anywhere, because
``Settings`` reads it once at import time. Credentials are taken only from
``SOCAITY_TEST_API_KEY``: the config directory is redirected to a temporary path so a
developer's real login can never leak into a test run against a local backend.
"""
import os
import tempfile

os.environ.setdefault("SOCAITY_BACKEND_URL", "http://127.0.0.1:8000")
_ISOLATED_HOME = tempfile.mkdtemp(prefix="socaity-mcp-test-")
# Both credential locations the CLI reads: the XDG config file and the legacy
# ``~/.apipod/token``, whose path is resolved from the home directory at import time.
os.environ["XDG_CONFIG_HOME"] = _ISOLATED_HOME
os.environ["USERPROFILE"] = _ISOLATED_HOME
os.environ["HOME"] = _ISOLATED_HOME
os.environ["SOCAITY_API_KEY"] = os.environ.get("SOCAITY_TEST_API_KEY", "")

import httpx
import pytest
from fastmcp import Client

from socaity_mcp.server import local_server
from socaity_mcp.settings import settings

TEST_API_KEY = os.environ["SOCAITY_API_KEY"]
SDXL_SERVICE = "bytedance-sdxl-lightning-4step"


def _backend_reachable() -> bool:
    try:
        return httpx.get(f"{settings.backend_url.rstrip('/')}/v1/catalog/categories", timeout=5.0).status_code < 500
    except httpx.HTTPError:
        return False


requires_backend = pytest.mark.skipif(
    not _backend_reachable(),
    reason=f"No socaity backend at {settings.backend_url}. Start it or set SOCAITY_BACKEND_URL.",
)

requires_credentials = pytest.mark.skipif(
    not TEST_API_KEY,
    reason="Set SOCAITY_TEST_API_KEY to a key valid for the target backend.",
)


@pytest.fixture
async def client():
    """In-memory MCP client: no HTTP, no transport auth, the real tool implementations."""
    async with Client(local_server()) as connected:
        yield connected
