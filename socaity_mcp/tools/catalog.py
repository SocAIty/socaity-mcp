"""Catalog discovery tools: find a service or model, then read its call signature."""

from __future__ import annotations

from typing import Callable, List, Optional

import socaity
from fastmcp import FastMCP
from fastsdk.service_access import service_contract

from socaity_mcp import categories
from socaity_mcp.serialize import model_summary, page, service_detail, service_summary

# The call signature lives on the deployment contract, which the catalog only embeds
# on request; the default expand carries platform metadata without parameters.
DETAIL_EXPAND = ["deployments.contract", "endpoints", "models"]


def _endpoints(service) -> list:
    """Contract endpoints of a service, empty when it has no materialized deployment."""
    try:
        return service_contract(getattr(service, "raw", service)).endpoints
    except ValueError:
        return []


def register(mcp: FastMCP, session: Callable) -> None:
    """Register catalog tools bound to a session factory.

    Args:
        mcp: Server to register on.
        session: Context manager factory that binds the caller's credential.
    """

    @mcp.tool
    def search_services(
        query: Optional[str] = None,
        category: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> dict:
        """Find AI services in the socaity catalog. Start here for any generation task.

        Results are ranked by relevance, so the first hits are usually the right ones.
        Search by capability, not by product name: "text to image", "voice cloning",
        "face swap" and "upscale" work better than a vendor name the catalog may not use.

        Args:
            query: Free-text search over names, descriptions and models. Omit to browse.
            category: Category name or id from list_categories, e.g. "Generate images".
            limit: Results per page, 1 to 100.
            offset: Results to skip. Pass the ``next_offset`` of the previous page.

        Returns:
            A page of service summaries. Feed a service ``name`` or ``id`` into
            describe_service to learn its parameters, then into run_service to execute it.
        """
        with session():
            services = socaity.list_services(
                q=query,
                category=categories.resolve(category),
                limit=limit,
                offset=offset,
            )
            return page([service_summary(service) for service in services], limit, offset)

    @mcp.tool
    def describe_service(identifier: str) -> dict:
        """Read one service in full, including every endpoint and its parameters.

        Call this before run_service unless you already know the parameter names. The
        ``parameters`` of an endpoint are exactly the keys run_service accepts in
        ``params``; required ones have no default.

        Args:
            identifier: Service id, name, or "owner/service" as returned by search_services.

        Returns:
            Service metadata plus the endpoint list. Endpoint ``path`` values (such as
            "/predictions") are what run_service expects as ``endpoint``.
        """
        with session():
            service = socaity.get_service(identifier, expand=DETAIL_EXPAND)
            if service is None:
                return {"found": False, "identifier": identifier}
            return {"found": True, **service_detail(service, _endpoints(service))}

    @mcp.tool
    def search_models(
        query: Optional[str] = None,
        task: Optional[str] = None,
        family: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> dict:
        """Find AI models by capability, family or benchmark relevance.

        Models describe what runs, services describe what you can call. Use this when the
        user names a model ("flux", "qwen") and you need the services that host it, or
        when comparing context windows, modalities and licenses.

        Args:
            query: Free-text search over model names and descriptions.
            task: Task slug the model supports, e.g. "text2image".
            family: Model family, e.g. "flux", "llama".
            limit: Results per page, 1 to 100.
            offset: Results to skip. Pass the ``next_offset`` of the previous page.

        Returns:
            A page of model summaries. Search the model name with search_services to find
            a runnable service.
        """
        # Free-text search and the convenience arguments are exclusive in the SDK, so
        # task and family travel as filters whenever a query is present.
        filters = [f"family:eq:{family}"] if family and query else []
        if task and query:
            filters.append(f"capabilities.tasks:contains:{task}")
        with session():
            models = socaity.list_models(
                q=query,
                task=None if query else task,
                family=None if query else family,
                filters=filters or None,
                limit=limit,
                offset=offset,
            )
        return page([model_summary(model) for model in models], limit, offset)

    @mcp.tool
    def list_categories() -> List[dict]:
        """List the task categories of the catalog, e.g. "Generate images".

        Pass a returned ``name`` (or ``id``) as the ``category`` filter of search_services
        when the user asks for a kind of task rather than a specific service. Modalities
        tell you what a category consumes and produces, which is the fastest way to pick
        the right one for a request.
        """
        with session():
            rows = socaity.list_categories()
        return [
            {
                "id": category.id,
                "name": category.display_name,
                "description": category.short_desc or category.description,
                "input_modalities": category.input_modalities,
                "output_modalities": category.output_modalities,
            }
            for category in rows
        ]
