"""Caller authentication and per-request credential binding.

Every tool call runs against exactly one credential, bound to a ``socaity.Session``
for the duration of the call.

HTTP: the bearer FastMCP already verified (``sk_``/``tk_``, or a Supabase JWT
exchanged for a ``tk_`` via ``/v1/cli-auth/exchange``).
stdio / in-memory: ``settings.test_socaity_api_key`` (no HTTP headers).
"""
from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Dict, Optional, Tuple

import httpx
from fastmcp.exceptions import ToolError
from fastmcp.server.auth import AccessToken, TokenVerifier
from fastmcp.server.dependencies import get_access_token
from socaity import Session, use_session

from socaity_mcp.settings import settings

API_KEY_PREFIXES = ("sk_", "tk_")

_MISSING_CREDENTIALS = (
    "Missing credentials. Send Authorization: Bearer <socaity key>, "
    "or set TEST_SOCAITY_API_KEY for stdio debug."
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
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                response = await client.get(
                    f"{self.backend_url}/v1/profile/whoami",
                    headers={"Authorization": f"Bearer {token}"},
                )
        except httpx.HTTPError:
            return None
        if response.status_code != 200:
            return None
        identity = response.json()
        return identity if identity.get("user_id") else None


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
        # user_id -> (valid_until_monotonic, tk_ key); minting is a backend write,
        # so one key is reused per subject for agent_key_cache_ttl_s.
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
            async with httpx.AsyncClient(timeout=20.0) as client:
                response = await client.post(
                    f"{settings.backend_url.rstrip('/')}/v1/cli-auth/exchange",
                    headers={"Authorization": f"Bearer {jwt}"},
                )
        except httpx.HTTPError:
            return None
        if response.status_code != 200:
            return None
        api_key = response.json().get("api_key")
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
