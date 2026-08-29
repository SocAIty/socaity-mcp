"""Execution tools: run a service endpoint and estimate what it will cost.

The blocking core lives in ``socaity.tools`` (``execute_service``); this module
adds what only the MCP host owns: async progress relay via ``Context`` and the
live-job registry that get_job / cancel_job read from.
"""

from __future__ import annotations

import asyncio
from typing import Optional

from fastmcp import Context, FastMCP
from fastmcp.exceptions import ToolError
from socaity.tools.mcp import to_fastmcp
from socaity.tools.registry import REGISTRY
from socaity.tools.run import execute_service

from socaity_mcp.auth import caller_api_key
from socaity_mcp.running_jobs import running_jobs
from socaity_mcp.settings import settings


def register(mcp: FastMCP, session) -> None:
    """Register execution tools bound to a session factory."""
    to_fastmcp(mcp, [REGISTRY["estimate_price"]], session=session)

    @mcp.tool
    async def run_service(
        service: str,
        ctx: Context,
        endpoint: Optional[str] = None,
        params: Optional[dict] = None,
        is_public: bool = False,
        expires_at: Optional[str] = None,
        timeout_s: Optional[float] = None,
    ) -> dict:
        """Run an AI service and wait for its result. This is how work gets done here.

        Call get_service (with ``expand`` including ``deployments.contract``) or
        search_services with the same expand when you do not know the parameter names:
        ``params`` keys must match that endpoint's parameters exactly. Progress is reported while
        the job runs, so a slow model does not look like a hang.

        File results come back as URLs, never as bytes. Hand those URLs to the user or
        download them yourself; the server deliberately does not move the data twice.

        Args:
            service: Service id, name, "owner/service" or model slug, as returned by
                search_services. The service is resolved through the catalog.
            endpoint: Endpoint path such as "/predictions". Defaults to the service's
                first endpoint, which is the right one for single-purpose services.
            params: Endpoint arguments, e.g. {"prompt": "a cute robot dog"}.
            is_public: Publish the job and its results in the socaity feed. Default private.
            expires_at: Optional ISO timestamp for produced files. Null keeps them permanently.
            timeout_s: Give up waiting after this many seconds. The job keeps running on
                the platform; poll it with get_job.

        Returns:
            job_id, status, result, and a ``files`` list of result URLs. On timeout the
            status is "running" and the job_id is still valid for get_job and cancel_job.
        """
        api_key = caller_api_key()
        loop = asyncio.get_running_loop()
        started: dict = {}

        def relay_progress(progress: float, message: str) -> None:
            asyncio.run_coroutine_threadsafe(
                ctx.report_progress(progress=progress, total=1.0, message=message), loop
            )

        def register_job(job_id: str, job) -> None:
            started["job_id"] = job_id
            if api_key:
                running_jobs.add(job_id, job, api_key)

        await ctx.info(f"Running {service}")
        try:
            # to_thread copies the current context, so the session bind reaches the core.
            with session():
                return await asyncio.to_thread(
                    execute_service,
                    service,
                    endpoint=endpoint,
                    params=params,
                    is_public=is_public,
                    expires_at=expires_at,
                    timeout_s=timeout_s or settings.job_timeout_s,
                    poll_interval_s=settings.job_poll_interval_s,
                    on_progress=relay_progress,
                    on_job_start=register_job,
                )
        except (ValueError, RuntimeError) as error:
            raise ToolError(str(error)) from error
        finally:
            running_jobs.remove(started.get("job_id"))
