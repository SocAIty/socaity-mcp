# socaity-mcp internals

The server is a thin FastMCP layer over the socaity SDK. It owns no domain logic: every tool resolves to an SDK call, and the SDK talks to the platform API and the inference path.

```
agent host --MCP--> socaity_mcp.tools --> socaity SDK --> backend (/v1/*) + inference
```

## Modules

| Module | Responsibility |
| ------ | -------------- |
| `server.py` | `create_server` / `start_mcp(stdio|http)` entry point |
| `resources/` | Markdown guides as MCP `FileResource`s; `about.md` is loaded as FastMCP `instructions` |
| `auth.py` | Key verification and per-call session binding |
| `settings.py` | Environment configuration, read once at import |
| `registry.py` | Agent tool registry; binds CLI mixin methods via ``_tool`` |
| `json.py` | ``dump_entity`` / ``page`` helpers for MCP list envelopes |
| `running_jobs.py` | Registry of jobs this process is executing |
| `tools/` | One module per tool group: catalog, run, jobs, projects, files |
## Credential isolation

One credential per tool call, never a process-wide one.

`auth.caller_api_key()` prefers the verified HTTP bearer, then falls back to `settings.test_socaity_api_key` for stdio and in-memory tests. A startup warning is logged when that key is set.

`SocaityApiKeyVerifier` resolves keys through `GET /v1/profile/whoami`, which accepts both API keys and Supabase tokens. Verified keys are cached for `SOCAITY_MCP_TOKEN_CACHE_TTL_S`, because an agent session fires many calls and each would otherwise cost a roundtrip.

OAuth rides on Supabase as the authorization server. When `SUPABASE_PROJECT_URL` and `SOCAITY_MCP_BASE_URL` are set, the HTTP mount runs a `SupabaseProvider` whose verifier is replaced by `ChainedTokenVerifier`: `sk_`/`tk_` bearers go through the API key path, everything else is validated against the project JWKS. A verified JWT is then exchanged for a `tk_` agent key via `POST /v1/cli-auth/exchange` (cached per subject for `SOCAITY_MCP_AGENT_KEY_TTL_S`) and stored in the token claims, so `caller_api_key()` always hands sessions a platform key and the JWT never reaches the inference path. The browser side is the Supabase OAuth server with dynamic client registration plus the frontend consent page at `/login/oauth-consent`.

## Server

`start_mcp("stdio")` for local agents. `start_mcp()` / `start_mcp("http")` for the authenticated `/mcp` mount. Same module for local debug and Scaleway.

## Files stay URLs

Sessions are created with `materialize_media=False`, which makes fastSDK's response parser keep media as URL references instead of downloading them through media-toolkit. Results therefore cross this hop as JSON, and the agent host fetches bytes directly from storage. `tools/files.py` only ever returns metadata and URLs for the same reason.

## Job control

`run_service` polls the job handle, forwards progress through `Context.report_progress`, and registers the handle in `running_jobs` under a fingerprint of the caller's key. `cancel_job` and the live branch of `get_job` look up that registry, and the fingerprint check is what stops one caller from cancelling another's job. The registry is per process, so a job started on one replica cannot be cancelled from another; the platform record remains the source of truth for status.

## Tests

`test/test_mcp.py` is the only test module. `TRANSPORT = "memory"` (default) uses an in-process client; `"http"` sends Bearer to a live mount. OAuth is not automated.

## Deployment

Scaleway serverless containers, same pattern as `socaity_backend`:

| Branch | Workflow | Registry namespace | Container |
| ------ | -------- | ------------------ | --------- |
| `test` | `cd_test.yml` | `socaity-test` | `test-socaity-mcp` |
| `main` | `cd_prod.yml` | `socaity-prod` | `prod-socaity-mcp` |

The HTTP server listens on port **8080** at `/mcp`. Test and prod read `SOCAITY_BACKEND_URL` from their GitHub environment secrets (`test` / `prod`). The deploy job must declare the matching `environment` or environment-scoped secrets resolve empty.

### Platform vs inference routing

Two backends exist in the stack. socaity-mcp only needs an env var for the first one.

```
catalog / auth / jobs          inference (model runs)
        |                              ^
        v                              |
 SOCAITY_BACKEND_URL          INFERENCE_BACKEND_URL
 (set on socaity-mcp)         (set on socaity_backend)
        |                              ^
        v                              |
 web backend /v1/sdk/install_service --+  embeds gateway URL in deployment.address
        |
   socaity.connect -> fastSDK.submit_job -> POST {gateway URL}/...
```

When `run_service` calls `socaity.connect`, the SDK hits `POST /v1/sdk/install_service` on the web backend. The backend's `_gateway_deployment()` stamps each deployment with `{INFERENCE_BACKEND_URL}/services/v1/{deployment_id}` (see `socaity_backend/endpoints/sdk.py`). fastSDK then sends job traffic to that address. MCP never reads `INFERENCE_BACKEND_URL` itself.

For a test MCP deploy to stay off production inference, set `SOCAITY_BACKEND_URL` to the test web backend and ensure that backend's container has `INFERENCE_BACKEND_URL` pointing at the test inference gateway. See `.env.example` for all variables.
