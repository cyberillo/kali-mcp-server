"""Password policy checks for owner-supplied hashes and authorized test accounts."""

import re
import tempfile
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from kali_mcp.runner import run_cmd
from kali_mcp.validation import (
    ValidationError, validate_hash, validate_service, validate_target,
    validate_username, validate_wordlist,
)

PASSWORD_WORDLIST = "/usr/share/wordlists/rockyou.txt"
_AUDIT = ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=True)


def register_auth_tools(mcp: FastMCP) -> None:
    @mcp.tool(annotations=_AUDIT)
    async def hydra_bruteforce(target: str, service: str, user: str, wordlist: str = PASSWORD_WORDLIST) -> str:
        """Audit an explicitly authorized test account. May trigger account lockout; obtain permission first."""
        try:
            host = validate_target(target)
            protocol = validate_service(service)
            if protocol not in {"ssh", "ftp", "smb", "imap", "pop3"}:
                raise ValidationError("Supported test-account services: ssh, ftp, smb, imap, pop3.")
            username, words = validate_username(user), validate_wordlist(wordlist)
        except ValidationError as exc:
            return f"Error: {exc}"
        return await run_cmd(["hydra", "-l", username, "-P", words, "-t", "1", "-f", host, protocol], timeout=900)

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False))
    async def john_crack(hash_string: str, wordlist: str = PASSWORD_WORDLIST) -> str:
        """Audit one owner-supplied password hash with an authorized local wordlist."""
        try:
            value, words = validate_hash(hash_string), validate_wordlist(wordlist)
        except ValidationError as exc:
            return f"Error: {exc}"
        with tempfile.TemporaryDirectory(prefix="kali-mcp-john-") as directory:
            hash_path = Path(directory) / "hash.txt"
            hash_path.write_text(value + "\n", encoding="utf-8")
            pot = str(Path(directory) / "audit.pot")
            result = await run_cmd(["john", f"--wordlist={words}", f"--pot={pot}", str(hash_path)], timeout=900)
            shown = await run_cmd(["john", "--show", f"--pot={pot}", str(hash_path)], timeout=30)
            return result + "\n\n[Hash audit results]:\n" + shown

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False))
    async def hashcat_crack(hash_string: str, hash_type: str = "0", wordlist: str = PASSWORD_WORDLIST) -> str:
        """Audit one owner-supplied password hash; requires a supported compute device."""
        try:
            value, words = validate_hash(hash_string), validate_wordlist(wordlist)
            if not re.fullmatch(r"[0-9]{1,6}", hash_type):
                raise ValidationError("hash_type must be a numeric Hashcat mode.")
        except ValidationError as exc:
            return f"Error: {exc}"
        with tempfile.TemporaryDirectory(prefix="kali-mcp-hashcat-") as directory:
            hash_path = Path(directory) / "hash.txt"
            hash_path.write_text(value + "\n", encoding="utf-8")
            return await run_cmd([
                "hashcat", "-m", hash_type, "-a", "0", str(hash_path), words,
                "--potfile-disable", "--restore-disable", "--quiet",
            ], timeout=900)
