"""Backend Integration (temporary version).

The team's backend is not ready yet, so for now events are written to a JSONL
file (one event per line, in the data-contract format) and/or printed.

When the backend is ready, write another class that inherits EventSink and
sends the event to it (HTTP, MQTT, ...). The detectors do not change.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable
from pathlib import Path
from typing import TextIO

from models import DetectionEvent


class EventSink(ABC):
    """Where finished events go."""

    @abstractmethod
    def send(self, event: DetectionEvent) -> None:
        """Deliver one event."""

    def close(self) -> None:
        """Release resources (files, connections). Safe to call more than once."""

    def __enter__(self) -> "EventSink":
        return self

    def __exit__(self, *exc_info) -> None:
        self.close()


class FileSink(EventSink):
    """Appends events to a .jsonl file, one JSON object per line."""

    def __init__(self, path: str | Path, append: bool = False) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._file: TextIO | None = self.path.open("a" if append else "w", encoding="utf-8")

    def send(self, event: DetectionEvent) -> None:
        if self._file is None:
            raise ValueError("FileSink is closed")
        self._file.write(event.model_dump_json() + "\n")
        self._file.flush()  # an event is never lost if the program stops

    def close(self) -> None:
        if self._file is not None:
            self._file.close()
            self._file = None


class ConsoleSink(EventSink):
    """Prints a one-line summary of each event."""

    def __init__(self, stream: TextIO | None = None) -> None:
        self._stream = stream

    def send(self, event: DetectionEvent) -> None:
        import sys

        stream = self._stream or sys.stdout
        print(
            f"[{event.detected_at.isoformat()}] {event.event_id} "
            f"{event.attack_type} severity={event.severity} "
            f"confidence={event.confidence} sensors={','.join(event.sensor_ids)}",
            file=stream,
        )


class MultiSink(EventSink):
    """Sends every event to several sinks."""

    def __init__(self, sinks: Iterable[EventSink]) -> None:
        self.sinks = list(sinks)

    def send(self, event: DetectionEvent) -> None:
        for sink in self.sinks:
            sink.send(event)

    def close(self) -> None:
        for sink in self.sinks:
            sink.close()
