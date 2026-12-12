"""Tests for the evaluation: metrics, evaluator and report.

Run from the project root:  python -m pytest
"""

import json
from pathlib import Path

import pytest

from detectors import Detector
from evaluation import check_targets, compute_metrics, evaluate_folder, evaluate_scenario, match_detections
from evaluation.report_generator import main as report_main
from evaluation.report_generator import render_markdown, report_data

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_FOLDERS = ["sample_data", "test_data"]

DEAUTH = "deauthentication_flood"
TWIN = "evil_twin"


def attack(attack_type, start, end):
    return {"attack_type": attack_type, "start_batch": start, "end_batch": end}


# ------------------------------------------------------------------ matching


def test_detection_inside_the_window_counts_and_gives_the_delay():
    r = match_detections("t", 100, [attack(DEAUTH, 10, 30)], [(12, DEAUTH)])
    assert r.attacks[0].detected_batch == 12
    assert r.attacks[0].delay_s == 2
    assert r.false_alarms == [] and r.duplicates == []


def test_detection_outside_every_window_is_a_false_alarm():
    r = match_detections("t", 100, [attack(DEAUTH, 10, 30)], [(50, DEAUTH)])
    assert r.attacks[0].detected_batch is None
    assert r.false_alarms == [(50, DEAUTH)]


def test_right_time_but_wrong_type_is_a_false_alarm():
    r = match_detections("t", 100, [attack(DEAUTH, 10, 30)], [(12, TWIN)])
    assert r.attacks[0].detected_batch is None
    assert r.false_alarms == [(12, TWIN)]


def test_second_detection_in_the_same_attack_is_a_duplicate_not_a_false_alarm():
    r = match_detections("t", 100, [attack(DEAUTH, 10, 30)], [(11, DEAUTH), (20, DEAUTH)])
    assert r.attacks[0].detected_batch == 11
    assert r.duplicates == [(20, DEAUTH)]
    assert r.false_alarms == []


def test_window_edges_are_included():
    r = match_detections("t", 100, [attack(DEAUTH, 10, 30)], [(10, DEAUTH)])
    assert r.attacks[0].delay_s == 0
    r = match_detections("t", 100, [attack(DEAUTH, 10, 30)], [(30, DEAUTH)])
    assert r.attacks[0].detected_batch == 30


def test_unsorted_detections_are_handled():
    r = match_detections("t", 100, [attack(DEAUTH, 10, 30)], [(20, DEAUTH), (11, DEAUTH)])
    assert r.attacks[0].detected_batch == 11


# ------------------------------------------------------------------- metrics


def test_metrics_numbers_are_computed_correctly():
    # deauth: 2 attacks (5 s long and 11 s long); one detected after 2 s, one missed, one false alarm
    one = match_detections("one", 100, [attack(DEAUTH, 10, 14)], [(12, DEAUTH), (60, DEAUTH)])
    two = match_detections("two", 200, [attack(DEAUTH, 50, 60), attack(TWIN, 100, 150)], [(100, TWIN)])
    m = compute_metrics([one, two])

    d = m[DEAUTH]
    assert (d["attacks"], d["detected"], d["missed"], d["false_alarms"]) == (2, 1, 1, 1)
    assert d["detection_rate"] == 0.5
    assert d["false_alarm_share"] == 0.5  # 1 false alarm out of 2 detections
    assert d["mean_delay_s"] == 2 and d["max_delay_s"] == 2
    assert d["quiet_seconds"] == (100 - 5) + (200 - 11)
    assert d["false_alarms_per_hour"] == pytest.approx(1 / 284 * 3600)

    t = m[TWIN]
    assert (t["attacks"], t["detected"], t["false_alarms"]) == (1, 1, 0)
    assert t["detection_rate"] == 1.0 and t["mean_delay_s"] == 0


