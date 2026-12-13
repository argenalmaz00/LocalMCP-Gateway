from __future__ import annotations

import platform
import uuid
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ClientInfo(BaseModel):
    computer_id: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=128)
    os: str = Field(default_factory=platform.platform)
    architecture: str = Field(default_factory=platform.machine)
    username: str = Field(default_factory=lambda: __import__('getpass').getuser())
    tools: list[str] = Field(default_factory=list)
    shells: list[str] = Field(default_factory=list)
    status: str = "online"
    connected_at: datetime = Field(default_factory=utcnow)
    last_seen: datetime = Field(default_factory=utcnow)


class Envelope(BaseModel):
    type: str
    request_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    computer_id: str | None = None
    tool: str | None = None
    arguments: dict[str, Any] = Field(default_factory=dict)
    success: bool | None = None
    result: Any = None
    error: dict[str, Any] | None = None

