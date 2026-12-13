import pytest
import json
from mcp import Client
from mcp.server.mcpserver import MCPServer
from localmcp.mcp.tools import register_tools

class FakeGateway:
    async def call(self, tool, arguments):
        return {"tool":tool,"arguments":arguments}

@pytest.mark.asyncio
async def test_official_mcp_sdk_lists_and_calls_tools():
    server=MCPServer("LocalMCP test")
    register_tools(server,FakeGateway())
    async with Client(server) as client:
        tools=await client.list_tools()
        names={tool.name for tool in tools.tools}
        assert {"list_computers","execute_command","start_process","read_process_output"} <= names
        result=await client.call_tool("execute_command",{"computer":"workstation","command":"echo ok"})
        payload=result.structured_content or json.loads(result.content[0].text)
        assert payload["tool"]=="execute_command"
        assert payload["arguments"]["computer"]=="workstation"
