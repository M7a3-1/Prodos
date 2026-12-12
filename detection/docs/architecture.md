# Detection Engine Architecture

The Detection Engine reads Wi-Fi frame batches from a sensor, decides whether a deauthentication
flood or an evil twin is happening, and emits detection events. The formats of the input and the
output are defined in [data_contract.md](data_contract.md).

## Pipeline

```
Input Adapter
      |  raw JSON text, one message per batch
      v
Parser & Validator
      |  valid FrameBatch objects (bad messages are rejected and counted)
      v
Dispatcher
      |  every batch goes to every detector
      +--------------------+
      v                    v
Evil Twin Detector     Deauth Detector
      |                    |
      +---------+----------+
                v  Detection objects
Detection Event Builder
      |  DetectionEvent (adds event_id and detected_at)
      v
Backend Integration   (for now: events.jsonl file + screen)
```

`main.py` connects these parts. Every part only knows the one before it and the one after it.

## Components

| Part | File | What it does |
|---|---|---|
| Input Adapter | `ingestion/input_adapter.py` | Delivers raw messages. `FileInputAdapter` reads a `.jsonl` file (one batch per line). It does not check the content. |
| Parser & Validator | `ingestion/data_parser.py` | Turns a raw message into a `FrameBatch` and checks it against the data contract. A bad message is rejected, counted and logged; the engine keeps running. |
| Models | `models/frame.py`, `models/detection_event.py` | `Frame` and `FrameBatch` (input), `Detection` (a detector's raw result), `DetectionEvent` (the official output). |
| Dispatcher | `engine/dispatcher.py` | Sends each batch to all detectors and collects their detections. If a detector crashes, the error is logged and counted and the others continue. |
| Deauth Detector | `detectors/deauth_detector.py` | Finds deauthentication floods (rules below). |
| Evil Twin Detector | `detectors/evil_twin_detector.py` | Finds fake copies of a known network (rules below). |
| Event Builder | `engine/event_builder.py` | Turns a `Detection` into a `DetectionEvent`: adds `event_id` (`event_000001`, ...) and `detected_at` (UTC), and validates the result. |
| Backend Integration | `engine/backend_sink.py` | `FileSink` writes events to a `.jsonl` file, `ConsoleSink` prints them, `MultiSink` does both. Temporary until the team's backend is ready. |
| Simulator | `simulator/` | Generates synthetic ESP32-style data and an answer key (labels file) for testing. |
| Evaluation | `evaluation/` | Runs the engine on labeled data and measures detection rate, false alarms and delay. |

## Detection rules

All thresholds are in `config.py`.

### Deauth flood

Time comes from the frames' `timestamp_ms`, not from the computer's clock.

- Frames counted: management frames of subtype 12, grouped by source address (`addr2`) and sensor.
- Window: the last **5 seconds** of sensor time.
- A source is flooding when it sent at least **30** deauth frames in the window **and** at a rate of at
  least **8 frames per second** (frames divided by the time they span, at least 1 s).
- One detection is raised when the flood starts. It is not repeated while the same source keeps
  flooding. After the source goes quiet, a new flood raises a new detection.
- Severity grows with the rate: 8/s gives 5, 12 gives 6, 20 gives 7, 30 gives 8, 50 gives 9, 80 or more gives 10.
- Confidence is 0.5 at the threshold and rises towards 0.99 as the rate increases.

### Evil twin

- The **baseline** (`config.py`) lists the venue's networks: name (SSID), the addresses (BSSID) of its real
  access points, and the channel.
- Frames counted: beacons (subtype 8) and probe responses (subtype 5) that carry a name.
- A device is an evil twin when it advertises a baseline name from an address that is **not** in the
  baseline, in at least **3** frames within **5 seconds**.
- Extra evidence only raises the score; it never creates a detection on its own:
  - Confidence starts at 0.6, +0.15 if its signal strength differs from the real access point by
    8 dB or more, +0.15 if it uses a different channel.
  - Severity is 7, or 8 if its signal is at least 8 dB stronger than the real access point's.
- One detection is raised when it appears, with the same "not repeated while active" behaviour.

### Both detectors

- A new `boot_id` from a sensor means it restarted (its clock starts from 0 again), so that sensor's
  old state is dropped.
- Addresses are compared case-insensitively.

## How to extend

- **New data source (for example MQTT):** write a class that inherits `InputAdapter` and yields raw messages.
  Nothing after the adapter changes.
- **New detector:** write a class that inherits `Detector`, with `process(batch)` returning a list of
  `Detection`, and add it to the list in `main.py`.
- **Real backend:** write a class that inherits `EventSink` and sends the event to the backend. The
  detectors do not change.

## Design decisions and limitations

- **Simple, explainable rules.** Each alert can be explained with a sentence and the evidence in the event.
  The optional machine-learning comparison from the proposal is not part of this MVP.
- **The evil-twin baseline must be complete.** Any access point of the venue that is missing from it will
  be reported as an evil twin.
- **One sensor clock per sensor.** Sensors are not synchronised with each other, so detection happens
  per sensor.
- **Tested on synthetic data only.** See [evaluation_results.md](evaluation_results.md). Real ESP32
  captures and a long false-positive test are still needed.
