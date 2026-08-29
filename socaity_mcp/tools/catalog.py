"""Catalog discovery tools: find a service or model, then read its call signature.

``search_services`` and ``get_service`` come from the shared ``socaity.tools``
layer; the model and category tools stay MCP-local.
"""

from __future__ import annotations

from typing import Callable, List, Optional

import socaity
from fastmcp import FastMCP
from socaity.tools.mcp import to_fastmcp
from socaity.tools.json import dump_entity, page
from socaity.tools.registry import REGISTRY
from socaity_cli.clients.jobs import JOB_DETAIL_EXPAND


def register(mcp: FastMCP, session: Callable) -> None:
    """Register catalog tools bound to a session factory.

    Args:
        mcp: Server to register on.
        session: Context manager factory that binds the caller's credential.
    """
    to_fastmcp(mcp, [REGISTRY["search_services"], REGISTRY["get_service"]], session=session)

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
        return page([dump_entity(model) for model in models], limit, offset)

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
