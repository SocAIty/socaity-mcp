"""File tools: locate stored results and control how long they live.

The server hands out URLs and never streams file bytes through itself. The agent host
downloads what it needs, which keeps large results off this hop entirely.
"""

from __future__ import annotations

from typing import Callable, List, Optional

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

from socaity_mcp.serialize import page


def register(mcp: FastMCP, session: Callable) -> None:
    """Register file tools bound to a session factory."""

    @mcp.tool
    def list_files(
        purpose: Optional[List[str]] = None,
        include_expired: bool = False,
        limit: int = 20,
        offset: int = 0,
    ) -> dict:
        """List the caller's stored files with their download URLs.

        Args:
            purpose: Filter by purpose, e.g. ["USER_UPLOAD", "JOB_RESULT"]. Defaults to
                uploads and results.
            include_expired: Include files past their expires_at timestamp.
            limit: Results per page, 1 to 100.
            offset: Results to skip. Pass the ``next_offset`` of the previous page.

        Returns:
            A page of file records. The ``url`` of each record is directly downloadable.
        """
        with session() as active:
            files = active.backend.list_files(
                purpose=purpose or ["USER_UPLOAD", "JOB_RESULT"],
                include_expired=include_expired,
                limit=limit,
                offset=offset,
            )
        return page(files, limit, offset)

    @mcp.tool
    def get_file(selector: str) -> dict:
        """Resolve one file by file id, job id, or storage URL.

        Use the job id to find what a run produced, or the URL to check whether a link is
        still valid and whether it is public.

        Args:
            selector: A file id ("123"), a job id (uuid), or the file's storage URL.

        Returns:
            File metadata including url, size, content type and retention flags.
        """
        with session() as active:
            record = active.backend.get_file(selector)
        if not record:
            raise ToolError(f"No file found for '{selector}'.")
        return record

    @mcp.tool
    def keep_file(file_id: str, keep: bool = True, is_public: Optional[bool] = None) -> dict:
        """Stop a result file from being deleted, or publish it.

        Job results may carry an expires_at timestamp. Call this when the user says they want
        to keep something, before the retention window closes.

        Args:
            file_id: File id from list_files or get_file.
            keep: True clears expires_at (keep permanently), False leaves expiry unchanged.
            is_public: Publish or unpublish the file. Leave unset to keep it unchanged.

        Returns:
            The updated file record.
        """
        with session() as active:
            record = active.backend.update_file(
                file_id,
                clear_expires_at=keep,
                is_public=is_public,
            )
        if not record:
            raise ToolError(f"Could not update file '{file_id}'.")
        return record
