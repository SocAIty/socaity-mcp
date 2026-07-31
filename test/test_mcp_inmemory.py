"""In-memory MCP client tests: public tools first, then the ones that need a credential."""
import pytest
from conftest import SDXL_SERVICE, TEST_API_KEY, requires_backend, requires_credentials
from fastmcp.exceptions import ToolError

from socaity_mcp.auth import SocaityApiKeyVerifier
from socaity_mcp.settings import settings

EXPECTED_TOOLS = {
    "search_services",
    "describe_service",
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
    "keep_file",
}


async def test_server_exposes_the_full_tool_set(client):
    names = {tool.name for tool in await client.list_tools()}
    assert names == EXPECTED_TOOLS


async def test_playbook_is_available_as_a_resource(client):
    resources = await client.list_resources()
    assert "socaity://playbook" in {str(resource.uri) for resource in resources}

    content = await client.read_resource("socaity://playbook")
    assert "run_service" in content[0].text


# --- public catalog: no credential required -------------------------------------


@requires_backend
async def test_list_categories_without_credentials(client):
    categories = (await client.call_tool("list_categories")).data
    assert categories
    assert all(category["name"] for category in categories)


@requires_backend
async def test_search_services_without_credentials(client):
    result = (await client.call_tool("search_services", {"query": "image", "limit": 5})).data
    assert result["items"]
    assert result["count"] <= 5
    assert {"id", "name", "description"} <= set(result["items"][0])


@requires_backend
async def test_search_pages_with_next_offset(client):
    first = (await client.call_tool("search_services", {"limit": 2})).data
    assert first["next_offset"] == 2

    second = (await client.call_tool("search_services", {"limit": 2, "offset": 2})).data
    assert {item["id"] for item in first["items"]}.isdisjoint({item["id"] for item in second["items"]})


@requires_backend
async def test_describe_service_returns_callable_parameters(client):
    detail = (await client.call_tool("describe_service", {"identifier": SDXL_SERVICE})).data
    assert detail["found"] is True
    assert detail["endpoints"], "service should expose at least one endpoint"
    assert any(parameter["name"] == "prompt" for parameter in detail["endpoints"][0]["parameters"])


@requires_backend
async def test_describe_unknown_service_reports_not_found(client):
    detail = (await client.call_tool("describe_service", {"identifier": "does-not-exist-42"})).data
    assert detail["found"] is False


# --- credentials -----------------------------------------------------------------


@pytest.mark.skipif(bool(TEST_API_KEY), reason="Only meaningful without a credential.")
async def test_private_tools_refuse_to_run_anonymously(client):
    with pytest.raises(ToolError, match="credentials"):
        await client.call_tool("list_jobs", {"limit": 1})


@requires_backend
@requires_credentials
async def test_list_jobs_with_credentials(client):
    result = (await client.call_tool("list_jobs", {"limit": 3})).data
    assert result["limit"] == 3
    assert isinstance(result["items"], list)


@requires_backend
@requires_credentials
async def test_list_projects_with_credentials(client):
    result = (await client.call_tool("list_projects", {"limit": 3})).data
    assert isinstance(result["items"], list)


@requires_backend
@requires_credentials
async def test_list_files_with_credentials(client):
    result = (await client.call_tool("list_files", {"limit": 3})).data
    assert isinstance(result["items"], list)


# --- execution -------------------------------------------------------------------


@requires_backend
@requires_credentials
async def test_estimate_price_before_running(client):
    estimate = (
        await client.call_tool(
            "estimate_price",
            {"service": SDXL_SERVICE, "params": {"prompt": "a cute robot dog"}},
        )
    ).data
    assert estimate["estimated_price_eur"] is not None
    assert estimate["estimated_inference_time_s"] is not None


@requires_backend
@requires_credentials
async def test_run_service_returns_urls_instead_of_bytes(client):
    result = (
        await client.call_tool(
            "run_service",
            {"service": SDXL_SERVICE, "params": {"prompt": "a cute robot dog"}},
        )
    ).data
    assert result["status"] == "finished"
    assert result["files"], "expected at least one result URL"
    assert all(url.startswith("http") for url in result["files"])

    job = (await client.call_tool("get_job", {"job_id": result["job_id"]})).data
    assert job["id"] == result["job_id"]


@requires_backend
@requires_credentials
async def test_run_service_rejects_an_unknown_endpoint(client):
    with pytest.raises(ToolError, match="not found"):
        await client.call_tool("run_service", {"service": SDXL_SERVICE, "endpoint": "/nope"})


# --- token verification (what the HTTP mount enforces) ---------------------------


async def test_verifier_ignores_tokens_that_are_not_socaity_keys():
    verifier = SocaityApiKeyVerifier(backend_url=settings.backend_url)
    assert await verifier.verify_token("not-a-socaity-key") is None


@requires_backend
async def test_verifier_rejects_an_unknown_key():
    verifier = SocaityApiKeyVerifier(backend_url=settings.backend_url)
    assert await verifier.verify_token("sk_this_key_does_not_exist") is None


@requires_backend
@requires_credentials
async def test_verifier_accepts_a_valid_key():
    verifier = SocaityApiKeyVerifier(backend_url=settings.backend_url)
    token = await verifier.verify_token(TEST_API_KEY)
    assert token is not None
    assert token.client_id
