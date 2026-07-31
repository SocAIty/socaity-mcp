"""Caller authentication and per-request credential binding.

Every tool call runs against exactly one credential. On HTTP the credential is the
bearer token FastMCP already verified; over stdio it is the local key from
``SOCAITY_API_KEY`` or ``socaity login``. The credential is bound to a
``socaity.Session`` for the duration of the call, so two concurrent callers can
never share a backend client or a provider stack.

Two bearer shapes are accepted. Platform API keys (``sk_``/``tk_``) are verified
against the backend. Supabase OAuth access tokens are verified against the project
JWKS and then exchanged for a ``tk_`` agent key through ``/v1/cli-auth/exchange``,
because the inference path only accepts platform keys.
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

        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(
                f"{settings.backend_url.rstrip('/')}/v1/cli-auth/exchange",
                headers={"Authorization": f"Bearer {jwt}"},
            )
        if response.status_code != 200:
            return None
        api_key = response.json().get("api_key")
        if not api_key:
            return None
        self._agent_keys[subject] = (time.monotonic() + settings.agent_key_cache_ttl_s, api_key)
        return api_key


def caller_api_key() -> Optional[str]:
    """Platform API key of the current caller.

    OAuth callers carry their exchanged ``tk_`` key in the token claims; API key
    callers are their own credential. Without transport auth (stdio) the local
    key applies.
    """
    token = get_access_token()
    if token is not None:
        exchanged = (token.claims or {}).get("api_key")
        return exchanged or token.token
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
