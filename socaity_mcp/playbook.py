"""Agent-facing guidance, exposed both as server instructions and as a resource."""
from __future__ import annotations

from fastmcp import FastMCP

INSTRUCTIONS = """socaity runs AI services (image, video, audio, speech, LLM) on demand.

Work in three steps: find a service, read its parameters, run it.
1. search_services("what the user wants") ranks candidates by relevance.
2. describe_service(id) gives the exact parameter names for run_service.
3. run_service(service, params={...}) executes and reports progress.

Results arrive as URLs, not as bytes. Download them on your side when the user wants
the file locally."""

PLAYBOOK = """# socaity playbook

## Picking a service

Search by capability, not by brand. "text to image" finds more than "midjourney".
The first results are the most relevant; prefer services marked `is_official` or
`is_validated` when several fit, and check `n_usages` when in doubt.

If the user names a model rather than a service ("run flux", "use qwen"), start with
search_models, then search_services for the model name to find who hosts it.

## Running

- `run_service` blocks until the job finishes and streams progress meanwhile.
- Parameter names come from `describe_service`. Do not guess them.
- Cold starts happen. A job that sits at low progress for a minute is normal for large
  models; it is not a failure.
- On timeout you get `status: "running"` plus a `job_id`. Poll it with `get_job`.

## Files

Every file result is a URL. The server never streams bytes through itself, so:
- Give the URL to the user, or download it with your own tools.
- Results are temporary by default. Call `keep_file(file_id, keep=True)` when the user
  wants to keep something.
- `get_file(job_id)` resolves what a run produced without listing everything.

## Grouping work

When the user is working on a named thing, create a project with `upsert_project` and
attach jobs with `add_to_project`. It is what makes the work findable later.

## Costs

`estimate_price` answers "what will this cost" before you spend the user's money. Use it
for batches, and whenever the user asks."""


def register(mcp: FastMCP) -> None:
    """Expose the playbook as a resource for hosts that read resources up front."""

    @mcp.resource("socaity://playbook", mime_type="text/markdown")
    def playbook() -> str:
        """How to use the socaity tools well: choosing services, running them, handling files."""
        return PLAYBOOK
