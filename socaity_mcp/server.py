"""Server construction.

Three shapes of the same tool set:

- ``local_server``   stdio on a developer machine, credential from the environment.
- ``public_server``  HTTP without auth, catalog reads only, strictly anonymous.
- ``private_server`` HTTP with a verified socaity API key, full tool set.

``http_app`` serves the last two side by side, so an agent can browse the catalog before
it has credentials and switch endpoints once it does.
"""
from __future__ import annotations

from contextlib import AsyncExitStack, asynccontextmanager
from typing import Callable, Optional

from fastmcp import FastMCP
from fastmcp.server.auth import AuthProvider
from fastmcp.server.auth.providers.supabase import SupabaseProvider
from starlette.applications import Starlette
from starlette.routing import Mount

from socaity_mcp import playbook
from socaity_mcp.auth import (
    ChainedTokenVerifier,
    SocaityApiKeyVerifier,
    anonymous_session,
    optional_session,
    required_session,
)
from socaity_mcp.settings import settings
from socaity_mcp.tools import catalog, files, jobs, projects, run

MCP_PATH = "/mcp"
PUBLIC_PREFIX = "/public"


def _build(
    name: str,
    catalog_session: Callable,
    private_session: Optional[Callable] = None,
    auth: Optional[AuthProvider] = None,
) -> FastMCP:
    """Assemble a server. Without ``private_session`` only the public catalog is served."""
    mcp = FastMCP(
        name,
        instructions=playbook.INSTRUCTIONS,
        auth=auth,
        list_page_size=settings.list_page_size,
    )
    catalog.register(mcp, catalog_session)
    if private_session is not None:
        run.register(mcp, private_session)
        jobs.register(mcp, private_session)
        projects.register(mcp, private_session)
        files.register(mcp, private_session)
    playbook.register(mcp)
    return mcp


def local_server() -> FastMCP:
    """Single-user server for stdio. Catalog works without credentials; the rest needs one."""
    return _build("socaity", optional_session, required_session)


def public_server() -> FastMCP:
    """Anonymous catalog access. Never touches the server's own credential."""
    return _build("socaity-public", anonymous_session)


def _private_auth() -> AuthProvider:
    """Auth provider of the private mount.

    With a Supabase project configured, the mount serves the OAuth discovery
    metadata (protected resource + authorization server forwarding), which is what
    lets Claude Code and Cursor open a browser login on the first 401. Bearer API
    keys keep working through the chained verifier. Without Supabase config the
    mount stays API-key only.
    """
    if not settings.oauth_enabled:
        return SocaityApiKeyVerifier()
    provider = SupabaseProvider(
        project_url=settings.supabase_project_url,
        base_url=settings.public_base_url,
        algorithm=settings.supabase_jwt_algorithm,
        resource_name="socaity MCP",
    )
    # Replace the provider's plain JWT verifier with the chain that also accepts
    # sk_/tk_ keys and swaps verified JWTs for a platform agent key.
    provider.token_verifier = ChainedTokenVerifier(provider.token_verifier)
    return provider


def private_server() -> FastMCP:
    """Full tool set behind a verified socaity credential (API key or OAuth)."""
    return _build("socaity", required_session, required_session, auth=_private_auth())


def http_app() -> Starlette:
    """ASGI app serving the public mount at /public/mcp and the private one at /mcp.

    Route order matters: the /public prefix is matched first, everything else (including
    the OAuth resource metadata of the private mount) falls through to the private app.
    """
    public = public_server().http_app(path=MCP_PATH)
    private = private_server().http_app(path=MCP_PATH)

    @asynccontextmanager
    async def lifespan(app: Starlette):
        async with AsyncExitStack() as stack:
            await stack.enter_async_context(public.lifespan(app))
            await stack.enter_async_context(private.lifespan(app))
            yield

    routes = [Mount(PUBLIC_PREFIX, app=public), Mount("/", app=private)]
    return Starlette(routes=routes, lifespan=lifespan)
