"""MCP server factory and command-line entry point."""

import argparse

from mcp.server.fastmcp import FastMCP

from kali_mcp import __version__
from kali_mcp.tools import register_tools


def create_server(host: str = "127.0.0.1", port: int = 8000) -> FastMCP:
    server = FastMCP(
        "KaliLinuxMCP", host=host, port=port,
        instructions="Use only for systems, accounts, hashes and networks you are explicitly authorized to assess. Obtain approval before active checks or password audits.",
    )
    register_tools(server)
    return server


def main() -> None:
    parser = argparse.ArgumentParser(description="Kali MCP server for authorized security assessments")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--transport", choices=("stdio", "streamable-http"), default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    create_server(args.host, args.port).run(transport=args.transport)


if __name__ == "__main__":
    main()
