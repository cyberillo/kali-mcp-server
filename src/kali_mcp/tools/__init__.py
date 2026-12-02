"""Register the modular MCP tool catalog."""

from mcp.server.fastmcp import FastMCP

from .assessment import register_assessment_tools
from .auth_audit import register_auth_tools
from .recon import register_recon_tools
from .scanning import register_scanning_tools
from .system import register_system_tools
from .web import register_web_tools


def register_tools(mcp: FastMCP) -> None:
    for register in (
        register_system_tools, register_recon_tools, register_scanning_tools,
        register_web_tools, register_auth_tools, register_assessment_tools,
    ):
        register(mcp)
