"""Tests for the Evil Twin Detector.

Run from the project root:  python -m pytest
"""

import json
from pathlib import Path

import pytest

from config import EvilTwinConfig, KnownNetwork
from detectors.evil_twin_detector import EvilTwinDetector
from ingestion import BatchParser, FileInputAdapter
from models import FrameBatch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_FOLDERS = ["sample_data", "test_data"]

VENUE = "AA:BB:CC:DD:EE:FF"  # the real access point (in the baseline)
ROGUE = "AA:BB:CC:DD:EE:99"
ROGUE2 = "AA:BB:CC:DD:EE:98"
NEIGHBOR = "B8:27:EB:11:22:33"


# ------------------------------------------------------------ batch builders


def beacon(bssid, ssid, rssi, channel, count=10, subtype=8):
    return {"bssid": bssid, "ssid": ssid, "rssi": rssi, "channel": channel, "count": count, "subtype": subtype}


def make_batch(n, extras=(), legit=True, boot="boot_001", sensor="ESP32_01"):
    """Build batch number n (one second of data).

    The real venue network is heard in every batch (unless legit=False);
    `extras` are additional beacon groups made with beacon().
    """
    base = 120_000 + n * 1000
    groups = list(extras)
    if legit:
        groups.insert(0, beacon(VENUE, "Cafe_WiFi", -50, 6, count=3))

    frames = []
    for group in groups:
        for i in range(group["count"]):
            frames.append(
                {
                    "timestamp_ms": base + 10 + int(i * 900 / group["count"]),
                    "frame_type": 0, "frame_subtype": group["subtype"],
                    "addr1": "FF:FF:FF:FF:FF:FF", "addr2": group["bssid"], "addr3": group["bssid"],
                    "rssi": group["rssi"], "channel": group["channel"], "ssid": group["ssid"],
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


def test_real_network_alone_is_fine():
    assert run(EvilTwinDetector(), [make_batch(n) for n in range(10)]) == []


def test_neighbour_networks_are_ignored():
    neighbour = beacon(NEIGHBOR, "Neighbor_Net", -72, 1)
    assert run(EvilTwinDetector(), [make_batch(n, [neighbour]) for n in range(10)]) == []


def test_fake_copy_of_the_network_is_detected_once():
    rogue = beacon(ROGUE, "Cafe_WiFi", -40, 11)
    batches = [make_batch(n, [rogue] if n >= 3 else []) for n in range(13)]
    found = run(EvilTwinDetector(), batches)

    assert len(found) == 1
    n, detection = found[0]
    assert n == 3  # raised in the very first batch where the fake appears
    assert detection.detector_id == "evil_twin_detector"
    assert detection.attack_type == "evil_twin"
    assert detection.sensor_ids == ["ESP32_01"]
    assert 1 <= detection.severity <= 10
    assert 0.0 <= detection.confidence <= 1.0
    assert detection.batch_id == "batch_000004"
    assert set(detection.evidence) == {"ssid", "suspect_bssid", "known_bssids", "suspect_rssi", "description"}
    assert detection.evidence["ssid"] == "Cafe_WiFi"
    assert detection.evidence["suspect_bssid"] == ROGUE
    assert detection.evidence["known_bssids"] == [VENUE]
    assert detection.evidence["suspect_rssi"] == -40


def test_a_stray_frame_or_two_is_ignored():
    rogue = beacon(ROGUE, "Cafe_WiFi", -40, 11, count=2)
    batches = [make_batch(n, [rogue] if n == 2 else []) for n in range(10)]
    assert run(EvilTwinDetector(), batches) == []


def test_obvious_fake_is_more_convincing_than_a_subtle_one():
    subtle = run(EvilTwinDetector(), [make_batch(0, [beacon(ROGUE, "Cafe_WiFi", -50, 6)])])[0][1]
    obvious = run(EvilTwinDetector(), [make_batch(0, [beacon(ROGUE, "Cafe_WiFi", -35, 11)])])[0][1]

    assert subtle.confidence == 0.6 and subtle.severity == 7
    assert obvious.confidence == 0.9 and obvious.severity == 8
    assert obvious.severity > subtle.severity


def test_new_fake_after_it_disappeared_is_a_new_detection():
    rogue = beacon(ROGUE, "Cafe_WiFi", -40, 11)
    batches = []
    for n in range(16):
        batches.append(make_batch(n, [rogue] if (n < 3 or n >= 13) else []))
    assert [n for n, _ in run(EvilTwinDetector(), batches)] == [0, 13]


def test_two_different_fakes_are_reported_separately():
    extras = [beacon(ROGUE, "Cafe_WiFi", -40, 11), beacon(ROGUE2, "Cafe_WiFi", -45, 1)]
    found = run(EvilTwinDetector(), [make_batch(0, extras)])
    assert len(found) == 2
    assert {d.evidence["suspect_bssid"] for _, d in found} == {ROGUE, ROGUE2}


def test_probe_responses_count_too():
    rogue = beacon(ROGUE, "Cafe_WiFi", -40, 11, subtype=5)
    assert len(run(EvilTwinDetector(), [make_batch(0, [rogue])])) == 1


def test_address_case_does_not_matter():
    lower_real = beacon(VENUE.lower(), "Cafe_WiFi", -50, 6)
    assert run(EvilTwinDetector(), [make_batch(n, [lower_real], legit=False) for n in range(5)]) == []


def test_extra_real_access_point_in_the_baseline_is_not_a_fake():
    config = EvilTwinConfig(known_networks=(KnownNetwork("Cafe_WiFi", (VENUE, ROGUE), 6),))
    repeater = beacon(ROGUE, "Cafe_WiFi", -55, 6)
    assert run(EvilTwinDetector(config), [make_batch(n, [repeater]) for n in range(5)]) == []


def test_sensor_restart_resets_the_state():
    rogue = beacon(ROGUE, "Cafe_WiFi", -40, 11)
    first = [make_batch(n, [rogue], boot="boot_001") for n in range(3)]
    second = [make_batch(n, [rogue], boot="boot_002") for n in range(3)]
    assert len(run(EvilTwinDetector(), first + second)) == 2


def test_reset_forgets_everything():
    detector = EvilTwinDetector()
    rogue = beacon(ROGUE, "Cafe_WiFi", -40, 11)
    assert len(run(detector, [make_batch(0, [rogue])])) == 1
    detector.reset()
    assert len(run(detector, [make_batch(0, [rogue])])) == 1


# --------------------------------------------------- the synthetic datasets


def run_dataset(path):
    parser = BatchParser()
    detector = EvilTwinDetector()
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


def evil_twin_windows(folder, name):
    labels = json.loads((PROJECT_ROOT / "datasets" / folder / f"{name}_labels.json").read_text())
    return [
        (int(a["start_batch"].split("_")[1]), int(a["end_batch"].split("_")[1]))
        for a in labels["attacks"]
        if a["attack_type"] == "evil_twin"
    ]


@pytest.mark.parametrize("folder", DATASET_FOLDERS)
@pytest.mark.parametrize("name", ["normal", "deauth_flood"])
def test_no_false_alarms_without_an_evil_twin(folder, name):
    assert run_dataset(dataset_path(folder, name)) == []


@pytest.mark.parametrize("folder", DATASET_FOLDERS)
@pytest.mark.parametrize("name", ["evil_twin", "mixed"])
def test_every_evil_twin_is_found_quickly_and_nothing_else(folder, name):
    found = run_dataset(dataset_path(folder, name))
    windows = evil_twin_windows(folder, name)

    assert len(found) == len(windows)
    for (start, end), (number, detection) in zip(windows, found):
        assert start <= number <= start + 2, "evil twin must be found within 3 seconds of appearing"
        assert number <= end
        assert detection.attack_type == "evil_twin"
        assert detection.evidence["suspect_bssid"] == "AA:BB:CC:DD:EE:99"
