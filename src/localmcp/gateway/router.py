import asyncio
import uuid

from ..common.errors import OfflineError, RequestTimeout
from ..common.protocol import encode


class Router:
    def __init__(self, registry, timeout=60): self.registry=registry; self.timeout=timeout; self.pending={}

    async def call(self, computer: str, tool: str, arguments: dict, timeout: float|None=None) -> dict:
        try: record=await self.registry.resolve(computer)
        except (ConnectionError,ValueError) as exc: raise OfflineError(str(exc)) from exc
        rid=str(uuid.uuid4()); future=asyncio.get_running_loop().create_future(); self.pending[rid]=future
        try:
            await record.websocket.send(encode({"type":"request","request_id":rid,"computer_id":record.info.computer_id,"tool":tool,"arguments":arguments}))
            msg=await asyncio.wait_for(future,timeout=timeout or self.timeout)
            if not msg.get("success"): raise RuntimeError((msg.get("error") or {}).get("message","remote tool failed"))
            return msg.get("result") or {}
        except asyncio.TimeoutError as exc: raise RequestTimeout(f"request timed out after {timeout or self.timeout}s") from exc
        finally: self.pending.pop(rid,None)

    def deliver(self, message: dict) -> None:
        future=self.pending.get(message.get("request_id"))
        if future and not future.done(): future.set_result(message)
