"""Run inside either image; verifies installation and stdio without security scans."""

import asyncio
import os
import shutil
from pathlib import Path

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from kali_mcp.tools.system import TOOL_BINARIES


async def main():
    tier = os.environ["KALI_MCP_IMAGE_VARIANT"]
    missing = [
        binary for binary, (_, required_tier) in TOOL_BINARIES.items()
        if (tier == "full" or required_tier == "slim") and not shutil.which(binary)
    ]
    assert not missing, missing
    assert Path("/usr/share/wordlists/dirb/common.txt").is_file()
    if tier == "full":
        assert Path("/usr/share/wordlists/rockyou.txt").is_file()
    async with stdio_client(StdioServerParameters(command="kali-mcp-server", env=dict(os.environ))) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            assert len(tools.tools) == 22
            result = await session.call_tool("list_available_tools", {})
            assert not result.isError
            assert f"Image variant: {tier}" in result.content[0].text
    print(f"{tier}: installed binaries, wordlists, and MCP stdio verified")


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(main(), timeout=120))
