# socaity-mcp internals

The server is a thin FastMCP host over the socaity SDK. It owns no domain logic
and does not redefine tools. `server.py` registers eligible `SocaityClient`
methods through `socaity.integrations.to_fastmcp`. Backend HTTP stays in
`socaity-cli`. Job lifecycle stays in FastSDK / Meseex.

```
agent host --MCP--> to_fastmcp(SocaityClient methods) --> SocaityClient --> CLI HTTP + FastSDK
```

## Modules

| Module | Responsibility |
| ------ | -------------- |
| `server.py` | `create_server` / `start_mcp(stdio|http)` entry point; tool registration |
| `resources/` | Markdown guides as MCP `FileResource`s; `about.md` is loaded as FastMCP `instructions` |
| `guides.py` | Resource registration |
| `auth.py` | Key verification (`whoami`) and per-call session binding |
| `settings.py` | Environment configuration, read once at import |

Tool eligibility is the SDK function-identity policy. Credential and
APIPod administration methods are not tools. Destructive methods carry FastMCP
`destructiveHint` annotations. External MCP clients own approval behavior;
backend auth remains authoritative.

## Credential isolation

One credential per tool call, never a process-wide one.

`auth.caller_api_key()` prefers the verified HTTP bearer, then falls back to `settings.test_socaity_api_key` for stdio and in-memory tests. A startup warning is logged when that key is set.

`SocaityApiKeyVerifier` resolves keys through `SocaityBackendClient.whoami` (`GET /v1/profile/whoami`), which accepts both API keys and Supabase tokens. Verified keys are cached for `SOCAITY_MCP_TOKEN_CACHE_TTL_S`, because an agent session fires many calls and each would otherwise cost a roundtrip.

OAuth rides on Supabase as the authorization server. When `SUPABASE_PROJECT_URL` and `SOCAITY_MCP_BASE_URL` are set, the HTTP mount runs a `SupabaseProvider` whose verifier is replaced by `ChainedTokenVerifier`: `sk_`/`tk_` bearers go through the API key path, everything else is validated against the project JWKS. A verified JWT is then exchanged for a `tk_` agent key via `SocaityBackendClient.exchange_cli_auth` (cached per subject for `SOCAITY_MCP_AGENT_KEY_TTL_S`) and stored in the token claims, so `caller_api_key()` always hands sessions a platform key and the JWT never reaches the inference path. The browser side is the Supabase OAuth server with dynamic client registration plus the frontend consent page at `/login/oauth-consent`. Each Supabase project therefore needs the OAuth Server and dynamic client registration enabled, plus asymmetric (ES256) JWT signing keys: legacy HS256 projects publish an empty JWKS and every OAuth token fails verification. Both CD workflows check this after rollout and fail the deploy otherwise.

Synchronous CLI methods run through `asyncio.to_thread`.

## Server

`start_mcp("stdio")` for local agents. `start_mcp()` / `start_mcp("http")` for the authenticated `/mcp` mount. Same module for local debug and Scaleway.

## Files stay URLs

Sessions are created with `materialize_media=False`, which makes fastSDK's response parser keep media as URL references instead of downloading them through media-toolkit. Results therefore cross this hop as JSON, and the agent host fetches bytes directly from storage.

## Job control

`run` returns `APISeex`. The binder waits for the terminal event and serializes the result. Progress is observed through `APISeex.subscribe` and is not a process-local job registry. `cancel_job` reattaches with `track_job` and calls `APISeex.cancel`. The platform record is the source of truth.

## Tests

`test/test_mcp.py` is the only test module. `TRANSPORT = "memory"` (default) uses an in-process client; `"http"` sends Bearer to a live mount. OAuth is not automated.

## Deployment

Scaleway Serverless Containers. The platform API itself runs on the Kubernetes cluster. This server does not.

| Branch | Workflow | GitHub environment | Registry namespace | Container |
| ------ | -------- | ------------------ | ------------------ | --------- |
| `test` | `cd_test.yml` | `test` | `socaity-test` | `test-socaity-mcp` |
| `main` | `cd_prod.yml` | `prod` | `socaity-prod` | `prod-socaity-mcp` |

The HTTP server listens on port **8080** at `/mcp`. The deploy job must declare `environment: test` or `environment: prod`. In that environment the Scaleway credentials are `SCW_ACCESS_KEY`, `SCW_SECRET_KEY`, and `SCW_PROJECT_ID` (the same names the cluster rollout uses). `SCW_PROD_*` repository secrets are not visible there.

Test reads `SOCAITY_BACKEND_URL` from the test environment. Prod sets `SOCAITY_BACKEND_URL=https://webapi.socaity.ai`, `SOCAITY_MCP_BASE_URL=https://mcp.socaity.ai`, and the prod Supabase project URL. Without `SOCAITY_MCP_BASE_URL`, OAuth metadata falls back to the test container hostname. The public name is a CNAME to the container `domain_name`, then a custom domain on that container. DNS is not created by the workflow.

### Platform vs inference routing

Two backends exist in the stack. socaity-mcp only needs an env var for the first one.

```
catalog / auth / jobs          inference (model runs)
        |                              ^
        v                              |
 SOCAITY_BACKEND_URL          APIPOD_GATE_URL
 (set on socaity-mcp / SDK)   (SDK / backend env)
        |
   SocaityClient.get_service + connect
        |
   POST {gate}/services/v1/{slug}/{operation-key}?details_id=
```

`SocaityClient.connect` loads the catalog row and retargets the binding to `{APIPOD_GATE_URL}/services/v1/{slug}`. MCP never reads the gate URL itself.

For a test MCP deploy to stay off production inference, set `SOCAITY_BACKEND_URL` to the test web backend and ensure that backend deployment has `INFERENCE_BACKEND_URL` pointing at the test inference gateway. See `.env.example` for all variables.
