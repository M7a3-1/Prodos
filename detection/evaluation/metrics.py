"""Metrics: compare what the engine detected with the answer key (labels).

Matching rules
--------------
- A detection is CORRECT if its attack type matches a labeled attack and it was
  raised inside that attack's time window (from start batch to end batch).
- Only the first correct detection of an attack counts as "detected". Extra
  detections inside an attack that was already detected are "duplicates"
  (reported, but not counted as false alarms).
- A detection that matches no labeled attack is a FALSE ALARM.
- A labeled attack with no correct detection is MISSED.

One batch is one second of sensor time, so batch numbers double as seconds.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from statistics import mean

ATTACK_TYPES = ("deauthentication_flood", "evil_twin")


@dataclass
class AttackOutcome:
    """One labeled attack and the batch where it was first detected (None = missed)."""

    attack_type: str
    start_batch: int
    end_batch: int
    detected_batch: int | None = None

    @property
    def delay_s(self) -> int | None:
        return None if self.detected_batch is None else self.detected_batch - self.start_batch

    @property
    def length_s(self) -> int:
        return self.end_batch - self.start_batch + 1


@dataclass
class ScenarioResult:
    """The outcome of running the engine on one dataset."""

    name: str
    total_batches: int
    attacks: list[AttackOutcome]
    false_alarms: list[tuple[int, str]] = field(default_factory=list)  # (batch number, attack type)
    duplicates: list[tuple[int, str]] = field(default_factory=list)


def match_detections(
    name: str,
    total_batches: int,
    labeled_attacks: list[dict],
    detections: list[tuple[int, str]],
) -> ScenarioResult:
    """Compare detections [(batch number, attack type), ...] with the labeled attacks.

    Each labeled attack is a dict with attack_type, start_batch and end_batch
    (batch numbers as integers).
    """
    attacks = [
        AttackOutcome(a["attack_type"], int(a["start_batch"]), int(a["end_batch"])) for a in labeled_attacks
    ]
    result = ScenarioResult(name=name, total_batches=total_batches, attacks=attacks)

    for number, attack_type in sorted(detections):
        window = next(
            (a for a in attacks if a.attack_type == attack_type and a.start_batch <= number <= a.end_batch),
            None,
        )
        if window is None:
            result.false_alarms.append((number, attack_type))
        elif window.detected_batch is None:
            window.detected_batch = number
        else:
            result.duplicates.append((number, attack_type))
    return result


def compute_metrics(results: list[ScenarioResult]) -> dict[str, dict]:
    """Combine several scenarios into one set of numbers per attack type."""
    metrics: dict[str, dict] = {}
    for attack_type in ATTACK_TYPES:
        attacks = [a for r in results for a in r.attacks if a.attack_type == attack_type]
        false_alarms = sum(1 for r in results for _, t in r.false_alarms if t == attack_type)
        duplicates = sum(1 for r in results for _, t in r.duplicates if t == attack_type)
        # seconds in which this attack type was NOT happening
        quiet_seconds = sum(
            r.total_batches - sum(a.length_s for a in r.attacks if a.attack_type == attack_type)
            for r in results
        )

        detected = [a for a in attacks if a.detected_batch is not None]
        delays = [a.delay_s for a in detected]
        correct_or_false = len(detected) + false_alarms

        metrics[attack_type] = {
            "attacks": len(attacks),
            "detected": len(detected),
            "missed": len(attacks) - len(detected),
            "false_alarms": false_alarms,
            "duplicates": duplicates,
            "detection_rate": len(detected) / len(attacks) if attacks else None,
            "false_alarm_share": false_alarms / correct_or_false if correct_or_false else None,
            "false_alarms_per_hour": false_alarms / quiet_seconds * 3600 if quiet_seconds else None,
            "quiet_seconds": quiet_seconds,
            "mean_delay_s": mean(delays) if delays else None,
            "max_delay_s": max(delays) if delays else None,
        }
    return metrics


# Targets from the project proposal.
#   evil twin: at least 90% of simulated attacks detected
#   deauth:    at least 85% detection, and false positives under 10%
TARGETS = {
    "evil_twin": {"min_detection_rate": 0.90},
    "deauthentication_flood": {"min_detection_rate": 0.85, "max_false_alarm_share": 0.10},
}


def check_targets(metrics: dict[str, dict]) -> list[dict]:
    """Compare the metrics with the proposal's targets. Returns one row per check."""
    rows = []
    for attack_type, limits in TARGETS.items():
        m = metrics[attack_type]
        if "min_detection_rate" in limits:
            value = m["detection_rate"]
            rows.append(
                {
                    "attack_type": attack_type,
                    "check": f"detection rate >= {limits['min_detection_rate']:.0%}",
                    "value": value,
                    "passed": value is not None and value >= limits["min_detection_rate"],
                }
            )
        if "max_false_alarm_share" in limits:
            value = m["false_alarm_share"]
            rows.append(
                {
                    "attack_type": attack_type,
                    "check": f"false alarms < {limits['max_false_alarm_share']:.0%} of detections",
                    "value": value,
                    "passed": value is not None and value < limits["max_false_alarm_share"],
                }
            )
    return rows
