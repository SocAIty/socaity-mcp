"""Workflow tools: find, read, save, estimate, and run platform workflows.

Catalog and estimate tools come from the shared ``socaity.tools`` registry.
``run_workflow`` wraps the blocking SDK core (``execute_workflow``) with the
async progress relay this host owns, mirroring ``run_service``. There is no
local job handle for workflow runs (the gateway owns the job), so they are not
tracked in ``running_jobs``; poll get_workflow_run instead.
"""

from __future__ import annotations

import asyncio
from typing import Optional

from fastmcp import Context, FastMCP
from fastmcp.exceptions import ToolError
from socaity.tools.mcp import to_fastmcp
from socaity.tools.registry import REGISTRY
from socaity.tools.workflows import execute_workflow

from socaity_mcp.settings import settings


def register(mcp: FastMCP, session) -> None:
    """Register workflow tools bound to a session factory."""
    to_fastmcp(
        mcp,
        [
            REGISTRY["search_workflows"],
            REGISTRY["get_workflow"],
            REGISTRY["save_workflow"],
            REGISTRY["get_workflow_run"],
            REGISTRY["estimate_workflow"],
        ],
        session=session,
    )

    @mcp.tool
    async def run_workflow(
        workflow: str,
        ctx: Context,
        inputs: Optional[dict] = None,
        revision_id: Optional[str] = None,
        version: Optional[int] = None,
        workflow_run_id: Optional[str] = None,
        timeout_s: Optional[float] = None,
    ) -> dict:
        """Run a saved workflow and wait for its result.

        Call get_workflow first when you do not know the input names: the document's
        ``inputs`` section defines the keys ``inputs`` must carry. Use search_workflows
        to find the workflow by title, goal, or slug. Progress is reported while the
        run executes, so a long chain of nodes does not look like a hang.

        The result carries the WorkflowRunResult: leaf node outputs keyed by node id,
        the ``workflow_run_id``, and (when the run paused for a human decision) the
        pending actions. Resume an interrupted run by answering its interrupts, or by
        calling this tool again with the same ``workflow_run_id``.

        Args:
            workflow: Workflow id (wf_...) or slug, as returned by search_workflows.
            inputs: Workflow input values, e.g. {"topic": "space travel"}. Keys must
                match the workflow document's declared inputs.
            revision_id: Revision to run (rv_...). Defaults to the latest valid one.
            version: Valid version number as an alternative to revision_id.
            workflow_run_id: Run id (wr_...) of an earlier run to continue or resume.
            timeout_s: Give up waiting after this many seconds. The run keeps going on
                the platform; poll it with get_workflow_run.

        Returns:
            job_id, status, and ``result`` containing the WorkflowRunResult (status,
            workflow_run_id, outputs, pending_actions). On timeout the status is
            "running" and the run stays visible via get_workflow_run.
        """
        loop = asyncio.get_running_loop()

        def relay_progress(progress: float, message: str) -> None:
            asyncio.run_coroutine_threadsafe(
                ctx.report_progress(progress=progress, total=1.0, message=message), loop
            )

        await ctx.info(f"Running workflow {workflow}")
        try:
            # to_thread copies the current context, so the session bind reaches the core.
            with session():
                return await asyncio.to_thread(
                    execute_workflow,
                    workflow,
                    inputs=inputs,
                    revision_id=revision_id,
                    version=version,
                    workflow_run_id=workflow_run_id,
                    timeout_s=timeout_s or settings.job_timeout_s,
                    poll_interval_s=settings.job_poll_interval_s,
                    on_progress=relay_progress,
                )
        except (ValueError, RuntimeError) as error:
            raise ToolError(str(error)) from error
