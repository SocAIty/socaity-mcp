# socaity-mcp internals

The server is a thin FastMCP layer over the socaity SDK. It owns no domain logic: every tool resolves to an SDK call, and the SDK talks to the platform API and the inference path.

```
agent host --MCP--> socaity_mcp.tools --> socaity SDK --> backend (/v1/*) + inference
```

## Modules

| Module | Responsibility |
| ------ | -------------- |
| `server.py` | Builds the three server shapes and the combined ASGI app |
| `auth.py` | Key verification and per-call session binding |
| `settings.py` | Environment configuration, read once at import |
| `categories.py` | Category id/name mapping, cached per process |
| `serialize.py` | Compact entity views for agents |
| `running_jobs.py` | Registry of jobs this process is executing |
| `tools/` | One module per tool group: catalog, run, jobs, projects, files |
| `playbook.py` | Server instructions and the `socaity://playbook` resource |

## Credential isolation

One credential per tool call, never a process-wide one.

`auth.caller_api_key()` takes the verified bearer token from the FastMCP request context, or falls back to the local key when the transport carries no auth (stdio). The session context managers wrap it in a `socaity.Session`, which is bound to a `ContextVar` for the duration of the call. Everything downstream reads from that: the backend client, the fastSDK provider stack (cached per `(service_id, api_key)`), and the job handle, which captures its stack at submit time so no pipeline task re-resolves credentials mid-flight.

Three binding modes exist because tools differ in what they need:

- `required_session` fails the call without a credential (run, jobs, projects, files).
- `optional_session` uses the credential when present (catalog over stdio).
- `anonymous_session` binds an empty credential so the public HTTP mount can never inherit the host's own key.

`SocaityApiKeyVerifier` resolves keys through `GET /v1/profile/whoami`, which accepts both API keys and Supabase tokens. Verified keys are cached for `SOCAITY_MCP_TOKEN_CACHE_TTL_S`, because an agent session fires many calls and each would otherwise cost a roundtrip.

OAuth rides on Supabase as the authorization server. When `SUPABASE_PROJECT_URL` and `SOCAITY_MCP_BASE_URL` are set, the private mount runs a `SupabaseProvider` whose verifier is replaced by `ChainedTokenVerifier`: `sk_`/`tk_` bearers go through the API key path, everything else is validated against the project JWKS. A verified JWT is then exchanged for a `tk_` agent key via `POST /v1/cli-auth/exchange` (cached per subject for `SOCAITY_MCP_AGENT_KEY_TTL_S`) and stored in the token claims, so `caller_api_key()` always hands sessions a platform key and the JWT never reaches the inference path. The browser side is the Supabase OAuth server with dynamic client registration plus the frontend consent page at `/login/oauth-consent`.

## Server shapes

`local_server()` for stdio, `public_server()` for anonymous catalog reads, `private_server()` for the authenticated full set. `http_app()` mounts the last two in one Starlette app (`/public/mcp` and `/mcp`) and chains both lifespans, so an agent can search the catalog before it has a key and switch endpoints once it does.

## Files stay URLs

Sessions are created with `materialize_media=False`, which makes fastSDK's response parser keep media as URL references instead of downloading them through media-toolkit. Results therefore cross this hop as JSON, and the agent host fetches bytes directly from storage. `tools/files.py` only ever returns metadata and URLs for the same reason.

## Job control

`run_service` polls the job handle, forwards progress through `Context.report_progress`, and registers the handle in `running_jobs` under a fingerprint of the caller's key. `cancel_job` and the live branch of `get_job` look up that registry, and the fingerprint check is what stops one caller from cancelling another's job. The registry is per process, so a job started on one replica cannot be cancelled from another; the platform record remains the source of truth for status.

## Tests

`test/conftest.py` prepares the environment before `socaity_mcp` is imported, since `Settings` reads it once at import time. It redirects the config directory and home so the CLI credential store cannot leak a real login into a local run; credentials come from `SOCAITY_TEST_API_KEY` only.

`test_mcp_inmemory.py` drives the tools through an in-memory FastMCP client. `test_http_mounts.py` starts a real uvicorn instance on a loopback port, because the streamable-HTTP mounts own a task group that must start and stop in the same task, which an ASGI transport under pytest does not guarantee.

## Deployment

Scaleway serverless containers, same pattern as `socaity_backend`:

| Branch | Workflow | Registry namespace | Container |
| ------ | -------- | ------------------ | --------- |
| `test` | `cd_test.yml` | `socaity-test` | `test-socaity-mcp` |
| `main` | `cd_prod.yml` | `socaity-prod` | `prod-socaity-mcp` |

The HTTP server listens on port **8080** (`/mcp`, `/public/mcp`). Test and prod read `SOCAITY_BACKEND_URL` from their GitHub environment secrets (`test` / `prod`). The deploy job must declare the matching `environment` or environment-scoped secrets resolve empty.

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
