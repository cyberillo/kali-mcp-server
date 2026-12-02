"""System capability and environment inspection tools."""

from __future__ import annotations

import os
import shutil

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from kali_mcp import __version__
from kali_mcp.config import get_config

TOOL_BINARIES: dict[str, tuple[str, str]] = {
    # (binary_name, image_tier)
    "whois": ("whois_lookup", "slim"),
    "dnsenum": ("dnsenum_scan", "slim"),
    "whatweb": ("whatweb_scan", "slim"),
    "amass": ("amass_enum", "full"),
    "netdiscover": ("netdiscover_scan", "full"),
    "nmap": ("nmap_scan", "slim"),
    "enum4linux": ("enum4linux_scan", "full"),
    "smbclient": ("smbclient_list", "slim"),
    "nikto": ("nikto_scan", "slim"),
    "gobuster": ("gobuster_dir", "slim"),
    "dirb": ("dirb_scan", "slim"),
    "ffuf": ("ffuf_scan", "slim"),
    "wfuzz": ("wfuzz_scan", "slim"),
    "sqlmap": ("sqlmap_scan", "slim"),
    "wpscan": ("wpscan_enum", "full"),
    "hydra": ("hydra_bruteforce", "full"),
    "john": ("john_crack", "full"),
    "hashcat": ("hashcat_crack", "full"),
    "searchsploit": ("searchsploit_query", "full"),
    "tcpdump": ("tcpdump_sniff", "slim"),
    "msfconsole": ("metasploit_exploit", "full"),
}

COMMON_WORDLISTS: tuple[str, ...] = (
    "/usr/share/wordlists/dirb/common.txt",
    "/usr/share/wordlists/dirb/big.txt",
    "/usr/share/wordlists/rockyou.txt",
    "/usr/share/wordlists/wfuzz/general/common.txt",
)


def register_system_tools(mcp: FastMCP) -> None:
    @mcp.tool(
        annotations=ToolAnnotations(
            title="List Available Kali Tools",
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=False,
        )
    )
    async def list_available_tools() -> str:
        """Report server version, image variant (slim/full/local), installed binaries, wordlists, and scope rules."""
        cfg = get_config()
        installed: list[str] = []
        missing: list[str] = []

        for binary, (mcp_name, tier) in TOOL_BINARIES.items():
            if shutil.which(binary) is not None:
                installed.append(f"- {mcp_name} (`{binary}`) [{tier}]")
            else:
                missing.append(f"- {mcp_name} (`{binary}`) [{tier}]")

        available_wordlists = [p for p in COMMON_WORDLISTS if os.path.isfile(p)]
        scope_text = ", ".join(cfg.allowed_targets) if cfg.allowed_targets else "unrestricted (not set)"

        lines = [
            f"Kali Linux MCP Server v{__version__}",
            f"Image variant: {cfg.image_variant}",
            f"Default timeout: {cfg.default_timeout}s | Max output chars: {cfg.max_output_chars:,}",
            f"Target scope (KALI_MCP_ALLOWED_TARGETS): {scope_text}",
            "",
            f"Installed tools ({len(installed)}/{len(TOOL_BINARIES)}):",
            *(installed or ["- None detected in PATH"]),
        ]

        if missing:
            lines.extend(["", f"Not installed ({len(missing)}):", *missing])

        lines.extend(
            [
                "",
                "Detected common wordlists:",
                *((f"- {w}" for w in available_wordlists) if available_wordlists else ["- None found"]),
            ]
        )

        return "\n".join(lines)
