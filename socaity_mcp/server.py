"""MCP server for the socaity platform.

``start_mcp("stdio")`` for local agents. ``start_mcp()`` / ``start_mcp("http")`` for
hosted and local HTTP. HTTP requires ``Authorization: Bearer``; stdio uses
``TEST_SOCAITY_API_KEY`` from settings.
"""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Literal

import uvicorn
from fastmcp import FastMCP
from fastmcp.server.auth import AuthProvider
from fastmcp.server.auth.providers.supabase import SupabaseProvider

from socaity.integrations.fastmcp import to_fastmcp
from socaity.integrations.policy import iter_tool_methods
from socaity_mcp.auth import (
    ChainedTokenVerifier,
    SocaityApiKeyVerifier,
    required_session,
)
from socaity_mcp.guides import register as register_guides
from socaity_mcp.settings import settings

MCP_PATH = "/mcp"
INSTRUCTIONS = (Path(__file__).resolve().parent / "resources" / "about.md").read_text(encoding="utf-8")


def _auth() -> AuthProvider:
    """HTTP transport auth. OAuth when Supabase is configured, otherwise API keys only."""
    if not settings.oauth_enabled:
        return SocaityApiKeyVerifier()
    provider = SupabaseProvider(
        project_url=settings.supabase_project_url,
        base_url=settings.public_base_url,
        algorithm=settings.supabase_jwt_algorithm,
        resource_name="socaity MCP",
    )
    provider.token_verifier = ChainedTokenVerifier(provider.token_verifier)
    return provider


def create_server(*, require_auth: bool = True) -> FastMCP:
    """Assemble the MCP server. ``require_auth`` is True for HTTP, False for stdio/memory."""
    mcp = FastMCP(
        "socaity",
        instructions=INSTRUCTIONS,
        auth=_auth() if require_auth else None,
        list_page_size=settings.list_page_size,
    )
    to_fastmcp(mcp, iter_tool_methods(), session=required_session)
    register_guides(mcp)
    return mcp


def http_app():
    """ASGI app at ``/mcp``."""
    return create_server(require_auth=True).http_app(path=MCP_PATH)


def start_mcp(
    transport: Literal["stdio", "http"] = "http",
    host: str = "0.0.0.0",
    port: int = 8080,
) -> None:
    """Start the server. ``stdio`` for local agents, ``http`` for everything else."""
    if transport == "stdio":
        create_server(require_auth=False).run(transport="stdio")
        return
    uvicorn.run(http_app(), host=host, port=port)


def main() -> None:
    parser = argparse.ArgumentParser(prog="socaity-mcp", description="MCP server for socaity.")
    parser.add_argument("--transport", choices=["stdio", "http"], default="http")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    start_mcp(args.transport, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
