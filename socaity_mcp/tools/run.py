"""Execution tools: run a service endpoint and estimate what it will cost."""

from __future__ import annotations

import asyncio
import time
from typing import Any, Callable, Dict, List, Optional

import socaity
from fastmcp import Context, FastMCP
from fastmcp.exceptions import ToolError
from fastsdk import APISeex, FastClient
from fastsdk.service_access import service_contract

from socaity_mcp.auth import caller_api_key
from socaity_mcp.running_jobs import running_jobs
from socaity_mcp.settings import settings

JOB_FLAGS = ("is_public", "is_temporary")


def _resolve_endpoint(client: FastClient, endpoint: Optional[str]):
    """Pick the requested endpoint, or the service's first one when none was named."""
    endpoints = service_contract(client.service).endpoints
    if not endpoints:
        raise ToolError(f"Service '{client.service.name or client.service.id}' exposes no endpoints.")
    if endpoint is None:
        return endpoints[0]

    wanted = endpoint if endpoint.startswith("/") else f"/{endpoint}"
    for candidate in endpoints:
        if candidate.path == wanted:
            return candidate
    known = ", ".join(candidate.path for candidate in endpoints)
    raise ToolError(f"Endpoint '{endpoint}' not found. This service exposes: {known}")


def _call_params(endpoint, params: Optional[dict], flags: Dict[str, bool]) -> dict:
    """Merge caller params with the job flags the endpoint actually accepts."""
    call = dict(params or {})
    accepted = {parameter.name for parameter in endpoint.parameters}
    call.update({name: value for name, value in flags.items() if name in accepted})
    return call


def _collect_urls(value: Any, urls: List[str]) -> None:
    if isinstance(value, dict):
        url = value.get("url")
        if isinstance(url, str) and url.startswith("http"):
            urls.append(url)
        for nested in value.values():
            _collect_urls(nested, urls)
    elif isinstance(value, list):
        for item in value:
            _collect_urls(item, urls)


def _platform_job_id(job: APISeex) -> Optional[str]:
    response = job.response
    return getattr(response, "job_id", None) or getattr(response, "id", None)


def _job_payload(job: APISeex, job_id: Optional[str], status: str) -> dict:
    urls: List[str] = []
    result = job.result if status == "finished" else None
    _collect_urls(result, urls)
    delay_s, execution_s = job.runtime_info
    return {
        "job_id": job_id,
        "status": status,
        "result": result,
        "files": urls,
        "queue_time_s": delay_s,
        "execution_time_s": execution_s,
    }


def register(mcp: FastMCP, session: Callable) -> None:
    """Register execution tools bound to a session factory."""

    @mcp.tool
    async def run_service(
        service: str,
        ctx: Context,
        endpoint: Optional[str] = None,
        params: Optional[dict] = None,
        is_public: bool = False,
        is_temporary: bool = True,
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
            is_temporary: Delete the produced files after the retention window. Set False
                when the user wants to keep the output permanently.
            timeout_s: Give up waiting after this many seconds. The job keeps running on
                the platform; poll it with get_job.

        Returns:
            job_id, status, result, and a ``files`` list of result URLs. On timeout the
            status is "running" and the job_id is still valid for get_job and cancel_job.
        """
        api_key = caller_api_key()
        deadline = time.monotonic() + (timeout_s or settings.job_timeout_s)
        job_id: Optional[str] = None

        with session():
            client = await asyncio.to_thread(socaity.connect, service)
            target = _resolve_endpoint(client, endpoint)
            await ctx.info(f"Running {client.service.name or client.service.id}{target.path}")
            job = client.submit_job(
                target.path,
                **_call_params(target, params, {"is_public": is_public, "is_temporary": is_temporary}),
            )

            reported = -1.0
            try:
                while not job.is_terminal:
                    if job_id is None:
                        job_id = _platform_job_id(job)
                        if job_id and api_key:
                            running_jobs.add(job_id, job, api_key)

                    if job.progress != reported:
                        reported = job.progress
                        progress_message = job.task_progress.message if job.task_progress else str(job.task)
                        await ctx.report_progress(progress=reported, total=1.0, message=progress_message)

                    if time.monotonic() > deadline:
                        return _job_payload(job, job_id, "running")

                    await asyncio.sleep(settings.job_poll_interval_s)

                job_id = job_id or _platform_job_id(job)
                if job.error is not None:
                    raise ToolError(f"Job failed: {job.error}")

                await ctx.report_progress(progress=1.0, total=1.0, message="finished")
                return _job_payload(job, job_id, "finished")
            finally:
                running_jobs.remove(job_id)

    @mcp.tool
    async def estimate_price(
        service: str,
        endpoint: Optional[str] = None,
        params: Optional[dict] = None,
    ) -> dict:
        """Estimate price and runtime of a job before running it.

        Use this when the user asks what something costs, or before a batch that would be
        expensive to get wrong. Estimates are based on historical runs of the endpoint,
        so they are indicative rather than a quote.

        Args:
            service: Service id, name or "owner/service".
            endpoint: Endpoint path. Defaults to the service's first endpoint.
            params: The arguments you intend to pass to run_service. Input size moves the
                estimate, so pass the real ones.

        Returns:
            Estimated cost, currency and runtime for the endpoint.
        """
        with session():
            client = await asyncio.to_thread(socaity.connect, service)
            target = _resolve_endpoint(client, endpoint)
            estimate = await asyncio.to_thread(lambda: client.estimate(target.path, **(params or {})))
        if estimate is None:
            raise ToolError(f"No estimate available for {service}{target.path}.")
        return estimate.model_dump(mode="json")
