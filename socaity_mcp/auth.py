"""Caller authentication and per-request credential binding.

Every tool call runs against exactly one credential. On HTTP the credential is the
bearer token FastMCP already verified; over stdio it is the local key from
``SOCAITY_API_KEY`` or ``socaity login``. The credential is bound to a
``socaity.Session`` for the duration of the call, so two concurrent callers can
never share a backend client or a provider stack.
"""
from __future__ import annotations

import time
from contextlib import contextmanager
from typing import Dict, Iterator, Optional, Tuple

import httpx
from fastmcp.exceptions import ToolError
from fastmcp.server.auth import AccessToken, TokenVerifier
from fastmcp.server.dependencies import get_access_token
from socaity import Session, use_session

from socaity_mcp.settings import settings

API_KEY_PREFIXES = ("sk_", "tk_")

_MISSING_CREDENTIALS = (
    "No socaity credentials for this call. Set SOCAITY_API_KEY, run `socaity login`, "
    "or connect to the authenticated MCP endpoint with an Authorization header."
)


class SocaityApiKeyVerifier(TokenVerifier):
    """Verify socaity API keys against ``GET /v1/profile/whoami``.

    Platform keys are opaque, so there is nothing to check locally: the backend owns
    the answer. Verified keys are cached for a short TTL because an agent fires many
    tool calls per session and each one would otherwise cost a backend roundtrip.
    """

    def __init__(self, backend_url: Optional[str] = None, cache_ttl_s: Optional[float] = None):
        super().__init__()
        self.backend_url = (backend_url or settings.backend_url).rstrip("/")
        self.cache_ttl_s = settings.token_cache_ttl_s if cache_ttl_s is None else cache_ttl_s
        self._cache: Dict[str, Tuple[float, AccessToken]] = {}

    async def verify_token(self, token: str) -> Optional[AccessToken]:
        if not token.startswith(API_KEY_PREFIXES):
            return None

        cached = self._cache.get(token)
        if cached and cached[0] > time.monotonic():
            return cached[1]

        identity = await self._whoami(token)
        if identity is None:
            self._cache.pop(token, None)
            return None

        access_token = AccessToken(
            token=token,
            client_id=identity["user_id"],
            subject=identity["user_id"],
            scopes=[],
            claims=identity,
        )
        self._cache[token] = (time.monotonic() + self.cache_ttl_s, access_token)
        return access_token

    async def _whoami(self, token: str) -> Optional[dict]:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(
                f"{self.backend_url}/v1/profile/whoami",
                headers={"Authorization": f"Bearer {token}"},
            )
        if response.status_code != 200:
            return None
        identity = response.json()
        return identity if identity.get("user_id") else None


def caller_api_key() -> Optional[str]:
    """API key of the current caller, or the local one when the transport has no auth."""
    token = get_access_token()
    if token is not None:
        return token.token
    return settings.local_api_key


def _session(api_key: Optional[str]) -> Session:
    """Session that reports file results as URLs instead of downloading them.

    An agent host forwards URLs to its own client; materializing the bytes here would
    move every result twice over the network for no one's benefit.
    """
    return Session(api_key=api_key, backend_url=settings.backend_url, materialize_media=False)


@contextmanager
def required_session() -> Iterator[Session]:
    """Bind the caller's credential; fail the tool call when there is none."""
    api_key = caller_api_key()
    if not api_key:
        raise ToolError(_MISSING_CREDENTIALS)
    with use_session(_session(api_key)) as session:
        yield session


@contextmanager
def optional_session() -> Iterator[Session]:
    """Bind the caller's credential if present, otherwise browse the public catalog."""
    with use_session(_session(caller_api_key() or "")) as session:
        yield session


@contextmanager
def anonymous_session() -> Iterator[Session]:
    """Bind an empty credential. Used by the public mount so anonymous callers
    can never inherit the server's own key."""
    with use_session(_session("")) as session:
        yield session
