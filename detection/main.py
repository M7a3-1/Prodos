"""Detection Engine entry point: connects every part of the pipeline.

    Input Adapter -> Parser & Validator -> Dispatcher -> Detectors
                  -> Event Builder -> Backend Integration (file + screen for now)

Usage (from the project folder):

    python main.py                                   # runs datasets/sample_data/mixed.jsonl
    python main.py datasets/test_data/mixed.jsonl    # any other data file
    python main.py --output output/my_events.jsonl   # choose where events are written
    python main.py --no-console                      # do not print events on the screen
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

from detectors.deauth_detector import DeauthDetector
from detectors.evil_twin_detector import EvilTwinDetector
from engine import ConsoleSink, Dispatcher, EventBuilder, EventSink, FileSink, MultiSink
from ingestion import BatchParser, FileInputAdapter
from utils.logger import setup_logging

PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_INPUT = PROJECT_ROOT / "datasets" / "sample_data" / "mixed.jsonl"
DEFAULT_OUTPUT = PROJECT_ROOT / "output" / "events.jsonl"


def run_pipeline(input_path: str | Path, sink: EventSink) -> dict:
    """Run the whole engine over one data file. Returns a summary of what happened."""
    adapter = FileInputAdapter(input_path)
    parser = BatchParser()
    dispatcher = Dispatcher([DeauthDetector(), EvilTwinDetector()])
    builder = EventBuilder()

    events_by_type: Counter[str] = Counter()
    for batch in parser.parse_stream(adapter):
        for event in builder.build_all(dispatcher.dispatch(batch)):
            sink.send(event)
            events_by_type[event.attack_type] += 1

    return {
        "batches": parser.summary(),
        "events_total": sum(events_by_type.values()),
        "events_by_type": dict(events_by_type),
        "detector_errors": dict(dispatcher.errors),
        "parse_errors": parser.errors,
    }


def print_summary(summary: dict, input_path: Path, output_path: Path) -> None:
    batches = summary["batches"]
    print()
    print("=== Summary ===")
    print(f"Input file : {input_path}")
    print(f"Batches    : {batches['received']} received, {batches['valid']} valid, {batches['rejected']} rejected")
    print(f"Events     : {summary['events_total']}")
    for attack_type, count in sorted(summary["events_by_type"].items()):
        print(f"  - {attack_type}: {count}")
    if summary["detector_errors"]:
        print(f"Detector errors: {summary['detector_errors']}")
    for message in summary["parse_errors"][:5]:
        print(f"Rejected {message}")
    print(f"Events file: {output_path}")


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    setup_logging(args.log_level)

    sinks: list[EventSink] = [FileSink(args.output)]
    if not args.no_console:
        sinks.insert(0, ConsoleSink())

    try:
        with MultiSink(sinks) as sink:
            summary = run_pipeline(args.input, sink)
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    print_summary(summary, args.input, args.output)
    return 0


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Prodos Detection Engine")
    parser.add_argument("input", nargs="?", type=Path, default=DEFAULT_INPUT,
                        help="data file to analyse (.jsonl, one frame batch per line)")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT,
                        help="where to write the detection events (.jsonl)")
    parser.add_argument("--no-console", action="store_true", help="do not print events on the screen")
    parser.add_argument("--log-level", default="WARNING",
                        choices=["DEBUG", "INFO", "WARNING", "ERROR"], help="how much logging to show")
    return parser.parse_args(argv)


if __name__ == "__main__":
    sys.exit(main())