def test_attack_type_that_never_appears_has_no_rate():
    m = compute_metrics([match_detections("t", 100, [], [])])
    assert m[DEAUTH]["detection_rate"] is None
    assert m[DEAUTH]["false_alarm_share"] is None
    assert m[DEAUTH]["mean_delay_s"] is None


def test_targets_pass_and_fail():
    good = compute_metrics([match_detections("t", 100, [attack(DEAUTH, 10, 20), attack(TWIN, 30, 40)],
                                             [(11, DEAUTH), (31, TWIN)])])
    assert all(row["passed"] for row in check_targets(good))

    bad = compute_metrics([match_detections("t", 100, [attack(DEAUTH, 10, 20), attack(TWIN, 30, 40)],
                                            [(11, DEAUTH), (80, DEAUTH)])])  # twin missed + a false alarm
    rows = {(r["attack_type"], r["check"].split()[0]): r["passed"] for r in check_targets(bad)}
    assert rows[(TWIN, "detection")] is False
    assert rows[(DEAUTH, "false")] is False


# ----------------------------------------------------------------- evaluator


def folder_path(folder):
    path = PROJECT_ROOT / "datasets" / folder
    if not list(path.glob("*.jsonl")):
        pytest.skip(f"{path} has no datasets; run: python -m simulator.scenarios")
    return path


@pytest.mark.parametrize("folder", DATASET_FOLDERS)
def test_engine_finds_every_attack_with_no_false_alarms_on_the_datasets(folder):
    results = evaluate_folder(folder_path(folder))
    assert {r.name for r in results} == {"normal", "deauth_flood", "evil_twin", "mixed"}

    metrics = compute_metrics(results)
    # deauth_flood: 1 deauth; evil_twin: 1 twin; mixed: 2 deauth + 1 twin
    assert metrics[DEAUTH]["attacks"] == 3 and metrics[TWIN]["attacks"] == 2
    for attack_type in (DEAUTH, TWIN):
        assert metrics[attack_type]["missed"] == 0
        assert metrics[attack_type]["false_alarms"] == 0
        assert metrics[attack_type]["max_delay_s"] <= 2
    assert all(row["passed"] for row in check_targets(metrics))


def test_a_detector_that_sees_nothing_scores_zero(tmp_path):
    class Blind(Detector):
        detector_id = "blind"

        def process(self, batch):
            return []

    folder = folder_path("sample_data")
    r = evaluate_scenario(folder / "mixed.jsonl", folder / "mixed_labels.json", detectors=[Blind()])
    assert all(a.detected_batch is None for a in r.attacks)
    assert r.false_alarms == []
    m = compute_metrics([r])
    assert m[DEAUTH]["detection_rate"] == 0.0 and m[TWIN]["detection_rate"] == 0.0


# -------------------------------------------------------------------- report


def test_report_contains_the_key_sections():
    results = {"sample_data": evaluate_folder(folder_path("sample_data"))}
    text = render_markdown(report_data(results))
    for expected in ("# Detection Engine - Evaluation Report", "Dataset: `sample_data`", DEAUTH, TWIN,
                     "Targets from the proposal", "PASS", "synthetic", "48 hours"):
        assert expected in text
    assert "FAIL" not in text


def test_report_command_writes_both_files(tmp_path, capsys):
    folder_path("sample_data")
    assert report_main(["--datasets", str(PROJECT_ROOT / "datasets"), "--output", str(tmp_path)]) == 0

    assert (tmp_path / "evaluation_report.md").read_text(encoding="utf-8").startswith("# Detection Engine")
    data = json.loads((tmp_path / "evaluation_report.json").read_text(encoding="utf-8"))
    assert set(data["datasets"]) == {"sample_data", "test_data"}
    assert "Saved:" in capsys.readouterr().out


def test_report_command_without_datasets_is_a_clean_error(tmp_path, capsys):
    assert report_main(["--datasets", str(tmp_path), "--output", str(tmp_path / "out")]) == 2
    assert "No labeled datasets" in capsys.readouterr().err
