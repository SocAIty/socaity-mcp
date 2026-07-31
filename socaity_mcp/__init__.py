"""MCP server for the socaity platform."""
from socaity_mcp.server import http_app, local_server, private_server, public_server

__version__ = "0.1.0"

__all__ = ["__version__", "http_app", "local_server", "private_server", "public_server"]
