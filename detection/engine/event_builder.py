"""Detection Event Builder: turns a detector's result into the official event.

Detectors only decide WHAT they found (type, severity, confidence, evidence).
The builder adds the event_id and the detection time, and checks the result
against the "Detection Event" format of docs/data_contract.md.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone

from models import Detection, DetectionEvent


def utc_now() -> datetime:
    """Current UTC time, rounded to whole seconds (like the contract's example)."""
    return datetime.now(timezone.utc).replace(microsecond=0)


class EventBuilder:
    def __init__(self, clock: Callable[[], datetime] = utc_now, id_prefix: str = "event") -> None:
        self._clock = clock
        self._prefix = id_prefix
        self._counter = 0

    def build(self, detection: Detection) -> DetectionEvent:
        """Create one event. event_id is unique per builder: event_000001, event_000002, ..."""
        self._counter += 1
        return DetectionEvent(
            event_id=f"{self._prefix}_{self._counter:06d}",
            detector_id=detection.detector_id,
            attack_type=detection.attack_type,
            severity=detection.severity,
            confidence=detection.confidence,
            detected_at=self._clock(),
            sensor_ids=detection.sensor_ids,
            evidence=detection.evidence,
        )

    def build_all(self, detections: list[Detection]) -> list[DetectionEvent]:
        return [self.build(detection) for detection in detections]
