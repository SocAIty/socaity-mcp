"""Static markdown guides exposed as MCP resources."""

from __future__ import annotations

from pathlib import Path

from fastmcp import FastMCP
from fastmcp.resources import FileResource
from mcp.types import Annotations

RESOURCES_DIR = Path(__file__).resolve().parent / "resources"

RESOURCE_SPECS: dict[str, dict] = {
    "readme": {
        "title": "Platform playbook",
        "description": (
            "Full agent playbook: get-started workflow, tool categories, "
            "ambiguity handling, planning, execution, validation, files, and projects."
        ),
        "tags": {"guide", "playbook", "platform"},
        "meta": {"kind": "playbook"},
        "priority": 1.0,
    },
    "ambiguity_resolution_protocol": {
        "title": "Ambiguity resolution protocol",
        "description": (
            "Scoring and action protocol for underspecified user intent. "
            "Read before executing when goals, scope, or constraints are unclear."
        ),
        "tags": {"guide", "protocol", "planning"},
        "meta": {"kind": "protocol", "when": "before_execute_if_ambiguous"},
        "priority": 0.9,
    },
    "plan_guide": {
        "title": "Plan guide",
        "description": (
            "Workflow patterns and service-chaining ideas for rough-to-fine planning."
        ),
        "tags": {"guide", "planning", "workflows"},
        "meta": {"kind": "guide", "when": "during_plan"},
        "priority": 0.8,
    },
    "error_resolution_protocol": {
        "title": "Error resolution protocol",
        "description": (
            "What to do when a service, model, or action fails or the result is wrong."
        ),
        "tags": {"guide", "protocol", "execution"},
        "meta": {"kind": "protocol", "when": "on_execution_error"},
        "priority": 0.7,
    },
}


def register(mcp: FastMCP) -> None:
    """Register bundled markdown guides as MCP resources."""
    for name, spec in RESOURCE_SPECS.items():
        path = RESOURCES_DIR / f"{name}.md"
        if not path.is_file():
            continue
        mcp.add_resource(
            FileResource(
                uri=f"resource://{name}",
                path=path,
                name=name,
                title=spec["title"],
                description=spec["description"],
                mime_type="text/markdown",
                tags=set(spec["tags"]),
                meta=spec.get("meta"),
                annotations=Annotations(audience=["assistant"], priority=spec.get("priority")),
            )
        )
