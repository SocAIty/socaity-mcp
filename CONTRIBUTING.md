# Contributing to socaity-mcp

Local installation, self-hosting, configuration, and test instructions for contributors. For server internals and deployment, see [TECHNICAL_README.md](TECHNICAL_README.md).

## Install

Requires Python 3.10+. Install from PyPI:

```bash
pip install socaity-mcp
```

Or install in editable mode with dev dependencies from a local clone:

```bash
pip install -e .[dev]
```

## Run locally

### stdio (local agent subprocess)

Uses `TEST_SOCAITY_API_KEY` from environment or `.env` (debug only):

```bash
python -m socaity_mcp.server --transport stdio
```

Claude Code local `stdio` registration:

```bash
claude mcp add socaity --transport stdio \
  --env TEST_SOCAITY_API_KEY=sk_... \
  --env SOCAITY_BACKEND_URL=http://127.0.0.1:8000 \
  -- /path/to/venv/bin/python -m socaity_mcp.server --transport stdio
```

Cursor local `stdio` config:

```json
{
  "mcpServers": {
    "socaity": {
      "command": "python",
      "args": ["-m", "socaity_mcp.server", "--transport", "stdio"],
      "env": {
        "TEST_SOCAITY_API_KEY": "sk_...",
        "SOCAITY_BACKEND_URL": "http://127.0.0.1:8000"
      }
    }
  }
}
```

### HTTP (`/mcp`)

Every HTTP request requires `Authorization: Bearer <socaity key>` or a valid Supabase OAuth token when OAuth is enabled:

```bash
python -m socaity_mcp.server --transport http --host 127.0.0.1 --port 8009
```

Cursor local HTTP config:

```json
{
  "mcpServers": {
    "socaity": {
      "url": "http://127.0.0.1:8009/mcp",
      "headers": {
        "Authorization": "Bearer sk_..."
      }
    }
  }
}
```

## Configuration

Copy `.env.example` to `.env` for local runs.

| Variable | Purpose |
| --- | --- |
| `SOCAITY_BACKEND_URL` | Platform API base URL (default: `https://webapi.socaity.ai`) |
| `TEST_SOCAITY_API_KEY` | Debug only: `stdio` and in-memory `pytest` (never set in production) |
| `SUPABASE_PROJECT_URL` | Supabase OAuth server URL (empty string disables OAuth) |
| `SOCAITY_MCP_BASE_URL` | Public URL of this server for OAuth metadata |
| `SUPABASE_JWT_ALGORITHM` | Supabase JWT algorithm (`ES256` or `RS256`) |
| `SOCAITY_MCP_AGENT_KEY_TTL_S` | Cache TTL for exchanged `tk_` agent keys |
| `SOCAITY_MCP_TOKEN_CACHE_TTL_S` | Verified API key cache TTL in seconds |
| `SOCAITY_MCP_LIST_PAGE_SIZE` | Default MCP list page size |
| `SOCAITY_MCP_JOB_POLL_INTERVAL_S` | Poll interval in seconds while a job runs |
| `SOCAITY_MCP_JOB_TIMEOUT_S` | Wait limit in seconds for a single `run` call |

## Tests and linting

Run the test suite, linter, and type checker from the project virtual environment:

```bash
pytest
ruff check .
mypy socaity_mcp
```

Tests live in `test/test_mcp.py`. Default `TRANSPORT = "memory"` runs against an in-process FastMCP server; switch it to `"http"` to test Bearer auth against a live `/mcp` mount. OAuth browser login is verified manually with Claude Code.
