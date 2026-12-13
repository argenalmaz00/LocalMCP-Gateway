from __future__ import annotations

import asyncio
import json
import logging
import platform
import socket
import uuid

import websockets

from ..common.protocol import decode, encode
from .dispatcher import Dispatcher
from .executor import available_shells

log=logging.getLogger(__name__)


class Worker:
    def __init__(self, address: str, config: dict, token: str):
        self.address=address; self.config=config; self.token=token
        client=config.get("client",config); hostname=socket.gethostname(); self.name=client.get("name",hostname); self.computer_id=client.get("id",hostname)
        self.dispatcher=Dispatcher(config); self.stop_event=asyncio.Event()

    def registration(self):
        from .dispatcher import BUILTIN_TOOLS
        return {"computer_id":self.computer_id,"name":self.name,"os":platform.platform(),"architecture":platform.machine(),
                "username":__import__('getpass').getuser(),"tools":sorted(self.dispatcher.allowed_tools or BUILTIN_TOOLS),"shells":available_shells()}

    async def run(self):
        delay=1; reconnect=self.config.get("connection",{}).get("auto_reconnect",True)
        while not self.stop_event.is_set():
            try:
                async with websockets.connect(self.address,additional_headers={"Authorization":f"Bearer {self.token}"},max_size=1_048_576,ping_interval=20,ping_timeout=20) as ws:
                    await ws.send(encode({"type":"register","arguments":self.registration()}))
                    response=decode(await asyncio.wait_for(ws.recv(),10))
                    if response["type"]!="registered": raise PermissionError((response.get("error") or {}).get("message","registration rejected"))
                    log.info("registered as %s",self.computer_id); delay=1
                    async for raw in ws:
                        msg=decode(raw)
                        if msg["type"]=="request": asyncio.create_task(self._handle(ws,msg))
                        elif msg["type"]=="heartbeat": continue
            except asyncio.CancelledError: raise
            except Exception as exc:
                log.warning("gateway connection lost: %s",exc)
                if not reconnect: raise
                try: await asyncio.wait_for(self.stop_event.wait(),delay)
                except asyncio.TimeoutError: pass
                delay=min(delay*2,30)

    async def _handle(self,ws,msg):
        tool=msg.get("tool", "")
        args=msg.get("arguments", {})
        log.info("[REQUEST] %s tool=%s",msg.get("request_id"),tool)
        log.info("[INPUT] %s",json.dumps(args,ensure_ascii=False,default=str))
        try:
            result=await self.dispatcher.call(tool,args)
            log.info("[OUTPUT] %s",json.dumps(result,ensure_ascii=False,default=str))
            log.info("[COMPLETE] id=%s success=true",msg.get("request_id"))
            answer={"type":"response","request_id":msg["request_id"],"computer_id":self.computer_id,"success":True,"result":result}
        except Exception as exc:
            log.exception("[REQUEST FAILED] id=%s tool=%s input=%s",msg.get("request_id"),tool,json.dumps(args,ensure_ascii=False,default=str))
            answer={"type":"response","request_id":msg["request_id"],"computer_id":self.computer_id,"success":False,
                    "error":{"code":type(exc).__name__.lower(),"message":str(exc)}}
        try: await ws.send(encode(answer))
        except websockets.ConnectionClosed: pass
