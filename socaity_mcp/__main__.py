"""Command line entry point: ``socaity-mcp``."""
from __future__ import annotations

import argparse

import uvicorn

from socaity_mcp.server import http_app, local_server


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="socaity-mcp",
        description="MCP server for the socaity platform.",
    )
    parser.add_argument(
        "--transport",
        choices=["stdio", "http"],
        default="stdio",
        help="stdio for a local agent (Claude Code, Cursor), http for a shared deployment.",
    )
    parser.add_argument("--host", default="127.0.0.1", help="HTTP bind address.")
    parser.add_argument("--port", type=int, default=8009, help="HTTP port.")
    args = parser.parse_args()

    if args.transport == "stdio":
        local_server().run(transport="stdio")
        return

    uvicorn.run(http_app(), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
