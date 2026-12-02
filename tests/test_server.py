import asyncio
import sys
from pathlib import Path

import pytest

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
from starlette.testclient import TestClient

from kali_mcp import server


def test_stdio_protocol():
    async def scenario():
        launcher = Path(__file__).resolve().parents[1] / "kali-mcp-server.py"
        params = StdioServerParameters(command=sys.executable, args=[str(launcher)])
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                assert len(tools.tools) == 22
                result = await session.call_tool("list_available_tools", {})
                assert not result.isError
                assert "Kali Linux MCP Server v0.2.0" in result.content[0].text
    asyncio.run(asyncio.wait_for(scenario(), timeout=15))


def test_http_cli(monkeypatch):
    calls = []

    class StubServer:
        def run(self, **kwargs):
            calls.append(kwargs)

    def factory(host, port):
        calls.append((host, port))
        return StubServer()

    monkeypatch.setattr(server, "create_server", factory)
    monkeypatch.setattr(sys, "argv", ["kali-mcp-server", "--transport", "streamable-http", "--host", "127.0.0.1", "--port", "9000"])
    server.main()
    assert calls == [("127.0.0.1", 9000), {"transport": "streamable-http"}]


def test_http_initialize():
    app = server.create_server().streamable_http_app()
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        response = client.post(
            "/mcp", headers={"Accept": "application/json, text/event-stream"},
            json={
                "jsonrpc": "2.0", "id": 1, "method": "initialize",
                "params": {
                    "protocolVersion": "2025-06-18", "capabilities": {},
                    "clientInfo": {"name": "test", "version": "1"},
                },
            },
        )
        assert response.status_code == 200
        assert "serverInfo" in response.text and "KaliLinuxMCP" in response.text


def test_invalid_cli_port(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["kali-mcp-server", "--port", "0"])
    with pytest.raises(SystemExit) as exc:
        server.main()
    assert exc.value.code == 2
