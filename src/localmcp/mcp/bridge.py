"""MCP stdio server exposing typed tools backed by the local gateway."""
import asyncio
import logging
import os

import websockets

from ..common.protocol import decode, encode

log=logging.getLogger(__name__)


class GatewayConnection:
    def __init__(self, address: str, token: str=""):
        self.address=address; self.token=token; self.ws=None; self.lock=asyncio.Lock(); self.pending={}; self.reader=None

    async def connect(self):
        if self.ws and self.ws.state.name == "OPEN": return
        headers={"Authorization":f"Bearer {self.token}"} if self.token else {}
        self.ws=await websockets.connect(self.address,additional_headers=headers,max_size=1_048_576)
        self.reader=asyncio.create_task(self._read())

    async def _read(self):
        try:
            async for raw in self.ws:
                msg=decode(raw); fut=self.pending.get(msg.get("request_id"))
                if fut and not fut.done(): fut.set_result(msg)
        except Exception as exc:
            log.error("gateway connection closed: %s",exc)
            for fut in self.pending.values():
                if not fut.done(): fut.set_exception(ConnectionError(f"gateway disconnected: {exc}"))

    async def call(self, tool: str, arguments: dict):
        await self.connect(); rid=os.urandom(16).hex(); future=asyncio.get_running_loop().create_future(); self.pending[rid]=future
        try:
            await self.ws.send(encode({"type":"request","request_id":rid,"tool":tool,"arguments":arguments}))
            response=await asyncio.wait_for(future,120)
            if not response.get("success"): raise RuntimeError((response.get("error") or {}).get("message","request failed"))
            return response.get("result") or {}
        finally: self.pending.pop(rid,None)


def create_server(address: str, token: str=""):
    from mcp.server.mcpserver import MCPServer
    from .tools import register_tools
    server=MCPServer("LocalMCP-Gateway")
    register_tools(server,GatewayConnection(address,token))
    return server


def run_stdio(address: str, token: str="") -> None:
    server=create_server(address,token)
    server.run(transport="stdio")
