"""Network scanning and service enumeration tools."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from kali_mcp.runner import run_cmd
from kali_mcp.validation import (
    ValidationError,
    parse_nmap_flags,
    validate_target,
    validate_username,
)

_READONLY_NETWORK = ToolAnnotations(
    readOnlyHint=True,
    destructiveHint=False,
    openWorldHint=True,
)


def register_scanning_tools(mcp: FastMCP) -> None:
    @mcp.tool(annotations=_READONLY_NETWORK)
    async def nmap_scan(target: str, flags: str = "-sV -F") -> str:
        """Run an Nmap scan for network discovery, port scanning, and service fingerprinting."""
        try:
            clean_target = validate_target(target)
            parsed_flags = parse_nmap_flags(flags)
        except ValidationError as exc:
            return f"Error: {exc}"
        return await run_cmd(["nmap", *parsed_flags, clean_target], timeout=300)

    @mcp.tool(annotations=_READONLY_NETWORK)
    async def enum4linux_scan(target_ip: str) -> str:
        """Run Enum4linux to enumerate users, shares, and policies from Windows and Samba systems."""
        try:
            clean_target = validate_target(target_ip)
        except ValidationError as exc:
            return f"Error: {exc}"
        return await run_cmd(["enum4linux", "-a", clean_target], timeout=300)

    @mcp.tool(annotations=_READONLY_NETWORK)
    async def smbclient_list(target_ip: str, user: str = "", password: str = "") -> str:
        """List SMB shares on a target using smbclient (uses null session when user is omitted)."""
        try:
            clean_target = validate_target(target_ip)
            clean_user = validate_username(user) if user.strip() else ""
        except ValidationError as exc:
            return f"Error: {exc}"

        cmd = ["smbclient", "-L", f"//{clean_target}"]
        if clean_user:
            if password:
                cmd.extend(["-U", f"{clean_user}%{password}"])
            else:
                cmd.extend(["-U", clean_user, "-N"])
        else:
            cmd.append("-N")
        return await run_cmd(cmd, timeout=60)
