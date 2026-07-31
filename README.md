# socaity-mcp

MCP server for the [socaity](https://www.socaity.ai) platform. It gives coding agents (Claude Code, Cursor, LangChain) the catalog, the run loop and the job history of socaity as tools, without an SDK in the agent process.

```
claude code / cursor / langchain  <->  socaity-mcp  <->  socaity backend + inference
```

## Install

```bash
pip install socaity-mcp
```

## Run

Local, one agent, one credential (the usual Claude Code or Cursor setup):

```bash
socaity-mcp                 # stdio transport
```

Hosted, many callers, each with their own key:

```bash
socaity-mcp --transport http --port 8000
```

The HTTP server exposes two mounts. `/mcp` requires an `Authorization: Bearer <socaity key>` header and runs every tool under that caller's identity. `/public/mcp` needs no header and serves catalog search only, so an agent browsing for a model is never asked to log in.

Claude Code:

```bash
claude mcp add socaity -- socaity-mcp
```

Cursor (`~/.cursor/mcp.json`):

```json
{
  "mcpServers": {
    "socaity": {
      "command": "socaity-mcp",
      "env": { "SOCAITY_API_KEY": "sk_..." }
    }
  }
}
```

## Authentication

Over stdio the server uses your local credential: `SOCAITY_API_KEY`, or the login stored by `socaity login`. Nothing else to configure.

Over HTTP the bearer token of each request is the credential. Keys are verified against the platform and cached briefly, and every tool call binds its own session, so two callers never share a client or a key.

Get a key at [socaity.ai](https://www.socaity.ai) or with `socaity login`.

## Tools

| Group | Tools |
| ----- | ----- |
| Discovery | `search_services`, `describe_service`, `search_models`, `list_categories` |
| Execution | `run_service`, `estimate_price` |
| Jobs | `list_jobs`, `get_job`, `cancel_job` |
| Projects | `list_projects`, `get_project`, `upsert_project`, `add_to_project` |
| Files | `list_files`, `get_file`, `keep_file` |

Discovery works without a credential. Everything else runs as the authenticated caller.

Results that are files come back as URLs, never as bytes. The agent host downloads what it needs, which keeps large media off this hop. `run_service` reports job progress while it waits, so a slow model does not look like a hang.

The `socaity://playbook` resource carries the same guidance for the agent itself.

## Configuration

| Variable | Default | Purpose |
| -------- | ------- | ------- |
| `SOCAITY_API_KEY` | login file | Credential used when the transport carries none |
| `SOCAITY_BACKEND_URL` | `https://webapi.socaity.ai` | Platform API |
| `SOCAITY_MCP_TOKEN_CACHE_TTL_S` | `300` | How long a verified key stays cached |
| `SOCAITY_MCP_LIST_PAGE_SIZE` | `50` | Default page size for list tools |
| `SOCAITY_MCP_JOB_POLL_INTERVAL_S` | `1.0` | Poll interval while a job runs |
| `SOCAITY_MCP_JOB_TIMEOUT_S` | `1800` | Wait limit of `run_service` before it returns a running job |

## Development

```bash
pip install -e .[dev]
pytest
```

Tests drive the server through an in-memory FastMCP client, so they exercise the real tool implementations without a network hop. They target `http://127.0.0.1:8000` by default; point `SOCAITY_BACKEND_URL` elsewhere to change that. Tests that need a credential read `SOCAITY_TEST_API_KEY` and skip without it. The test run redirects the config directory, so your own login is never used by accident.
