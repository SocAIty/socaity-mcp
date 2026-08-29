"""File tools: locate stored results and control how long they live.

The server hands out URLs and never streams file bytes through itself. The agent host
downloads what it needs, which keeps large results off this hop entirely.
``list_files`` comes from the shared ``socaity.tools`` layer.
"""

from __future__ import annotations

from typing import Callable

from fastmcp import FastMCP
from socaity.tools.mcp import to_fastmcp
from socaity.tools.registry import REGISTRY


def register(mcp: FastMCP, session: Callable) -> None:
    """Register file tools bound to a session factory."""
    to_fastmcp(
        mcp,
        [
            REGISTRY["list_files"],
            REGISTRY["get_file"],
            REGISTRY["get_storage_usage"],
            REGISTRY["update_file"],
            REGISTRY["delete_file"],
        ],
        session=session,
    )
