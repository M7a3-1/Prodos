"""Extracts relatable and important event details from an event into json format"""

from __future__ import annotations

import json
from app.schemas import DetectionEvent

from app.ai.event_prompt_builder.config import DEFAULT_EVENT_COMPACT

def _convertEvent(event: DetectionEvent, compact: bool) -> dict[str, object]:
    """Compact = True ignores event details to make the eventDict more compact."""
    eventDict = event.model_dump()

    if compact:
        del eventDict["details"]

    return eventDict

def extractEventInfo(event: DetectionEvent, compact: bool | None = None) -> str:
    """returns a raedy json object."""

    if compact is None:
        compact = DEFAULT_EVENT_COMPACT

    eventJson = json.dumps(_convertEvent(event, compact), ensure_ascii=False, indent=2, default=str)
    return eventJson
