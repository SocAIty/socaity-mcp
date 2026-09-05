"""Caller authentication and per-request credential binding.

Every tool call runs against exactly one credential, bound to a ``socaity.Session``
for the duration of the call.

HTTP: the bearer FastMCP already verified (``sk_``/``tk_``, or a Supabase JWT
exchanged for a ``tk_`` via ``exchange_cli_auth``).
stdio / in-memory: ``settings.test_socaity_api_key`` (no HTTP headers).
"""
from __future__ import annotations

import asyncio
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Dict, Optional, Tuple

from fastmcp.exceptions import ToolError
from fastmcp.server.auth import AccessToken, TokenVerifier
from fastmcp.server.dependencies import get_access_token
from socaity import Session, use_session
from socaity_cli import SocaityBackendClient
from socaity_cli.errors import BackendApiError, BackendTransportError

from socaity_mcp.settings import settings

API_KEY_PREFIXES = ("sk_", "tk_")

_MISSING_CREDENTIALS = (
    "Missing credentials. Send Authorization: Bearer <socaity key>, "
    "or set TEST_SOCAITY_API_KEY for stdio debug."
)


def _backend(api_key: str, backend_url: Optional[str] = None) -> SocaityBackendClient:
    return SocaityBackendClient(backend_url=backend_url or settings.backend_url, api_key=api_key)


class SocaityApiKeyVerifier(TokenVerifier):
    """Verify socaity API keys against ``whoami``.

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
        try:
            identity = await asyncio.to_thread(_backend(token, self.backend_url).whoami)
        except (BackendApiError, BackendTransportError):
            return None
        return identity if identity and identity.get("user_id") else None


class ChainedTokenVerifier(TokenVerifier):
    """Accept platform API keys and Supabase OAuth tokens on one mount.

    API keys go through :class:`SocaityApiKeyVerifier`. Anything else is treated
    as a Supabase JWT: verified against the project JWKS and exchanged for a
    ``tk_`` agent key, which lands in ``claims["api_key"]`` so tool sessions run
    on a platform credential rather than the JWT itself.
    """

    def __init__(self, jwt_verifier: TokenVerifier):
        super().__init__()
        self._api_keys = SocaityApiKeyVerifier()
        self._jwt = jwt_verifier
        self._agent_keys: Dict[str, Tuple[float, str]] = {}

    async def verify_token(self, token: str) -> Optional[AccessToken]:
        if token.startswith(API_KEY_PREFIXES):
            return await self._api_keys.verify_token(token)

        access = await self._jwt.verify_token(token)
        if access is None:
            return None
        api_key = await self._agent_key(token, access.subject or access.client_id)
        if api_key is None:
            return None
        access.claims = {**(access.claims or {}), "api_key": api_key}
        return access

    async def _agent_key(self, jwt: str, subject: str) -> Optional[str]:
        cached = self._agent_keys.get(subject)
        if cached and cached[0] > time.monotonic():
            return cached[1]

        try:
            payload = await asyncio.to_thread(_backend(jwt).exchange_cli_auth)
        except (BackendApiError, BackendTransportError):
            return None
        api_key = (payload or {}).get("api_key")
        if not api_key:
            return None
        self._agent_keys[subject] = (time.monotonic() + settings.agent_key_cache_ttl_s, api_key)
        return api_key


def caller_api_key() -> Optional[str]:
    """Platform API key for the current call.

    Prefer the verified HTTP bearer. Fall back to ``settings.test_socaity_api_key`` for
    stdio and in-memory tests, where no Authorization header exists.
    """
    token = get_access_token()
    if token is not None:
        exchanged = (token.claims or {}).get("api_key")
        return exchanged or token.token
    return settings.test_socaity_api_key


def _session(api_key: str) -> Session:
    """Session that reports file results as URLs instead of downloading them."""
    return Session(api_key=api_key, backend_url=settings.backend_url, materialize_media=False)


@contextmanager
def required_session() -> Iterator[Session]:
    """Bind the caller's credential; fail the tool call when there is none."""
    api_key = caller_api_key()
    if not api_key:
        raise ToolError(_MISSING_CREDENTIALS)
    with use_session(_session(api_key)) as session:
        yield session
