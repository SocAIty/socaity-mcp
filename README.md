# socaity-mcp

Connect your coding agent (Cursor, Claude Code, LangChain) directly to the [Socaity](https://www.socaity.ai) platform for **reliable AI automation**.

Your agent gets typed access to AI models, third-party connectors, versioned workflows, agents, schedules, and job observability through one hosted MCP endpoint. No SDK setup, no provider glue, no queue boilerplate.

```
Cursor / Claude Code / LangChain  <->  https://mcp.socaity.ai/mcp  <->  Socaity platform + inference
```

## What you get

Most AI integrations stall between a working prompt and dependable production runs. `socaity-mcp` lets your agent handle the full execution loop safely:

* **Predictable unit economics:** Estimate EUR cost and runtime with `estimate_price` or `estimate_workflow` before spending credits.
* **Typed contracts, not guesswork:** Inspect exact input schemas and endpoints with `get_service` before calling `run`.
* **Repeatable automation:** Save, version, fork, and schedule multi-step `Workflow` graphs, or delegate turns to catalog agents.
* **Human-in-the-loop and vault security:** Credentials stay in the Socaity vault, never in prompts. Sensitive actions pause for approval via `resolve_interrupt`.
* **Clean agent context:** Generated images, audio, video, and documents return as URLs and job IDs, never raw bytes.

## Connect in 60 seconds

**Endpoint:** `https://mcp.socaity.ai/mcp` (Streamable HTTP)

Authenticate with **OAuth** (interactive browser login) or a **Socaity API key** (`sk_...` from your account settings).

### Claude Code

Connect with OAuth (no static key required):

```bash
claude mcp add --transport http socaity https://mcp.socaity.ai/mcp
```

Or pass an API key header for headless setups:

```bash
claude mcp add --transport http socaity https://mcp.socaity.ai/mcp \
  --header "Authorization: Bearer sk_..."
```

### Cursor

Add to `.cursor/mcp.json` (project) or `~/.cursor/mcp.json` (global):

```json
{
  "mcpServers": {
    "socaity": {
      "url": "https://mcp.socaity.ai/mcp",
      "headers": {
        "Authorization": "Bearer sk_..."
      }
    }
  }
}
```

Omit `headers` if you prefer OAuth sign-in when Cursor prompts for authentication.

### ChatGPT

In **Settings → Apps & Connectors → Advanced settings**, enable developer mode, then create a connector with URL `https://mcp.socaity.ai/mcp` and authentication **OAuth**. ChatGPT registers itself and sends you to the Socaity login. Custom API key headers are not supported there, so OAuth is the only option.

## Example prompts

Once connected, give your agent an outcome:

* "Find the fastest text-to-image service on Socaity, estimate the price for 4 variants, run them, and save the URLs into a new project called `launch-assets`."
* "Inspect my `invoice-parser` workflow, estimate one run, and schedule it to run every Monday at 08:00 UTC."
* "Check my recent failed jobs, inspect the traces, and re-run the last step with updated inputs."

## Tools

| Area | Tools |
| --- | --- |
| **Catalog & Pricing** | `query_services`, `get_service`, `query_models`, `get_model`, `query_categories`, `get_similar_services`, `get_stats`, `get_service_pricing`, `list_pricing_skus`, `delete_service` |
| **Execution** | `estimate_price`, `estimate`, `run`, `run_agent`, `run_workflow`, `cancel_job` |
| **Jobs** | `query_jobs`, `get_job`, `update_job`, `delete_job`, `refresh_job`, `update_social_metrics` |
| **Workflows** | `query_workflows`, `get_workflow`, `upsert_workflow`, `patch_workflow_metadata`, `delete_workflow`, `publish_workflow`, `unpublish_workflow`, `revert_workflow`, `query_workflow_revisions`, `get_workflow_dependents`, `query_workflow_runs`, `get_workflow_run`, `estimate_workflow` |
| **Agents** | `list_agents`, `get_agent`, `upsert_agent`, `fork_agent`, `delete_agent`, `publish_agent`, `unpublish_agent`, `get_agent_dependents` |
| **Schedules** | `query_schedules`, `get_schedule`, `upsert_schedule`, `create_schedule`, `update_schedule`, `delete_schedule`, `preview_schedule`, `get_schedule_occurrences`, `query_schedule_calendar` |
| **Approvals & Credentials** | `query_interrupts`, `get_interrupt`, `resolve_interrupt`, `list_credentials`, `get_credential`, `upsert_credential`, `delete_credential`, `validate_credential`, `list_credential_bindings`, `upsert_credential_binding`, `delete_credential_binding`, `list_authorization_preferences`, `upsert_authorization_preference`, `delete_authorization_preference`, `prepare_credentials`, `resolve_credentials`, `apply_credential_hit`, `disconnect_connector_credential` |
| **Conversations** | `query_conversations`, `get_conversation`, `query_conversation_items`, `update_conversation`, `fork_conversation`, `expire_ghost_conversation`, `delete_conversation` |
| **Projects & Files** | `query_projects`, `get_project`, `upsert_project`, `delete_project`, `modify_members`, `query_files`, `get_file`, `get_storage_usage`, `update_file`, `delete_file` |

## Resources

The server exposes markdown guides via `resources/list` so agents follow platform conventions before acting:

| URI | Purpose |
| --- | --- |
| `resource://readme` | Full playbook: planning, execution, validation, files, and projects |
| `resource://ambiguity_resolution_protocol` | Scoring protocol when user intent is underspecified |
| `resource://plan_guide` | Service-chaining and workflow patterns |
| `resource://error_resolution_protocol` | What to do when a run fails or the result is wrong |

## Contributing & self-hosting

For `pip` installation, local `stdio`/HTTP server setup, environment variables, and running tests, see [CONTRIBUTING.md](CONTRIBUTING.md). For architecture and deployment details, see [TECHNICAL_README.md](TECHNICAL_README.md).
