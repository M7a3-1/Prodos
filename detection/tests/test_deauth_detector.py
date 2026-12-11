"""Tests for the Deauth Detector.

Run from the project root:  python -m pytest
"""

import json
from pathlib import Path

import pytest

from detectors.deauth_detector import DeauthDetector
from ingestion import BatchParser, FileInputAdapter
from models import FrameBatch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_FOLDERS = ["sample_data", "test_data"]

VENUE = "AA:BB:CC:DD:EE:FF"
OTHER = "AA:BB:CC:DD:EE:11"
CLIENT = "11:22:33:44:55:66"


# ------------------------------------------------------------ batch builders


def make_batch(n, floods=None, boot="boot_001", sensor="ESP32_01"):
    """Build batch number n (one second of data).

    floods: {source_mac: number_of_deauth_frames_in_this_batch}
    Every batch also holds one normal beacon so it always has a timestamp.
    """
    base = 120_000 + n * 1000
    frames = [
        {
            "timestamp_ms": base,
            "frame_type": 0, "frame_subtype": 8,
            "addr1": "FF:FF:FF:FF:FF:FF", "addr2": VENUE, "addr3": VENUE,
            "rssi": -50, "channel": 6, "ssid": "Cafe_WiFi",
        }
    ]
    for source, count in (floods or {}).items():
        for i in range(count):
            frames.append(
                {
                    "timestamp_ms": base + 50 + int(i * 900 / max(count, 1)),
                    "frame_type": 0, "frame_subtype": 12,
                    "addr1": CLIENT, "addr2": source, "addr3": source,
                    "rssi": -40, "channel": 6, "ssid": None,
                }
            )
    return FrameBatch.model_validate(
        {
            "schema_version": "1.0",
            "sensor_id": sensor,
            "boot_id": boot,
            "batch_id": f"batch_{n + 1:06d}",
            "frames": frames,
        }
    )


def run(detector, batches):
    """Feed batches in order; return a list of (batch_number, detection)."""
    found = []
    for n, batch in enumerate(batches):
        for detection in detector.process(batch):
            found.append((n, detection))
    return found


# ------------------------------------------------------------- unit behaviour


def test_one_normal_deauth_is_ignored():
    batches = [make_batch(n, {VENUE: 1} if n == 3 else None) for n in range(10)]
    assert run(DeauthDetector(), batches) == []


def test_short_burst_below_minimum_is_ignored():
    # 10 frames in under a second is a rate of 10/s, but far too few frames to call it a flood.
    batches = [make_batch(n, {VENUE: 10} if n == 2 else None) for n in range(10)]
    assert run(DeauthDetector(), batches) == []


def test_flood_is_detected_once_when_it_starts():
    batches = [make_batch(n, {VENUE: 35} if n >= 3 else None) for n in range(13)]
    found = run(DeauthDetector(), batches)

    assert len(found) == 1
    n, detection = found[0]
    assert n == 3  # raised in the very first batch of the flood
    assert detection.detector_id == "deauth_detector"
    assert detection.attack_type == "deauthentication_flood"
    assert detection.sensor_ids == ["ESP32_01"]
    assert 1 <= detection.severity <= 10
    assert 0.0 <= detection.confidence <= 1.0
    assert detection.batch_id == "batch_000004"
    assert set(detection.evidence) == {
        "source_mac", "bssid", "window_seconds", "observed_frame_count", "description",
    }
    assert detection.evidence["source_mac"] == VENUE
    assert detection.evidence["bssid"] == VENUE
    assert detection.evidence["window_seconds"] == 5


def test_stronger_flood_gets_higher_severity_and_confidence():
    weak = run(DeauthDetector(), [make_batch(0, {VENUE: 32})])[0][1]
    strong = run(DeauthDetector(), [make_batch(0, {VENUE: 120})])[0][1]
    assert strong.severity > weak.severity
    assert strong.confidence > weak.confidence


def test_new_flood_after_silence_is_a_new_detection():
    batches = []
    for n in range(16):
        flooding = n < 3 or n >= 13  # flood, 10 quiet seconds, flood again
        batches.append(make_batch(n, {VENUE: 35} if flooding else None))
    found = run(DeauthDetector(), batches)
    assert [n for n, _ in found] == [0, 13]


def test_two_sources_are_reported_separately():
    found = run(DeauthDetector(), [make_batch(0, {VENUE: 35, OTHER: 35})])
    assert len(found) == 2
    assert {d.evidence["source_mac"] for _, d in found} == {VENUE, OTHER}


def test_sensor_restart_resets_the_state():
    first = [make_batch(n, {VENUE: 35}, boot="boot_001") for n in range(3)]
    second = [make_batch(n, {VENUE: 35}, boot="boot_002") for n in range(3)]
    found = run(DeauthDetector(), first + second)
    assert len(found) == 2


def test_reset_forgets_everything():
    detector = DeauthDetector()
    assert len(run(detector, [make_batch(0, {VENUE: 35})])) == 1
    detector.reset()
    assert len(run(detector, [make_batch(0, {VENUE: 35})])) == 1


# --------------------------------------------------- the synthetic datasets


def run_dataset(path):
    parser = BatchParser()
    detector = DeauthDetector()
    found = []
    for batch in parser.parse_stream(FileInputAdapter(path)):
        number = int(batch.batch_id.split("_")[1])
        for detection in detector.process(batch):
            found.append((number, detection))
    assert parser.rejected == 0
    return found


def dataset_path(folder, name):
    path = PROJECT_ROOT / "datasets" / folder / f"{name}.jsonl"
    if not path.is_file():
        pytest.skip(f"{path} not found; run: python -m simulator.scenarios")
    return path


def deauth_windows(folder, name):
    labels = json.loads((PROJECT_ROOT / "datasets" / folder / f"{name}_labels.json").read_text())
    return [
        (int(a["start_batch"].split("_")[1]), int(a["end_batch"].split("_")[1]))
        for a in labels["attacks"]
        if a["attack_type"] == "deauthentication_flood"
    ]


@pytest.mark.parametrize("folder", DATASET_FOLDERS)
@pytest.mark.parametrize("name", ["normal", "evil_twin"])
def test_no_false_alarms_without_a_deauth_attack(folder, name):
    assert run_dataset(dataset_path(folder, name)) == []


@pytest.mark.parametrize("folder", DATASET_FOLDERS)
@pytest.mark.parametrize("name", ["deauth_flood", "mixed"])
def test_every_flood_is_found_quickly_and_nothing_else(folder, name):
    found = run_dataset(dataset_path(folder, name))
    windows = deauth_windows(folder, name)

    assert len(found) == len(windows)
    for (start, end), (number, detection) in zip(windows, found):
        assert start <= number <= start + 2, "flood must be found within 3 seconds of starting"
        assert number <= end
        assert detection.attack_type == "deauthentication_flood"
