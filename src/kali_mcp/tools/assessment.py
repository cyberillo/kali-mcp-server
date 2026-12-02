"""Local advisory lookup, bounded packet capture, and authorized service checks."""

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from kali_mcp.runner import run_cmd
from kali_mcp.validation import (
    ValidationError, _ensure_clean_text, parse_msf_options, validate_interface,
    validate_msf_module, validate_target,
)


def register_assessment_tools(mcp: FastMCP) -> None:
    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False))
    async def searchsploit_query(query: str) -> str:
        """Search the local advisory database for remediation research."""
        try:
            text = _ensure_clean_text(query, "query")
        except ValidationError as exc:
            return f"Error: {exc}"
        return await run_cmd(["searchsploit", "--", text], timeout=60)

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=True))
    async def tcpdump_sniff(interface: str = "eth0", packet_count: str = "10") -> str:
        """Capture 1–1000 packets on an authorized interface; requires capture permissions."""
        try:
            device = validate_interface(interface)
            count = int(packet_count)
            if not 1 <= count <= 1000:
                raise ValidationError("packet_count must be between 1 and 1000.")
        except (ValueError, TypeError) as exc:
            return f"Error: {exc}"
        return await run_cmd(["tcpdump", "-i", device, "-c", str(count), "-n", "-l"], timeout=60)

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=True))
    async def metasploit_exploit(module: str, options: str) -> str:
        """Compatibility name for authorized auxiliary/scanner modules only; no payloads or exploit modules."""
        try:
            name = validate_msf_module(module)
            pairs = parse_msf_options(options)
            commands = [f"use {name}"]
            has_target = False
            seen = set()
            for key, value in pairs:
                key = key.upper()
                if key in seen:
                    raise ValidationError(f"Duplicate option '{key}'.")
                seen.add(key)
                if key in {"RHOST", "RHOSTS"}:
                    value = validate_target(value)
                    has_target = True
                elif key == "RPORT":
                    if not value.isdecimal() or not 1 <= int(value) <= 65535:
                        raise ValidationError("RPORT must be between 1 and 65535.")
                elif key == "SSL":
                    if value.lower() not in {"true", "false"}:
                        raise ValidationError("SSL must be true or false.")
                else:
                    raise ValidationError("Only RHOST/RHOSTS, RPORT and SSL options are supported.")
                commands.append(f"set {key} {value}")
            if not has_target:
                raise ValidationError("Provide RHOST or RHOSTS with a single host or CIDR.")
        except ValidationError as exc:
            return f"Error: {exc}"
        commands.extend(["set THREADS 1", "run", "exit -y"])
        return await run_cmd(["msfconsole", "-q", "-x", "; ".join(commands)], timeout=600)
