"""Validated JSON message helpers for the private WebSocket protocol."""
import json

from pydantic import ValidationError

from .models import Envelope

MAX_MESSAGE_BYTES = 1_048_576


def encode(message: dict) -> str:
    return json.dumps(message, ensure_ascii=False, separators=(",", ":"))


def decode(raw: str | bytes) -> dict:
    if len(raw) > MAX_MESSAGE_BYTES:
        raise ValueError("message exceeds 1 MiB limit")
    try:
        value = json.loads(raw)
        return Envelope.model_validate(value).model_dump(mode="json", exclude_none=True)
    except (json.JSONDecodeError, ValidationError, TypeError) as exc:
        raise ValueError(f"invalid protocol message: {exc}") from exc
