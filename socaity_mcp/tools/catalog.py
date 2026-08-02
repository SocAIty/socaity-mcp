"""Catalog discovery tools: find a service or model, then read its call signature."""

from __future__ import annotations

from typing import Callable, List, Optional

import socaity
from fastmcp import FastMCP
from fastsdk.service_access import service_contract

from socaity_mcp import categories
from socaity_mcp.serialize import model_summary, page, service_detail, service_summary

# Endpoint parameters live on the deployment contract; embed it when you need a call signature.
ENDPOINT_EXPAND = ["deployments.contract", "endpoints", "models"]


def _endpoints(service) -> list:
    """Contract endpoints of a service, empty when it has no materialized deployment."""
    try:
        return service_contract(getattr(service, "raw", service)).endpoints
    except ValueError:
        return []


def _wants_endpoint_detail(expand: Optional[List[str]]) -> bool:
    if not expand:
        return False
    return any(
        part == "endpoints"
        or part.startswith(("endpoints.", "deployments.contract"))
        for part in expand
    )


def _service_item(service, expand: Optional[List[str]] = None) -> dict:
    if _wants_endpoint_detail(expand):
        endpoints = _endpoints(service)
        if endpoints:
            return service_detail(service, endpoints)
    return service_summary(service)


def _merge_service_filters(category: Optional[str], filters: Optional[List[str]]) -> Optional[List[str]]:
    merged = list(filters or [])
    if category:
        merged.append(f"categories:contains:{categories.resolve(category)}")
    return merged or None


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
        filters: Optional[List[str]] = None,
        expand: Optional[List[str]] = None,
        fields: Optional[List[str]] = None,
        sort: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
        mine: bool = False,
    ) -> dict:
        """Find AI services in the socaity catalog. Start here for any generation task.

        Results are ranked by relevance, so the first hits are usually the right ones.
        Search by capability, not by product name: "text to image", "voice cloning",
        "face swap" and "upscale" work better than a vendor name the catalog may not use.

        Summaries are slim by default. To read endpoint paths and parameter names before
        ``run_service``, pass ``expand`` with ``deployments.contract`` and ``endpoints``
        (for example ``["deployments.contract", "endpoints", "models"]``). Endpoint
        ``parameters`` are exactly the keys ``run_service`` accepts in ``params``; required
        ones have no default. Endpoint ``path`` values (such as "/predictions") are what
        ``run_service`` expects as ``endpoint``.

        Other useful expand values: ``deployments``, ``models``, ``pricing``,
        ``deployments.pricing_rule``, ``endpoints.stats``.

        Filters use ``field:operator:value`` (repeatable). Operators: eq, neq, gt, gte,
        lt, lte, contains, startswith, endswith, exists, in. Example:
        ``provider:eq:replicate``, ``deployments.contract.has_job_queue:eq:true``.

        Args:
            query: Free-text search over names, descriptions and models. Omit to browse.
            category: Category name or id from list_categories, e.g. "Generate images".
            filters: Structured filters as ``field:operator:value`` strings.
            expand: Relations to embed on each hit. Include ``deployments.contract`` for
                call signatures.
            fields: Sparse fieldset, e.g. ``["id", "name", "deployments(provider)"]``.
            sort: Sort as ``field:asc`` or ``field:desc`` when not using query relevance.
            limit: Results per page, 1 to 100.
            offset: Results to skip. Pass the ``next_offset`` of the previous page.
            mine: Only services created by the authenticated caller (incl. private drafts).

        Returns:
            A page of service summaries, or full endpoint detail when ``expand`` requests it.
        """
        with session():
            services = socaity.list_services(
                q=query,
                filters=_merge_service_filters(category, filters),
                expand=expand,
                fields=fields,
                sort=sort,
                limit=limit,
                offset=offset,
                mine=mine,
            )
            return page([_service_item(service, expand) for service in services], limit, offset)

    @mcp.tool
    def get_service(
        identifier: str,
        expand: Optional[List[str]] = None,
        fields: Optional[List[str]] = None,
        filters: Optional[List[str]] = None,
    ) -> dict:
        """Fetch one catalog service by id, name, or "owner/service".

        Default expand embeds deployments, endpoints and models. For the full call
        signature (parameter names, types, defaults), pass
        ``expand=["deployments.contract", "endpoints", "models"]``. Those parameter
        names are exactly what ``run_service`` accepts in ``params``.

        Args:
            identifier: Service id, name, or "owner/service" as returned by search_services.
            expand: Relations to embed. See search_services for common values.
            fields: Sparse fieldset, e.g. ``["id", "name", "deployments(provider)"]``.
            filters: Post-fetch filters as ``field:operator:value`` strings.

        Returns:
            Service metadata. With contract/endpoints expanded, includes every endpoint
            and its parameters; endpoint ``path`` values are what ``run_service`` expects.
        """
        detail_expand = expand if expand is not None else ENDPOINT_EXPAND
        with session():
            service = socaity.get_service(
                identifier,
                expand=detail_expand,
                fields=fields,
                filters=filters,
            )
            if service is None:
                return {"found": False, "identifier": identifier}
            endpoints = _endpoints(service) if _wants_endpoint_detail(detail_expand) else []
            payload = service_detail(service, endpoints) if endpoints else service_summary(service)
            return {"found": True, **payload}

    @mcp.tool
    def search_models(
        query: Optional[str] = None,
        task: Optional[str] = None,
        family: Optional[str] = None,
        filters: Optional[List[str]] = None,
        expand: Optional[List[str]] = None,
        fields: Optional[List[str]] = None,
        sort: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> dict:
        """Find AI models by capability, family or benchmark relevance.

        Models describe what runs, services describe what you can call. Use this when the
        user names a model ("flux", "qwen") and you need the services that host it, or
        when comparing context windows, modalities and licenses.

        Expand examples: ``scores``, ``capabilities``, ``license``.

        Filters use ``field:operator:value`` (repeatable). Example: ``family:eq:flux``.

        Args:
            query: Free-text search over model names and descriptions.
            task: Task slug the model supports, e.g. "text2image".
            family: Model family, e.g. "flux", "llama".
            filters: Structured filters as ``field:operator:value`` strings.
            expand: Relations to embed on each hit.
            fields: Sparse fieldset, e.g. ``["id", "name", "family"]``.
            sort: Sort as ``field:asc`` or ``field:desc`` when not using query relevance.
            limit: Results per page, 1 to 100.
            offset: Results to skip. Pass the ``next_offset`` of the previous page.

        Returns:
            A page of model summaries. Search the model name with search_services to find
            a runnable service.
        """
        merged = list(filters or [])
        if family and query:
            merged.append(f"family:eq:{family}")
        if task and query:
            merged.append(f"capabilities.tasks:contains:{task}")
        with session():
            models = socaity.list_models(
                q=query,
                task=None if query else task,
                family=None if query else family,
                filters=merged or None,
                expand=expand,
                fields=fields,
                sort=sort,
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
