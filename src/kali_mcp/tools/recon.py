"""Information gathering and reconnaissance tools."""

from __future__ import annotations

from pathlib import Path

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from kali_mcp.runner import run_cmd
from kali_mcp.validation import (
    ValidationError,
    validate_domain,
    validate_ip_or_cidr,
    validate_url,
)

_READONLY_NETWORK = ToolAnnotations(
    readOnlyHint=True,
    destructiveHint=False,
    openWorldHint=True,
)

_KALI_AMASS_BINARY = Path("/usr/lib/amass/amass")
_LIBPOSTAL_DATA = Path("/usr/share/libpostal/transliteration")


def register_recon_tools(mcp: FastMCP) -> None:
    @mcp.tool(annotations=_READONLY_NETWORK)
    async def whois_lookup(domain: str) -> str:
        """Perform a WHOIS lookup on a domain to find registration and ownership details."""
        try:
            clean_domain = validate_domain(domain)
        except ValidationError as exc:
            return f"Error: {exc}"
        return await run_cmd(["whois", clean_domain], timeout=30)

    @mcp.tool(annotations=_READONLY_NETWORK)
    async def dnsenum_scan(domain: str) -> str:
        """Run Dnsenum to enumerate DNS records for a domain."""
        try:
            clean_domain = validate_domain(domain)
        except ValidationError as exc:
            return f"Error: {exc}"
        return await run_cmd(["dnsenum", "--noreverse", "--nocolor", clean_domain], timeout=120)

    @mcp.tool(annotations=_READONLY_NETWORK)
    async def whatweb_scan(target_url: str, verbose: bool = False) -> str:
        """Run WhatWeb to identify CMS, web technologies, and HTTP headers of a website."""
        try:
            clean_url = validate_url(target_url)
        except ValidationError as exc:
            return f"Error: {exc}"
        cmd = ["whatweb", "--color=never"]
        if verbose:
            cmd.append("-v")
        cmd.append(clean_url)
        return await run_cmd(cmd, timeout=60)

    @mcp.tool(annotations=_READONLY_NETWORK)
    async def amass_enum(domain: str, timeout_minutes: int = 4) -> str:
        """Run OWASP Amass for passive subdomain enumeration."""
        try:
            clean_domain = validate_domain(domain)
        except ValidationError as exc:
            return f"Error: {exc}"
        clamped_minutes = max(1, min(int(timeout_minutes), 15))
        binary = "amass"
        if _KALI_AMASS_BINARY.is_file():
            if not _LIBPOSTAL_DATA.is_dir():
                return (
                    "Error: Kali Amass requires pre-provisioned libpostal data. "
                    "Its launcher otherwise downloads large datasets automatically. "
                    "Initialize the data explicitly in your assessment environment before using this tool."
                )
            # Avoid Kali's automatic data-downloading helper during MCP tool calls.
            binary = str(_KALI_AMASS_BINARY)
        return await run_cmd(
            [binary, "enum", "-passive", "-d", clean_domain, "-timeout", str(clamped_minutes)],
            timeout=(clamped_minutes * 60) + 30,
        )

    @mcp.tool(annotations=_READONLY_NETWORK)
    async def netdiscover_scan(ip_range: str) -> str:
        """Run Netdiscover to find active hosts on a local subnet (requires root/NET_RAW). Example: '192.168.1.0/24'."""
        try:
            clean_range = validate_ip_or_cidr(ip_range)
        except ValidationError as exc:
            return f"Error: {exc}"
        return await run_cmd(["netdiscover", "-P", "-N", "-r", clean_range], timeout=120)
