"""MCP tool tests.

Flip ``TRANSPORT`` to switch client wiring:

- ``"memory"`` (default): in-process FastMCP client. Key from ``settings.test_socaity_api_key``.
- ``"http"``: client sends the key as Bearer to a live ``/mcp`` mount.

OAuth browser login is not covered here; exercise that manually with Claude Code.
"""
from __future__ import annotations

import os
import threading
import time

# Disable OAuth for tests. Hosted OAuth is verified manually.
os.environ["SUPABASE_PROJECT_URL"] = ""
os.environ["SOCAITY_MCP_BASE_URL"] = ""
os.environ.setdefault("SOCAITY_BACKEND_URL", "http://127.0.0.1:8000")

import httpx
import pytest
import uvicorn
from fastmcp import Client
from fastmcp.exceptions import ToolError

from socaity_mcp.auth import SocaityApiKeyVerifier
from socaity_mcp.server import create_server, http_app
from socaity_mcp.settings import settings

TRANSPORT = "memory"  # "http" to exercise Bearer against a live mount
HTTP_PORT = 8765
SDXL_SERVICE = "bytedance-sdxl-lightning-4step"

EXPECTED_TOOLS = {
    "search_services",
    "get_service",
    "search_models",
    "list_categories",
    "run_service",
    "estimate_price",
    "list_jobs",
    "get_job",
    "cancel_job",
    "list_projects",
    "get_project",
    "upsert_project",
    "add_to_project",
    "list_files",
    "get_file",
    "get_storage_usage",
    "update_file",
    "delete_file",
}


def _backend_ok() -> bool:
    try:
        return httpx.get(f"{settings.backend_url.rstrip('/')}/v1/catalog/categories", timeout=5.0).status_code < 500
    except httpx.HTTPError:
        return False


needs_backend = pytest.mark.skipif(not _backend_ok(), reason=f"No backend at {settings.backend_url}")
needs_key = pytest.mark.skipif(not settings.test_socaity_api_key, reason="Set TEST_SOCAITY_API_KEY for credential-backed tests")


@pytest.fixture
async def client():
    if not settings.test_socaity_api_key:
        pytest.skip("Set TEST_SOCAITY_API_KEY for credential-backed tests")

    if TRANSPORT == "memory":
        async with Client(create_server(require_auth=False)) as connected:
            yield connected
        return

    server = uvicorn.Server(uvicorn.Config(http_app(), host="127.0.0.1", port=HTTP_PORT, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    if not server.started:
        pytest.fail("HTTP MCP server did not start")
    try:
        async with Client(f"http://127.0.0.1:{HTTP_PORT}/mcp", auth=settings.test_socaity_api_key) as connected:
            yield connected
    finally:
        server.should_exit = True
        thread.join(timeout=15)


@needs_backend
@needs_key
async def test_server_exposes_the_full_tool_set(client):
    assert {tool.name for tool in await client.list_tools()} == EXPECTED_TOOLS


@needs_backend
@needs_key
async def test_list_categories(client):
    categories = (await client.call_tool("list_categories")).data
    assert categories
    assert all(category["name"] for category in categories)


@needs_backend
@needs_key
async def test_search_services(client):
    result = (await client.call_tool("search_services", {"query": "image", "limit": 5})).data
    assert isinstance(result, list)
    assert len(result) <= 5
    assert {"id", "name"} <= set(result[0])


@needs_backend
@needs_key
async def test_search_pages_with_next_offset(client):
    first = (await client.call_tool("search_services", {"limit": 2})).data
    assert len(first) == 2
    second = (await client.call_tool("search_services", {"limit": 2, "offset": 2})).data
    assert {item["id"] for item in first}.isdisjoint({item["id"] for item in second})


@needs_backend
@needs_key
async def test_get_service_returns_callable_parameters(client):
    detail = (await client.call_tool("get_service", {"identifier": SDXL_SERVICE})).data
    assert detail is not None
    deployments = detail.get("deployments") or []
    assert deployments
    contract = deployments[0].get("contract") or {}
    endpoints = contract.get("endpoints") or []
    assert endpoints
    assert any(parameter.get("name") == "prompt" for endpoint in endpoints for parameter in endpoint.get("parameters") or [])


@needs_backend
@needs_key
async def test_get_unknown_service_reports_not_found(client):
    detail = (await client.call_tool("get_service", {"identifier": "does-not-exist-42"})).data
    assert detail is None


@needs_backend
@needs_key
async def test_list_jobs(client):
    result = (await client.call_tool("list_jobs", {"limit": 3})).data
    assert result["limit"] == 3
    assert isinstance(result["items"], list)


@needs_backend
@needs_key
async def test_list_projects(client):
    result = (await client.call_tool("list_projects", {"limit": 3})).data
    assert isinstance(result["items"], list)


@needs_backend
@needs_key
async def test_list_files(client):
    result = (await client.call_tool("list_files", {"limit": 3})).data
    assert isinstance(result["items"], list)


@needs_backend
@needs_key
async def test_estimate_price_before_running(client):
    estimate = (
        await client.call_tool(
            "estimate_price",
            {"service": SDXL_SERVICE, "params": {"prompt": "a cute robot dog"}},
        )
    ).data
    assert estimate["estimated_price_eur"] is not None
    assert estimate["estimated_inference_time_s"] is not None


@needs_backend
@needs_key
async def test_run_service_returns_urls_instead_of_bytes(client):
    result = (
        await client.call_tool(
            "run_service",
            {"service": SDXL_SERVICE, "params": {"prompt": "a cute robot dog"}},
        )
    ).data
    assert result["status"] == "finished"
    assert result["files"]
    assert all(url.startswith("http") for url in result["files"])
    job = (await client.call_tool("get_job", {"job_id": result["job_id"]})).data
    assert job["id"] == result["job_id"]


@needs_backend
@needs_key
async def test_run_service_rejects_an_unknown_endpoint(client):
    with pytest.raises(ToolError, match="not found"):
        await client.call_tool("run_service", {"service": SDXL_SERVICE, "endpoint": "/nope"})


async def test_verifier_ignores_tokens_that_are_not_socaity_keys():
    assert await SocaityApiKeyVerifier(backend_url=settings.backend_url).verify_token("not-a-socaity-key") is None


@needs_backend
async def test_verifier_rejects_an_unknown_key():
    assert await SocaityApiKeyVerifier(backend_url=settings.backend_url).verify_token("sk_this_key_does_not_exist") is None


@needs_backend
@needs_key
async def test_verifier_accepts_a_valid_key():
    token = await SocaityApiKeyVerifier(backend_url=settings.backend_url).verify_token(settings.test_socaity_api_key)
    assert token is not None
    assert token.client_id
