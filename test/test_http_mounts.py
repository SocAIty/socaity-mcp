"""The HTTP surface: /public/mcp is open, /mcp demands a verified socaity key.

Served by a real uvicorn instance on a loopback port. An ASGI transport would be
cheaper, but the streamable-HTTP mounts own a task group that must be started and
stopped by the same task, which only a real server run guarantees.
"""
import socket
import threading
import time

import httpx
import pytest
import uvicorn
from conftest import TEST_API_KEY, requires_backend, requires_credentials

from socaity_mcp.server import http_app

INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "test", "version": "0"},
    },
}
HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@pytest.fixture(scope="module")
def base_url():
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(http_app(), host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    assert server.started, "MCP HTTP server did not start"
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=15)


@pytest.fixture
async def http(base_url):
    async with httpx.AsyncClient(base_url=base_url, timeout=20.0) as client:
        yield client


async def test_public_mount_serves_anonymous_callers(http):
    response = await http.post("/public/mcp", json=INITIALIZE, headers=HEADERS)
    assert response.status_code == 200
    assert response.headers.get("mcp-session-id")


async def test_private_mount_rejects_a_missing_credential(http):
    response = await http.post("/mcp", json=INITIALIZE, headers=HEADERS)
    assert response.status_code == 401


async def test_private_mount_rejects_a_token_that_is_not_a_socaity_key(http):
    response = await http.post(
        "/mcp",
        json=INITIALIZE,
        headers={**HEADERS, "Authorization": "Bearer not-a-socaity-key"},
    )
    assert response.status_code == 401


@requires_backend
@requires_credentials
async def test_private_mount_accepts_a_verified_key(http):
    response = await http.post(
        "/mcp",
        json=INITIALIZE,
        headers={**HEADERS, "Authorization": f"Bearer {TEST_API_KEY}"},
    )
    assert response.status_code == 200
    assert response.headers.get("mcp-session-id")
