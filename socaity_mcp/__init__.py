"""MCP server for the socaity platform."""
from socaity_mcp.server import create_server, http_app, start_mcp

__version__ = "0.1.0"

__all__ = ["__version__", "create_server", "http_app", "start_mcp"]
