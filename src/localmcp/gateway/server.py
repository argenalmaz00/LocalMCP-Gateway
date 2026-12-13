from __future__ import annotations

import asyncio
import hmac
import logging

import websockets
from pydantic import ValidationError

from ..common.models import ClientInfo
from ..common.protocol import decode, encode
from ..common.errors import AuthenticationError
from .registry import Registry
from .router import Router

log=logging.getLogger(__name__)


class GatewayServer:
    def __init__(self, host="127.0.0.1", port=8765, token="", request_timeout=60, allowed_clients=None, ssl_context=None):
        self.host=host; self.port=port; self.token=token; self.request_timeout=request_timeout
        self.allowed_clients=set(allowed_clients or []); self.ssl_context=ssl_context
        self.registry=Registry(); self.router=Router(self.registry,request_timeout); self.server=None

    async def _handler(self, ws):
        computer_id=None; authenticated=False
        try:
            auth=ws.request.headers.get("Authorization","")
            supplied=auth.removeprefix("Bearer ")
            if self.token and not hmac.compare_digest(supplied,self.token): raise AuthenticationError("invalid bearer token")
            authenticated=True
            async for raw in ws:
                try: msg=decode(raw)
                except ValueError as exc:
                    await ws.send(encode({"type":"error","success":False,"error":{"code":"invalid_message","message":str(exc)}})); continue
                if msg["type"]=="register":
                    info=ClientInfo.model_validate(msg.get("arguments",{}))
                    if self.allowed_clients and info.computer_id not in self.allowed_clients: raise AuthenticationError("computer_id is not allowlisted")
                    await self.registry.add(info,ws); computer_id=info.computer_id
                    await ws.send(encode({"type":"registered","request_id":msg["request_id"],"computer_id":computer_id,"success":True}))
                    log.info("client registered: %s (%s)",info.name,info.computer_id)
                elif not authenticated: raise AuthenticationError("authentication required")
                elif msg["type"] in ("response","error","stream_chunk","stream_end"):
                    self.router.deliver(msg)
                elif msg["type"]=="request":
                    await self._bridge_request(ws,msg)
                elif msg["type"]=="heartbeat":
                    await ws.send(encode({"type":"heartbeat","request_id":msg["request_id"],"success":True}))
        except (AuthenticationError,ValidationError,ValueError) as exc:
            log.warning("connection rejected or invalid: %s",exc)
            try: await ws.send(encode({"type":"error","success":False,"error":{"code":"authentication_failed","message":str(exc)}}))
            except Exception: pass
            await ws.close(code=4401,reason="authentication or registration failed")
        except websockets.ConnectionClosed: pass
        except Exception: log.exception("client handler failed")
        finally:
            if computer_id: await self.registry.remove(computer_id,ws)

    async def _bridge_request(self, ws, msg):
        """Authenticated MCP bridge requests share the same token-protected listener."""
        tool=msg.get("tool"); args=msg.get("arguments",{})
        try:
            if tool=="list_computers": result={"computers":await self.registry.list()}
            elif tool in ("get_computer_info","get_computer_status","list_computer_tools"):
                rec=await self.registry.resolve(args["computer"])
                result=rec.info.model_dump(mode="json")
                if tool=="get_computer_status": result={"computer_id":rec.info.computer_id,"name":rec.info.name,"status":"online","last_seen":rec.info.last_seen.isoformat()}
                if tool=="list_computer_tools": result={"computer_id":rec.info.computer_id,"tools":rec.info.tools}
            else:
                computer=args.pop("computer",None)
                if not computer: raise ValueError("computer is required")
                result=await self.router.call(computer,tool,args)
            response={"type":"response","request_id":msg["request_id"],"success":True,"result":result}
        except Exception as exc:
            response={"type":"response","request_id":msg["request_id"],"success":False,"error":{"code":type(exc).__name__.lower(),"message":str(exc)}}
        await ws.send(encode(response))

    async def start(self):
        self.server=await websockets.serve(self._handler,self.host,self.port,ssl=self.ssl_context,max_size=1_048_576,ping_interval=20,ping_timeout=20)
        log.info("gateway listening on %s:%s",self.host,self.port)
        return self.server

    async def close(self):
        if self.server: self.server.close(); await self.server.wait_closed()

