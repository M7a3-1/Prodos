"""Tests for the Dispatcher.

Run from the project root:  python -m pytest
"""

from detectors import Detector
from detectors.deauth_detector import DeauthDetector
from detectors.evil_twin_detector import EvilTwinDetector
from engine import Dispatcher
from models import Detection, FrameBatch


def empty_batch(batch_id="batch_000001"):
    return FrameBatch.model_validate(
        {"schema_version": "1.0", "sensor_id": "ESP32_01", "boot_id": "boot_001", "batch_id": batch_id, "frames": []}
    )


def fake_detection(detector_id):
    return Detection(
        detector_id=detector_id, attack_type="evil_twin", severity=5, confidence=0.5,
        sensor_ids=["ESP32_01"], evidence={}, batch_id="batch_000001",
    )


class FixedDetector(Detector):
    """Test double: always reports one detection."""

    def __init__(self, detector_id):
        self.detector_id = detector_id
        self.seen = []
        self.was_reset = False

    def process(self, batch):
        self.seen.append(batch.batch_id)
        return [fake_detection(self.detector_id)]

    def reset(self):
        self.was_reset = True


class CrashingDetector(Detector):
    detector_id = "crashing_detector"

    def process(self, batch):
        raise RuntimeError("boom")


def test_every_detector_gets_every_batch():
    a, b = FixedDetector("a"), FixedDetector("b")
    dispatcher = Dispatcher([a, b])
    dispatcher.dispatch(empty_batch("batch_000001"))
    dispatcher.dispatch(empty_batch("batch_000002"))
    assert a.seen == b.seen == ["batch_000001", "batch_000002"]


def test_detections_from_all_detectors_are_collected():
    detections = Dispatcher([FixedDetector("a"), FixedDetector("b")]).dispatch(empty_batch())
    assert [d.detector_id for d in detections] == ["a", "b"]


def test_no_detectors_means_no_detections():
    assert Dispatcher([]).dispatch(empty_batch()) == []


def test_a_crashing_detector_does_not_stop_the_others():
    good = FixedDetector("good")
    dispatcher = Dispatcher([CrashingDetector(), good])
    detections = dispatcher.dispatch(empty_batch())

    assert [d.detector_id for d in detections] == ["good"]
    assert dispatcher.errors == {"crashing_detector": 1}
    dispatcher.dispatch(empty_batch())
    assert dispatcher.errors == {"crashing_detector": 2}


def test_reset_reaches_every_detector():
    a, b = FixedDetector("a"), FixedDetector("b")
    Dispatcher([a, b]).reset()
    assert a.was_reset and b.was_reset


def test_works_with_the_real_detectors():
    dispatcher = Dispatcher([DeauthDetector(), EvilTwinDetector()])
    assert dispatcher.dispatch(empty_batch()) == []
    assert dispatcher.errors == {}
