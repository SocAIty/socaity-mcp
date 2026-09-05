# socaity-mcp

MCP server for the [socaity](https://www.socaity.ai) platform. It gives coding agents (Claude Code, Cursor, LangChain) the catalog, the run loop and the job history of socaity as tools, without an SDK in the agent process.

```
claude code / cursor / langchain  <->  socaity-mcp  <->  socaity backend + inference
```

# Use local with claude code

Run in claude:

claude mcp add socaity --transport stdio `
  --env TEST_SOCAITY_API_KEY=sk_... `
  --env SOCAITY_BACKEND_URL=https://localhost:8000 `
  -- A:\projects\socaity-mcp\venv\Scripts\python.exe -m socaity_mcp.server --transport stdio


## Install

```bash
pip install socaity-mcp
```

## Run

```bash
# Local agent (Claude Code, Cursor stdio)
python -m socaity_mcp.server --transport stdio

# HTTP (local debug or hosted)
python -m socaity_mcp.server --host 127.0.0.1 --port 8009
```

HTTP mount is `/mcp`. Every HTTP request needs `Authorization: Bearer <socaity key>`.
stdio uses `TEST_SOCAITY_API_KEY` from settings (debug only).

Cursor stdio:

```json
{
  "mcpServers": {
    "socaity": {
      "command": "python",
      "args": ["-m", "socaity_mcp.server", "--transport", "stdio"],
      "env": { "TEST_SOCAITY_API_KEY": "sk_..." }
    }
  }
}
```

Cursor HTTP:

```json
{
  "mcpServers": {
    "socaity": {
      "url": "http://127.0.0.1:8009/mcp",
      "headers": { "Authorization": "Bearer sk_..." }
    }
  }
}
```

## Tools

| Group | Tools |
| ----- | ----- |
| Discovery | `query_services`, `get_service`, `query_models`, `query_categories` |
| Execution | `run_service`, `estimate_price` |
| Jobs | `query_jobs`, `get_job`, `cancel_job` |
| Projects | `query_projects`, `get_project`, `upsert_project`, `add_to_project` |
| Files | `query_files`, `get_file`, `get_storage_usage`, `update_file`, `delete_file` |

Results that are files come back as URLs, never as bytes.

## Resources

Markdown guides the agent should read at the right workflow stage (listed via MCP `resources/list`):

| URI | Purpose |
| --- | ------- |
| `resource://readme` | Full playbook: get-started, planning, execution, files, projects |
| `resource://ambiguity_resolution_protocol` | Scoring protocol when intent is underspecified |
| `resource://plan_guide` | Workflow patterns and service chaining |

Server `instructions` come from `resources/about.md` (About plus short URI pointers; 2048-char limit).

## Configuration

| Variable | Purpose |
| -------- | ------- |
| `SOCAITY_BACKEND_URL` | Platform API (server) |
| `TEST_SOCAITY_API_KEY` | Debug only: stdio / memory pytest; HTTP clients send Bearer instead |
| `SOCAITY_MCP_TOKEN_CACHE_TTL_S` | Verified-key cache TTL |
| `SOCAITY_MCP_LIST_PAGE_SIZE` | Default list page size |
| `SOCAITY_MCP_JOB_POLL_INTERVAL_S` | Poll interval while a job runs |
| `SOCAITY_MCP_JOB_TIMEOUT_S` | `run_service` wait limit |

## Development

```bash
pip install -e .[dev]
pytest
```

Tests live in `test/test_mcp.py`. Default `TRANSPORT = "memory"`. Set it to `"http"` to send the key as Bearer. OAuth login is manual (Claude Code), not in pytest.
