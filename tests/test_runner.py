import asyncio
import os
import sys

import pytest

from kali_mcp.config import ServerConfig
from kali_mcp.runner import _OutputBuffer, run_cmd, strip_ansi, truncate_output


def execute(code, **kwargs):
    return asyncio.run(run_cmd([sys.executable, "-c", code], **kwargs))


def test_output_and_exit_code():
    output = execute("import sys; print('result'); print('warning', file=sys.stderr); sys.exit(2)")
    assert "result" in output and "warning" in output and "Exit code: 2" in output


def test_empty_output():
    assert "successfully with no output" in execute("pass")
    assert "code 3" in execute("import sys; sys.exit(3)")


def test_stdin_is_closed():
    assert execute("import sys; print(repr(sys.stdin.read()))") == "''"


def test_spawn_oserror(monkeypatch):
    async def failed_spawn(*args, **kwargs):
        raise OSError("test launch failure")
    monkeypatch.setattr(asyncio, "create_subprocess_exec", failed_spawn)
    assert "test launch failure" in execute("pass")


def test_no_command_and_missing_binary():
    assert "No command" in asyncio.run(run_cmd([]))
    output = asyncio.run(run_cmd(["kali-mcp-nonexistent-test-tool"], config=ServerConfig(image_variant="slim")))
    assert ":slim" in output and ":latest" in output


def test_ansi_and_invalid_utf8():
    assert strip_ansi("\x1b[31mred\x1b[0m\r\n") == "red\n"
    assert strip_ansi("first\rfinal") == "final"
    assert "\x1b" not in execute("print('\\x1b[32mok\\x1b[0m')")
    assert "�" in execute("import sys; sys.stdout.buffer.write(b'\\xff')")


def test_large_output_bounded():
    output = execute("print('HEAD' + 'x' * 1000000 + 'TAIL')", max_output_chars=1000)
    assert "HEAD" in output and "TAIL" in output and "truncated" in output
    assert len(output) < 1400
    buffer = _OutputBuffer(100)
    for _ in range(100):
        buffer.append("x" * 10000)
    assert len(buffer.head) + len(buffer.tail) <= 100
    assert "truncated" in truncate_output("x" * 200, 100)


def test_timeout_retains_partial_output():
    output = execute("import time; print('before timeout', flush=True); time.sleep(30)", timeout=0.1)
    assert "timed out" in output and "before timeout" in output


def test_async_commands_overlap():
    async def scenario():
        results = await asyncio.gather(*[
            run_cmd([sys.executable, "-c", "import time; time.sleep(0.1); print('ok')"])
            for _ in range(3)
        ])
        assert all(result == "ok" for result in results)
    asyncio.run(scenario())


@pytest.mark.skipif(os.name != "posix", reason="POSIX process groups")
def test_cancellation_reaps_process(tmp_path):
    async def scenario():
        pid_path = tmp_path / "pid"
        code = f"import os, time; from pathlib import Path; Path({str(pid_path)!r}).write_text(str(os.getpid())); time.sleep(30)"
        task = asyncio.create_task(run_cmd([sys.executable, "-c", code]))
        for _ in range(200):
            if pid_path.exists():
                break
            await asyncio.sleep(0.01)
        assert pid_path.exists()
        pid = int(pid_path.read_text())
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        with pytest.raises(ProcessLookupError):
            os.kill(pid, 0)
    asyncio.run(scenario())
