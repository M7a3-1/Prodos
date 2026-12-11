"""Dispatcher: sends every valid batch to every registered detector.

If one detector crashes on a batch, the error is logged and counted, and the
other detectors still get the batch. One bad detector never stops the engine.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable

from detectors import Detector
from models import Detection, FrameBatch

logger = logging.getLogger(__name__)


class Dispatcher:
    def __init__(self, detectors: Iterable[Detector]) -> None:
        self.detectors: list[Detector] = list(detectors)
        self.errors: dict[str, int] = {}  # detector_id -> number of crashes

    def dispatch(self, batch: FrameBatch) -> list[Detection]:
        """Give the batch to every detector and collect everything they found."""
        detections: list[Detection] = []
        for detector in self.detectors:
            try:
                detections.extend(detector.process(batch))
            except Exception:  # noqa: BLE001 - a detector bug must not stop the engine
                self.errors[detector.detector_id] = self.errors.get(detector.detector_id, 0) + 1
                logger.exception("Detector %s failed on %s", detector.detector_id, batch.batch_id)
        return detections

    def reset(self) -> None:
        """Make every detector forget what it has seen."""
        for detector in self.detectors:
            detector.reset()
