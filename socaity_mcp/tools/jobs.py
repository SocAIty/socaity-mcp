"""Job tools: look up past runs, check a running one, cancel it."""

from __future__ import annotations

from typing import Callable, Optional

import socaity
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from socaity.tools.mcp import to_fastmcp
from socaity.tools.json import dump_entity, page
from socaity.tools.registry import REGISTRY
from socaity_cli.clients.jobs import JOB_DETAIL_EXPAND

from socaity_mcp.auth import caller_api_key
from socaity_mcp.running_jobs import running_jobs


def register(mcp: FastMCP, session: Callable) -> None:
    """Register job tools bound to a session factory."""

    @mcp.tool
    def list_jobs(
        query: Optional[str] = None,
        status: Optional[str] = None,
        service_id: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> dict:
        """List the caller's jobs, most recent first.

        Use this to answer "what did I generate yesterday", to find the URL of an earlier
        result, or to check whether a service has been tried before.

        Args:
            query: Free-text search over job display names and inputs.
            status: Filter by status, e.g. "FINISHED", "PROCESSING", "FAILED".
            service_id: Only jobs of this service.
            limit: Results per page, 1 to 100.
            offset: Results to skip. Pass the ``next_offset`` of the previous page.

        Returns:
            A page of job summaries including result file URLs.
        """
        filters = [f"status:eq:{status}"] if status else []
        if service_id:
            filters.append(f"service_id:eq:{service_id}")
        with session():
            jobs = socaity.list_jobs(
                q=query,
                filters=filters or None,
                expand=JOB_DETAIL_EXPAND,
                visibility="user",
                limit=limit,
                offset=offset,
            )
        return page([dump_entity(job) for job in jobs], limit, offset)

    @mcp.tool
    def get_job(job_id: str) -> dict:
        """Read one job: its status, result files, runtime and cost.

        Poll this after run_service returned status "running", or to retrieve the output
        of a job you started earlier. A job that this server is still executing reports
        its live progress; everything else comes from the platform record.

        Args:
            job_id: Platform job id, as returned by run_service or list_jobs.

        Returns:
            Job details including ``files`` with result URLs.
        """
        api_key = caller_api_key()
        live = running_jobs.get(job_id, api_key) if api_key else None
        if live is not None and not live.is_terminal:
            message = live.task_progress.message if live.task_progress else str(live.task)
            return {"id": job_id, "status": "PROCESSING", "progress": live.progress, "message": message}

        try:
            with session():
                row = REGISTRY["get_job"](job_id)
        except ValueError as error:
            raise ToolError(str(error)) from error
        if row is None:
            raise ToolError(f"Job '{job_id}' not found, or not visible to this account.")
        return row

    @mcp.tool
    def cancel_job(job_id: str) -> dict:
        """Cancel a job this server is running.

        Works while run_service is still waiting on the job, which is the case whenever
        run_service returned status "running" or is still in flight. Jobs that already
        reached the platform in a terminal state cannot be cancelled.

        Args:
            job_id: Platform job id, as returned by run_service.

        Returns:
            The job id and its state after the cancel request.
        """
        api_key = caller_api_key()
        job = running_jobs.get(job_id, api_key) if api_key else None
        if job is None:
            raise ToolError(f"Job '{job_id}' is not running on this server, so there is nothing to cancel.")
        job.cancel()
        return {"job_id": job_id, "status": "CANCELLED" if job.is_terminal else "CANCELLING"}
