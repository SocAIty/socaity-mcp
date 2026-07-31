"""Project tools: group jobs and files into something the user can come back to."""
from __future__ import annotations

from typing import Callable, List, Optional

import socaity
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

from socaity_mcp.serialize import job_summary, page, project_summary


def register(mcp: FastMCP, session: Callable) -> None:
    """Register project tools bound to a session factory."""

    @mcp.tool
    def list_projects(limit: int = 20, offset: int = 0) -> dict:
        """List the caller's projects.

        Projects are named collections of jobs and files. Check here before creating a
        new one, so related work lands in the project the user already has.

        Args:
            limit: Results per page, 1 to 100.
            offset: Results to skip. Pass the ``next_offset`` of the previous page.

        Returns:
            A page of project summaries.
        """
        with session():
            projects = socaity.list_projects(limit=limit, offset=offset)
        return page([project_summary(project) for project in projects], limit, offset)

    @mcp.tool
    def get_project(project_id: str) -> dict:
        """Read one project with the jobs it contains.

        Args:
            project_id: Project id from list_projects.

        Returns:
            Project metadata plus its job summaries, including result file URLs.
        """
        with session():
            project = socaity.get_project(project_id, expand=["jobs"])
        if project is None:
            raise ToolError(f"Project '{project_id}' not found, or not visible to this account.")
        return {**project_summary(project), "jobs": [job_summary(job) for job in project.jobs]}

    @mcp.tool
    def upsert_project(
        display_name: Optional[str] = None,
        description: Optional[str] = None,
        project_id: Optional[str] = None,
    ) -> dict:
        """Create a project, or rename an existing one.

        Args:
            display_name: Name shown to the user. Required when creating.
            description: What the project is for.
            project_id: Pass to update an existing project instead of creating one.

        Returns:
            The project id, which you pass to add_to_project.
        """
        with session():
            resolved = socaity.upsert_project(
                display_name=display_name, description=description, project_id=project_id
            )
        if not resolved:
            raise ToolError("Could not save the project.")
        return {"project_id": resolved}

    @mcp.tool
    def add_to_project(
        project_id: str,
        job_ids: Optional[List[str]] = None,
        file_ids: Optional[List[str]] = None,
        remove: bool = False,
    ) -> dict:
        """Add jobs or files to a project, or take them out again.

        Do this after run_service when the user is working on something with a name, so
        the results stay together instead of scattering across the job history.

        Args:
            project_id: Target project.
            job_ids: Job ids to move.
            file_ids: File ids to move.
            remove: Remove the members instead of adding them.

        Returns:
            Whether the change was applied.
        """
        with session():
            changed = socaity.modify_project_members(
                project_id, job_ids=job_ids, file_ids=file_ids, add=not remove
            )
        return {"project_id": project_id, "changed": bool(changed)}
