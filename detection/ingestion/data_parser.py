"""Parser & Validator: turns raw messages into valid FrameBatch objects.

A bad message never stops the engine. It is rejected, counted, and its reason
is kept, then processing continues with the next message.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable, Iterator
from typing import Any

from pydantic import ValidationError

from models import FrameBatch

logger = logging.getLogger(__name__)

MAX_ERRORS_KEPT = 100  # do not let the error list grow forever


class ParseError(ValueError):
    """Raised when a raw message is not a valid frame batch."""


def _summarize(error: ValidationError, limit: int = 3) -> str:
    """Short, readable reason from a pydantic error."""
    parts = []
    for item in error.errors()[:limit]:
        where = ".".join(str(p) for p in item["loc"]) or "batch"
        parts.append(f"{where}: {item['msg']}")
    extra = len(error.errors()) - limit
    if extra > 0:
        parts.append(f"(+{extra} more problems)")
    return "; ".join(parts)


def parse_batch(raw: str | bytes | bytearray | dict[str, Any]) -> FrameBatch:
    """Parse and validate one raw message. Raises ParseError if it is not valid."""
    if isinstance(raw, (str, bytes, bytearray)):
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ParseError(f"Invalid JSON: {exc.msg} (position {exc.pos})") from exc
    elif isinstance(raw, dict):
        data = raw
    else:
        raise ParseError(f"Unsupported input type: {type(raw).__name__}")

    try:
        return FrameBatch.model_validate(data)
    except ValidationError as exc:
        raise ParseError(_summarize(exc)) from exc


class BatchParser:
    """Parses a stream of raw messages and keeps simple counters."""

    def __init__(self) -> None:
        self.received = 0
        self.valid = 0
        self.rejected = 0
        self.errors: list[str] = []

    def parse(self, raw: str | bytes | bytearray | dict[str, Any]) -> FrameBatch | None:
        """Return a FrameBatch, or None if the message was rejected."""
        self.received += 1
        try:
            batch = parse_batch(raw)
        except ParseError as exc:
            self.rejected += 1
            message = f"message {self.received}: {exc}"
            if len(self.errors) < MAX_ERRORS_KEPT:
                self.errors.append(message)
            logger.warning("Rejected %s", message)
            return None
        self.valid += 1
        return batch

    def parse_stream(self, raw_messages: Iterable[str]) -> Iterator[FrameBatch]:
        """Yield only the valid batches; rejected ones are counted and skipped."""
        for raw in raw_messages:
            batch = self.parse(raw)
            if batch is not None:
                yield batch

    def summary(self) -> dict[str, int]:
        return {"received": self.received, "valid": self.valid, "rejected": self.rejected}
