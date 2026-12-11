"""Input Adapter: receives raw data from the agreed source.

The adapter only *delivers* raw messages (one JSON text per batch). It does not
check them; that is the job of the Parser & Validator (data_parser.py).

Today the only source is a file of synthetic data. To read from MQTT later,
write another class that inherits InputAdapter and yields the same raw
messages. Nothing else in the engine has to change.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from pathlib import Path


class InputAdapter(ABC):
    """Base class for every data source."""

    @abstractmethod
    def read(self) -> Iterator[str]:
        """Yield raw batch messages (JSON text), one per batch."""

    def __iter__(self) -> Iterator[str]:
        return self.read()


class FileInputAdapter(InputAdapter):
    """Reads a .jsonl file: one frame batch (JSON) per line. Blank lines are skipped."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        if not self.path.is_file():
            raise FileNotFoundError(f"Input file not found: {self.path}")

    def read(self) -> Iterator[str]:
        with self.path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    yield line
