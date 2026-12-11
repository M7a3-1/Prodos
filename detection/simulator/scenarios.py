"""Ready-made test scenarios, and a command to generate the dataset files.

Run from the project root:

    python -m simulator.scenarios

It writes, for every scenario, two files:
    <name>.jsonl        one frame batch per line (the detector input)
    <name>_labels.json  the answer key (where the attacks really are)

Two sets are created: datasets/sample_data (seed 42, for building and tuning)
and datasets/test_data (seed 7, for the final measurement).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from models import FrameBatch
from simulator.generator import DEAUTH_FLOOD, EVIL_TWIN, AttackSpec, TrafficGenerator

# name -> (duration in seconds, attacks)
SCENARIOS: dict[str, tuple[int, list[AttackSpec]]] = {
    "normal": (300, []),
    "deauth_flood": (120, [AttackSpec(DEAUTH_FLOOD, 40, 80)]),
    "evil_twin": (120, [AttackSpec(EVIL_TWIN, 40, 100)]),
    "mixed": (
        300,
        [
            AttackSpec(DEAUTH_FLOOD, 60, 90),
            AttackSpec(EVIL_TWIN, 150, 220),
            AttackSpec(DEAUTH_FLOOD, 250, 270),
        ],
    ),
}

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SETS = {
    "sample_data": 42,
    "test_data": 7,
}


def build_dataset(name: str, seed: int) -> tuple[list[dict], dict]:
    """Generate one scenario in memory (batches, labels)."""
    duration_s, attacks = SCENARIOS[name]
    generator = TrafficGenerator(seed=f"{seed}-{name}")
    batches, labels = generator.generate(duration_s, attacks)
    labels = {"scenario": name, "seed": seed, **labels}
    return batches, labels


def write_dataset(name: str, seed: int, out_dir: Path) -> tuple[Path, Path]:
    """Generate one scenario, check it against the data contract, and save it."""
    batches, labels = build_dataset(name, seed)

    # Self-check: every batch must satisfy the data contract.
    for batch in batches:
        FrameBatch.model_validate(batch)

    out_dir.mkdir(parents=True, exist_ok=True)
    data_path = out_dir / f"{name}.jsonl"
    labels_path = out_dir / f"{name}_labels.json"

    with data_path.open("w", encoding="utf-8") as f:
        for batch in batches:
            f.write(json.dumps(batch, separators=(",", ":")) + "\n")
    labels_path.write_text(json.dumps(labels, indent=2), encoding="utf-8")
    return data_path, labels_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic Prodos datasets.")
    parser.add_argument("--out", type=Path, default=None,
                        help="write one set to this folder instead of the defaults")
    parser.add_argument("--seed", type=int, default=42, help="seed used with --out")
    args = parser.parse_args()

    if args.out:
        targets = {args.out: args.seed}
    else:
        targets = {PROJECT_ROOT / "datasets" / folder: seed for folder, seed in DEFAULT_SETS.items()}

    for out_dir, seed in targets.items():
        for name in SCENARIOS:
            data_path, _ = write_dataset(name, seed, out_dir)
            print(f"wrote {data_path.relative_to(PROJECT_ROOT) if data_path.is_relative_to(PROJECT_ROOT) else data_path}")


if __name__ == "__main__":
    main()
