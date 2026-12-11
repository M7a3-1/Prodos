"""End-to-end tests: data file in, events file out.

Run from the project root:  python -m pytest
"""

import json
from pathlib import Path

import pytest

from main import main

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_FOLDERS = ["sample_data", "test_data"]


def dataset(folder, name):
    path = PROJECT_ROOT / "datasets" / folder / f"{name}.jsonl"
    if not path.is_file():
        pytest.skip(f"{path} not found; run: python -m simulator.scenarios")
    return path


def read_events(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


@pytest.mark.parametrize("folder", DATASET_FOLDERS)
def test_mixed_dataset_gives_the_expected_events(folder, tmp_path, capsys):
    out = tmp_path / "events.jsonl"
    assert main([str(dataset(folder, "mixed")), "--output", str(out)]) == 0

    events = read_events(out)
    assert [e["attack_type"] for e in events] == ["deauthentication_flood", "evil_twin", "deauthentication_flood"]
    assert [e["event_id"] for e in events] == ["event_000001", "event_000002", "event_000003"]
    assert all(1 <= e["severity"] <= 10 and 0 <= e["confidence"] <= 1 for e in events)

    screen = capsys.readouterr().out
    assert "event_000001" in screen
    assert "Events     : 3" in screen


@pytest.mark.parametrize("folder", DATASET_FOLDERS)
def test_normal_dataset_gives_no_events(folder, tmp_path, capsys):
    out = tmp_path / "events.jsonl"
    assert main([str(dataset(folder, "normal")), "--output", str(out)]) == 0
    assert read_events(out) == []
    assert "Events     : 0" in capsys.readouterr().out


def test_no_console_flag_hides_the_events_but_still_writes_the_file(tmp_path, capsys):
    out = tmp_path / "events.jsonl"
    main([str(dataset("sample_data", "mixed")), "--output", str(out), "--no-console"])
    assert "event_000001" not in capsys.readouterr().out
    assert len(read_events(out)) == 3


def test_missing_input_file_is_a_clean_error(tmp_path, capsys):
    code = main([str(tmp_path / "nope.jsonl"), "--output", str(tmp_path / "events.jsonl")])
    assert code == 2
    assert "not found" in capsys.readouterr().err


def test_bad_lines_are_reported_but_do_not_stop_the_run(tmp_path, capsys):
    good = dataset("sample_data", "mixed").read_text(encoding="utf-8").splitlines()
    data = tmp_path / "data.jsonl"
    data.write_text("\n".join(["this is not json", *good]) + "\n", encoding="utf-8")
    out = tmp_path / "events.jsonl"

    assert main([str(data), "--output", str(out)]) == 0
    screen = capsys.readouterr().out
    assert "1 rejected" in screen
    assert len(read_events(out)) == 3
