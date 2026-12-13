import asyncio
import json
import os
import sys
import pytest
import websockets
from mcp import Client
from mcp.client.stdio import StdioServerParameters
from localmcp.gateway.server import GatewayServer
from localmcp.client.connection import Worker
from localmcp.common.protocol import encode, decode

@pytest.mark.asyncio
async def test_gateway_worker_roundtrip():
    server=GatewayServer("127.0.0.1",0,"secret",5)
    srv=await server.start(); port=srv.sockets[0].getsockname()[1]
    worker=Worker(f"ws://127.0.0.1:{port}",{"client":{"id":"test-pc","name":"Test"}},"secret")
    worker2=Worker(f"ws://127.0.0.1:{port}",{"client":{"id":"test-pc-2","name":"Test 2"}},"secret")
    task=asyncio.create_task(worker.run()); task2=asyncio.create_task(worker2.run())
    try:
        for _ in range(100):
            if len(await server.registry.list())==2: break
            await asyncio.sleep(.02)
        assert len(await server.registry.list())==2
        a,b=await asyncio.gather(server.router.call("Test","execute_command",{"command":"echo Hello","timeout":5}),
                                 server.router.call("test-pc-2","execute_command",{"command":"echo Second","timeout":5}))
        assert a["exit_code"]==0 and "Hello" in a["stdout"]
        assert b["exit_code"]==0 and "Second" in b["stdout"]
    finally:
        task.cancel(); task2.cancel(); await asyncio.gather(task,task2,return_exceptions=True); await server.close()

@pytest.mark.asyncio
async def test_invalid_token_rejected():
    server=GatewayServer("127.0.0.1",0,"secret")
    srv=await server.start(); port=srv.sockets[0].getsockname()[1]
    try:
        async with websockets.connect(f"ws://127.0.0.1:{port}",additional_headers={"Authorization":"Bearer wrong"}) as ws:
            response=decode(await ws.recv())
            assert response["success"] is False
            assert response["error"]["code"]=="authentication_failed"
    finally: await server.close()

@pytest.mark.asyncio
async def test_worker_connects_without_token():
    server=GatewayServer("127.0.0.1",0,"")
    srv=await server.start(); port=srv.sockets[0].getsockname()[1]
    worker=Worker(f"ws://127.0.0.1:{port}",{"client":{"id":"open-client"}},"")
    task=asyncio.create_task(worker.run())
    try:
        for _ in range(100):
            if await server.registry.list(): break
            await asyncio.sleep(.02)
        assert (await server.registry.list())[0]["computer_id"]=="open-client"
    finally:
        task.cancel(); await asyncio.gather(task,return_exceptions=True); await server.close()

@pytest.mark.asyncio
async def test_mcp_stdio_end_to_end():
    server=GatewayServer("127.0.0.1",0,"stdio-secret",5)
    srv=await server.start(); port=srv.sockets[0].getsockname()[1]
    worker=Worker(f"ws://127.0.0.1:{port}",{"client":{"id":"stdio-pc","name":"stdio computer"}},"stdio-secret")
    worker_task=asyncio.create_task(worker.run())
    env=dict(os.environ); env["LOCALMCP_TOKEN"]="stdio-secret"
    params=StdioServerParameters(command=sys.executable,args=["-m","localmcp","mcp","--server",f"ws://127.0.0.1:{port}"],env=env)
    try:
        async with Client(params) as client:
            for _ in range(100):
                if await server.registry.list(): break
                await asyncio.sleep(.02)
            result=await client.call_tool("list_computers",{})
            assert "stdio-pc" in result.content[0].text
            result=await client.call_tool("execute_command",{"computer":"stdio-pc","command":"echo MCP works"})
            payload=result.structured_content or json.loads(result.content[0].text)
            assert payload["exit_code"]==0 and "MCP" in payload["stdout"] and "works" in payload["stdout"]
    finally:
        worker_task.cancel(); await asyncio.gather(worker_task,return_exceptions=True); await server.close()
