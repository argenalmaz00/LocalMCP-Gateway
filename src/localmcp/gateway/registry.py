from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone

from ..common.models import ClientInfo


@dataclass
class ClientRecord:
    info: ClientInfo
    websocket: object
    connected_at: datetime


class Registry:
    def __init__(self): self._clients: dict[str, ClientRecord] = {}; self._lock=asyncio.Lock()

    async def add(self, info: ClientInfo, websocket) -> None:
        async with self._lock:
            old=self._clients.get(info.computer_id)
            if old and old.websocket is not websocket: self._clients.pop(info.computer_id,None)
            info.status="online"; info.last_seen=datetime.now(timezone.utc)
            self._clients[info.computer_id]=ClientRecord(info,websocket,datetime.now(timezone.utc))

    async def remove(self, computer_id: str, websocket) -> None:
        async with self._lock:
            rec=self._clients.get(computer_id)
            if rec and rec.websocket is websocket:
                rec.info.status="offline"; self._clients.pop(computer_id,None)

    async def list(self) -> list[dict]:
        async with self._lock: return [r.info.model_dump(mode="json") for r in self._clients.values()]

    async def resolve(self, name_or_id: str) -> ClientRecord:
        async with self._lock:
            if name_or_id in self._clients: return self._clients[name_or_id]
            matches=[r for r in self._clients.values() if r.info.name.casefold()==name_or_id.casefold()]
            if len(matches)>1: raise ValueError(f"computer name is ambiguous: {name_or_id}")
            if not matches: raise ConnectionError(f"computer is offline or unknown: {name_or_id}")
            return matches[0]
