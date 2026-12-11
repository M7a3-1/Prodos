"""Tests for the Input Adapter and the Parser & Validator.

Run from the project root:  python -m pytest
"""

import copy
import json
from pathlib import Path

import pytest

from ingestion import BatchParser, FileInputAdapter, ParseError, parse_batch

PROJECT_ROOT = Path(__file__).resolve().parent.parent

GOOD_BATCH = {
    "schema_version": "1.0",
    "sensor_id": "ESP32_01",
    "boot_id": "boot_001",
    "batch_id": "batch_001",
    "frames": [
        {
            "timestamp_ms": 125430,
            "frame_type": 0,
            "frame_subtype": 12,
            "addr1": "11:22:33:44:55:66",
            "addr2": "AA:BB:CC:DD:EE:FF",
            "addr3": "AA:BB:CC:DD:EE:FF",
            "rssi": -45,
            "channel": 6,
            "ssid": None,
        }
    ],
}


def make_batch(**changes):
    batch = copy.deepcopy(GOOD_BATCH)
    batch.update(changes)
    return batch


# ---------------------------------------------------------------- parse_batch


def test_valid_batch_parses():
    batch = parse_batch(json.dumps(GOOD_BATCH))
    assert batch.sensor_id == "ESP32_01"
    assert len(batch.frames) == 1
    assert batch.frames[0].is_deauth


def test_dict_input_is_accepted():
    assert parse_batch(GOOD_BATCH).batch_id == "batch_001"


def test_invalid_json_is_rejected():
    with pytest.raises(ParseError, match="Invalid JSON"):
        parse_batch("{this is not json")


def test_json_that_is_not_an_object_is_rejected():
    with pytest.raises(ParseError):
        parse_batch("[1, 2, 3]")


def test_unsupported_type_is_rejected():
    with pytest.raises(ParseError, match="Unsupported input type"):
        parse_batch(12345)


def test_missing_ssid_key_is_rejected():
    batch = make_batch()
    del batch["frames"][0]["ssid"]
    with pytest.raises(ParseError, match="ssid"):
        parse_batch(batch)


def test_bad_mac_is_rejected():
    batch = make_batch()
    batch["frames"][0]["addr2"] = "not-a-mac"
    with pytest.raises(ParseError, match="addr2"):
        parse_batch(batch)


def test_positive_rssi_is_rejected():
    batch = make_batch()
    batch["frames"][0]["rssi"] = 10
    with pytest.raises(ParseError, match="rssi"):
        parse_batch(batch)


def test_wrong_schema_version_is_rejected():
    with pytest.raises(ParseError, match="schema_version"):
        parse_batch(make_batch(schema_version="2.0"))


# ---------------------------------------------------------------- BatchParser


def test_parser_skips_bad_messages_and_keeps_going():
    messages = [json.dumps(GOOD_BATCH), "garbage", json.dumps(make_batch(batch_id="batch_002"))]
    parser = BatchParser()
    batches = list(parser.parse_stream(messages))

    assert [b.batch_id for b in batches] == ["batch_001", "batch_002"]
    assert parser.summary() == {"received": 3, "valid": 2, "rejected": 1}
    assert len(parser.errors) == 1
    assert "message 2" in parser.errors[0]


# ----------------------------------------------------------- FileInputAdapter


def test_file_adapter_skips_blank_lines(tmp_path):
    path = tmp_path / "data.jsonl"
    path.write_text(json.dumps(GOOD_BATCH) + "\n\n   \n" + json.dumps(GOOD_BATCH) + "\n", encoding="utf-8")
    assert len(list(FileInputAdapter(path))) == 2


def test_file_adapter_missing_file():
    with pytest.raises(FileNotFoundError):
        FileInputAdapter("does_not_exist.jsonl")


def test_sample_datasets_are_all_valid():
    data_dir = PROJECT_ROOT / "datasets" / "sample_data"
    files = sorted(data_dir.glob("*.jsonl"))
    if not files:
        pytest.skip("no sample datasets found; run: python -m simulator.scenarios")

    for path in files:
        parser = BatchParser()
        batches = list(parser.parse_stream(FileInputAdapter(path)))
        assert parser.rejected == 0, f"{path.name}: {parser.errors[:3]}"
        assert len(batches) == parser.received > 0
