"""Tests for the Event Builder and the event sinks (temporary backend output).

Run from the project root:  python -m pytest
"""

import io
import json
from datetime import datetime, timezone

import pytest

from engine import ConsoleSink, EventBuilder, FileSink, MultiSink
from models import Detection

FIXED_TIME = datetime(2026, 11, 22, 18, 30, 5, tzinfo=timezone.utc)


def deauth_detection():
    return Detection(
        detector_id="deauth_detector",
        attack_type="deauthentication_flood",
        severity=8,
        confidence=0.92,
        sensor_ids=["ESP32_01"],
        evidence={
            "source_mac": "AA:BB:CC:DD:EE:FF",
            "bssid": "AA:BB:CC:DD:EE:FF",
            "window_seconds": 5,
            "observed_frame_count": 150,
            "description": "Abnormally high deauthentication frame rate",
        },
        batch_id="batch_000004",
    )


def builder():
    return EventBuilder(clock=lambda: FIXED_TIME)


# ------------------------------------------------------------------ builder


def test_event_matches_the_data_contract_example():
    event = builder().build(deauth_detection())
    assert json.loads(event.model_dump_json()) == {
        "schema_version": "1.0",
        "event_id": "event_000001",
        "detector_id": "deauth_detector",
        "attack_type": "deauthentication_flood",
        "severity": 8,
        "confidence": 0.92,
        "detected_at": "2026-11-22T18:30:05Z",
        "sensor_ids": ["ESP32_01"],
        "evidence": {
            "source_mac": "AA:BB:CC:DD:EE:FF",
            "bssid": "AA:BB:CC:DD:EE:FF",
            "window_seconds": 5,
            "observed_frame_count": 150,
            "description": "Abnormally high deauthentication frame rate",
        },
    }


def test_event_ids_are_unique_and_increasing():
    b = builder()
    ids = [b.build(deauth_detection()).event_id for _ in range(3)]
    assert ids == ["event_000001", "event_000002", "event_000003"]


def test_build_all_keeps_order():
    events = builder().build_all([deauth_detection(), deauth_detection()])
    assert [e.event_id for e in events] == ["event_000001", "event_000002"]


def test_default_clock_gives_a_utc_time_without_microseconds():
    event = EventBuilder().build(deauth_detection())
    assert event.detected_at.tzinfo is not None
    assert event.detected_at.utcoffset().total_seconds() == 0
    assert event.detected_at.microsecond == 0


def test_a_detection_that_breaks_the_contract_is_rejected():
    bad = Detection(
        detector_id="deauth_detector", attack_type="deauthentication_flood",
        severity=15, confidence=0.9, sensor_ids=["ESP32_01"], evidence={}, batch_id="batch_000001",
    )
    with pytest.raises(ValueError):
        builder().build(bad)


# -------------------------------------------------------------------- sinks


def test_file_sink_writes_one_json_event_per_line(tmp_path):
    path = tmp_path / "out" / "events.jsonl"  # the folder does not exist yet
    b = builder()
    with FileSink(path) as sink:
        sink.send(b.build(deauth_detection()))
        sink.send(b.build(deauth_detection()))

    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert [json.loads(line)["event_id"] for line in lines] == ["event_000001", "event_000002"]


def test_file_sink_is_written_immediately(tmp_path):
    path = tmp_path / "events.jsonl"
    sink = FileSink(path)
    sink.send(builder().build(deauth_detection()))
    assert len(path.read_text(encoding="utf-8").splitlines()) == 1  # before close()
    sink.close()


def test_file_sink_overwrites_by_default_and_appends_on_request(tmp_path):
    path = tmp_path / "events.jsonl"
    for append in (False, False, True):
        with FileSink(path, append=append) as sink:
            sink.send(builder().build(deauth_detection()))
    assert len(path.read_text(encoding="utf-8").splitlines()) == 2


def test_closed_file_sink_refuses_events(tmp_path):
    sink = FileSink(tmp_path / "events.jsonl")
    sink.close()
    sink.close()  # closing twice is fine
    with pytest.raises(ValueError):
        sink.send(builder().build(deauth_detection()))


def test_console_sink_prints_a_readable_line():
    stream = io.StringIO()
    ConsoleSink(stream).send(builder().build(deauth_detection()))
    line = stream.getvalue()
    assert "event_000001" in line
    assert "deauthentication_flood" in line
    assert "severity=8" in line
    assert "confidence=0.92" in line


def test_multi_sink_sends_to_all(tmp_path):
    stream = io.StringIO()
    path = tmp_path / "events.jsonl"
    with MultiSink([ConsoleSink(stream), FileSink(path)]) as sink:
        sink.send(builder().build(deauth_detection()))
    assert "event_000001" in stream.getvalue()
    assert len(path.read_text(encoding="utf-8").splitlines()) == 1
