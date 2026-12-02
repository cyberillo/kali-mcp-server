"""Async command execution engine with ANSI stripping, timeouts, and output truncation."""

from __future__ import annotations

import asyncio
import codecs
import os
import re
import shutil
import signal

from kali_mcp.config import ServerConfig, get_config

_ANSI_ESCAPE_RE = re.compile(
    r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|[@-Z\\-_])"
)


def strip_ansi(text: str) -> str:
    """Remove ANSI terminal escape sequences and normalize carriage returns."""
    cleaned = _ANSI_ESCAPE_RE.sub("", text)
    cleaned = cleaned.replace("\r\n", "\n")
    # Collapse carriage-return progress bar updates to the final segment per line.
    if "\r" in cleaned:
        cleaned = "\n".join(line.split("\r")[-1] for line in cleaned.split("\n"))
    return cleaned


def truncate_output(text: str, max_chars: int) -> str:
    """Truncate oversized output while preserving both the beginning and ending summary."""
    if max_chars <= 0 or len(text) <= max_chars:
        return text

    head_len = int(max_chars * 0.65)
    tail_len = max_chars - head_len
    omitted = len(text) - max_chars
    marker = (
        f"\n\n... [output truncated: omitted {omitted:,} of {len(text):,} characters; "
        f"increase KALI_MCP_MAX_OUTPUT_CHARS to view more] ...\n\n"
    )
    if tail_len <= 0:
        return text[:head_len] + marker
    return text[:head_len] + marker + text[-tail_len:]


class _OutputBuffer:
    """Keep bounded head/tail text while continuing to drain the subprocess pipe."""

    def __init__(self, limit: int):
        self.limit = limit
        self.head = ""
        self.tail = ""
        self.total = 0

    def append(self, text: str) -> None:
        self.total += len(text)
        if self.limit <= 0:
            self.head += text
            return
        head_limit = int(self.limit * 0.65)
        needed = max(0, head_limit - len(self.head))
        self.head += text[:needed]
        self.tail = (self.tail + text[needed:])[-(self.limit - head_limit):]

    def render(self) -> str:
        if self.limit <= 0 or self.total <= self.limit:
            return strip_ansi(self.head + self.tail)
        return strip_ansi(self.head) + (
            f"\n... [output truncated: omitted {self.total - self.limit:,} characters; "
            "increase KALI_MCP_MAX_OUTPUT_CHARS to view more] ...\n"
        ) + strip_ansi(self.tail)


async def _drain(stream: asyncio.StreamReader, buffer: _OutputBuffer) -> None:
    decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    while chunk := await stream.read(8192):
        buffer.append(decoder.decode(chunk))
    buffer.append(decoder.decode(b"", final=True))


def _kill_process(proc: asyncio.subprocess.Process) -> None:
    try:
        if os.name == "posix":
            os.killpg(proc.pid, signal.SIGKILL)
        else:
            proc.kill()
    except ProcessLookupError:
        pass


async def run_cmd(
    command: list[str],
    *,
    timeout: int | None = None,
    max_output_chars: int | None = None,
    config: ServerConfig | None = None,
) -> str:
    """Execute an external binary asynchronously without shell interpolation."""
    if not command:
        return "Error: No command specified."

    cfg = config or get_config()
    effective_timeout = timeout if timeout is not None else cfg.default_timeout
    effective_max_chars = max_output_chars if max_output_chars is not None else cfg.max_output_chars

    binary = command[0]
    if shutil.which(binary) is None:
        variant_hint = ""
        if cfg.image_variant == "slim":
            variant_hint = (
                " You are running the ':slim' image — pull 'cyberillo/kali-mcp-server:latest' "
                "for the full Kali toolkit."
            )
        return f"Error: Tool '{binary}' is not installed or not in PATH.{variant_hint}"

    proc: asyncio.subprocess.Process | None = None
    out_buffer = _OutputBuffer(effective_max_chars)
    err_buffer = _OutputBuffer(effective_max_chars)
    readers = None
    try:
        proc = await asyncio.create_subprocess_exec(
            *command,
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            start_new_session=(os.name == "posix"),
        )
        readers = asyncio.gather(
            _drain(proc.stdout, out_buffer), _drain(proc.stderr, err_buffer), proc.wait()
        )
        await asyncio.wait_for(
            asyncio.shield(readers),
            timeout=effective_timeout,
        )
    except asyncio.TimeoutError:
        partial = ""
        if proc is not None:
            _kill_process(proc)
            try:
                await asyncio.wait_for(readers, timeout=5)
                partial_raw = out_buffer.render()
                err_raw = err_buffer.render()
                combined_partial = strip_ansi(
                    partial_raw + (f"\n{err_raw}" if err_raw.strip() else "")
                ).strip()
                if combined_partial:
                    partial = "\n\n[Partial output before timeout]:\n" + truncate_output(
                        combined_partial, effective_max_chars
                    )
            except Exception:
                pass
        return f"Error: Command '{binary}' timed out after {effective_timeout} seconds.{partial}"
    except asyncio.CancelledError:
        if proc is not None:
            try:
                _kill_process(proc)
                if readers is not None:
                    await asyncio.wait_for(readers, timeout=5)
                else:
                    await proc.wait()
            except Exception:
                pass
        raise
    except OSError as exc:
        return f"Error executing '{binary}': {exc}"

    stdout_text = out_buffer.render()
    stderr_text = err_buffer.render()

    parts: list[str] = []
    if stdout_text.strip():
        parts.append(stdout_text.rstrip())
    if stderr_text.strip():
        parts.append(f"[Standard Error/Warnings]:\n{stderr_text.rstrip()}")

    if not parts:
        if proc.returncode and proc.returncode != 0:
            return f"[Command '{binary}' exited with code {proc.returncode} and produced no output]"
        return "[Command executed successfully with no output]"

    output = "\n\n".join(parts)
    if proc.returncode and proc.returncode != 0:
        output += f"\n\n[Exit code: {proc.returncode}]"

    return truncate_output(output, effective_max_chars)
