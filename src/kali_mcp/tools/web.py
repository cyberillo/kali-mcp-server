"""Web inventory and vulnerability checks for explicitly authorized sites."""

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from kali_mcp.runner import run_cmd
from kali_mcp.validation import ValidationError, parse_sqlmap_params, validate_url, validate_wordlist

COMMON_WORDLIST = "/usr/share/wordlists/dirb/common.txt"
_WEB_CHECK = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True)


def register_web_tools(mcp: FastMCP) -> None:
    @mcp.tool(annotations=_WEB_CHECK)
    async def nikto_scan(target_url: str) -> str:
        """Check an authorized web server for common configuration weaknesses."""
        try:
            url = validate_url(target_url)
        except ValidationError as exc:
            return f"Error: {exc}"
        return await run_cmd(["nikto", "-h", url, "-Tuning", "123"], timeout=600)

    @mcp.tool(annotations=_WEB_CHECK)
    async def gobuster_dir(target_url: str, wordlist: str = COMMON_WORDLIST) -> str:
        """Inventory web paths on an authorized site using a local wordlist."""
        try:
            url, words = validate_url(target_url), validate_wordlist(wordlist)
        except ValidationError as exc:
            return f"Error: {exc}"
        return await run_cmd(["gobuster", "dir", "-u", url, "-w", words, "-q", "-t", "4"], timeout=600)

    @mcp.tool(annotations=_WEB_CHECK)
    async def dirb_scan(target_url: str, wordlist: str = COMMON_WORDLIST) -> str:
        """Inventory web content on an authorized site."""
        try:
            url, words = validate_url(target_url), validate_wordlist(wordlist)
        except ValidationError as exc:
            return f"Error: {exc}"
        return await run_cmd(["dirb", url, words, "-S"], timeout=600)

    @mcp.tool(annotations=_WEB_CHECK)
    async def ffuf_scan(target_url: str, wordlist: str = COMMON_WORDLIST) -> str:
        """Check authorized URL paths or parameters; include FUZZ in the path/query."""
        try:
            url = validate_url(target_url, require_fuzz=True)
            words = validate_wordlist(wordlist)
        except ValidationError as exc:
            return f"Error: {exc}"
        return await run_cmd(["ffuf", "-u", url, "-w", words, "-s", "-t", "4"], timeout=600)

    @mcp.tool(annotations=_WEB_CHECK)
    async def wfuzz_scan(target_url: str, wordlist: str = COMMON_WORDLIST) -> str:
        """Check authorized URL paths or parameters with a local wordlist."""
        try:
            url = validate_url(target_url, require_fuzz=True)
            words = validate_wordlist(wordlist)
            if "," in words:
                raise ValidationError("Wfuzz wordlist paths cannot contain commas.")
        except ValidationError as exc:
            return f"Error: {exc}"
        return await run_cmd(["wfuzz", "-z", f"file,{words}", "--hc", "404", "-t", "4", url], timeout=600)

    @mcp.tool(annotations=_WEB_CHECK)
    async def sqlmap_scan(target_url: str, params: str = "--batch") -> str:
        """Perform authorized SQL injection detection only; no extraction or system access."""
        try:
            url = validate_url(target_url)
            flags = parse_sqlmap_params(params)
        except ValidationError as exc:
            return f"Error: {exc}"
        return await run_cmd(["sqlmap", "-u", url, "--batch", "--disable-coloring", *flags], timeout=300)

    @mcp.tool(annotations=_WEB_CHECK)
    async def wpscan_enum(target_url: str) -> str:
        """Inventory WordPress plugins on an authorized site; token may be supplied via WPSCAN_API_TOKEN."""
        try:
            url = validate_url(target_url)
        except ValidationError as exc:
            return f"Error: {exc}"
        # WPScan reads WPSCAN_API_TOKEN from the inherited environment.
        return await run_cmd(["wpscan", "--url", url, "--enumerate", "vp", "--no-banner", "--no-color"], timeout=600)
