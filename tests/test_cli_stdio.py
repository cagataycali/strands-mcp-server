"""End-to-end test of the strands-mcp-server command over stdio."""

import asyncio
import os
import shutil
import sys

import anyio
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

TOOL_SOURCE = '''
from strands import tool


@tool
def hello(name: str) -> str:
    """Say hello.

    Args:
        name: Who to greet
    """
    return f"Hello, {name}!"
'''


async def test_tool_calls_over_stdio(tmp_path):
    """Tools must be callable, not just listed, while the command serves stdio.

    The command runs the server inside a direct tool call, which holds the agent's lock, so
    client calls used to fail with "Direct tool call cannot be made while the agent is in the
    middle of an invocation". No model is called.
    """
    tools_dir = tmp_path / "tools"
    tools_dir.mkdir()
    (tools_dir / "hello.py").write_text(TOOL_SOURCE)

    command = shutil.which("strands-mcp-server", path=os.path.dirname(sys.executable))
    assert command, "strands-mcp-server is not installed in this environment"
    server = StdioServerParameters(command=command, args=["--cwd", str(tmp_path), "--no-agent-invocation"])

    with anyio.fail_after(60):
        async with stdio_client(server) as (read, write), ClientSession(read, write) as session:
            await session.initialize()
            assert "hello" in [tool.name for tool in (await session.list_tools()).tools]

            results = await asyncio.gather(*(session.call_tool("hello", {"name": name}) for name in ("Ada", "Bob")))

    assert [result.content[0].text for result in results] == ["Hello, Ada!", "Hello, Bob!"]
