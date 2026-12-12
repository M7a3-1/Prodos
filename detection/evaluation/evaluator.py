"""Evaluator: runs the engine on a labeled dataset and scores the result."""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path

from detectors import Detector
from detectors.deauth_detector import DeauthDetector
from detectors.evil_twin_detector import EvilTwinDetector
from engine import Dispatcher
from evaluation.metrics import ScenarioResult, match_detections
from ingestion import BatchParser, FileInputAdapter


def batch_number(batch_id: str) -> int:
    """'batch_000061' -> 61"""
    return int(batch_id.split("_")[1])


def load_labels(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def default_detectors() -> list[Detector]:
    return [DeauthDetector(), EvilTwinDetector()]


def evaluate_scenario(
    data_path: str | Path,
    labels_path: str | Path,
    detectors: Iterable[Detector] | None = None,
) -> ScenarioResult:
    """Run the detectors over one data file and compare with its labels file."""
    labels = load_labels(labels_path)
    dispatcher = Dispatcher(detectors if detectors is not None else default_detectors())
    parser = BatchParser()

    detections: list[tuple[int, str]] = []
    for batch in parser.parse_stream(FileInputAdapter(data_path)):
        for detection in dispatcher.dispatch(batch):
            detections.append((batch_number(detection.batch_id), detection.attack_type))

    labeled = [
        {
            "attack_type": a["attack_type"],
            "start_batch": batch_number(a["start_batch"]),
            "end_batch": batch_number(a["end_batch"]),
        }
        for a in labels["attacks"]
    ]
    return match_detections(
        name=labels.get("scenario", Path(data_path).stem),
        total_batches=labels["num_batches"],
        labeled_attacks=labeled,
        detections=detections,
    )


def evaluate_folder(folder: str | Path) -> list[ScenarioResult]:
    """Evaluate every scenario in a folder (each <name>.jsonl with its <name>_labels.json)."""
    folder = Path(folder)
    results = []
    for data_path in sorted(folder.glob("*.jsonl")):
        labels_path = folder / f"{data_path.stem}_labels.json"
        if labels_path.is_file():
            results.append(evaluate_scenario(data_path, labels_path))
    return results
