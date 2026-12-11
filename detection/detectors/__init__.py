"""Detectors. Every detector inherits from Detector and works the same way."""

from abc import ABC, abstractmethod

from models import Detection, FrameBatch


class Detector(ABC):
    """Common interface: a batch goes in, a list of detections comes out."""

    detector_id: str

    @abstractmethod
    def process(self, batch: FrameBatch) -> list[Detection]:
        """Look at one batch. Return the detections it caused (often an empty list)."""

    def reset(self) -> None:
        """Forget everything seen so far."""
