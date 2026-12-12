# Data Contract (v1.0)

This document defines the two JSON formats used by the Detection Engine:

1. **Frame Batch** – input, produced by an ESP32 sensor (or the simulator).
2. **Detection Event** – output, produced by the engine.

---

## 1. Frame Batch (input)

### Example

```json
{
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
      "ssid": null
    },
    {
      "timestamp_ms": 125480,
      "frame_type": 0,
      "frame_subtype": 8,
      "addr1": "FF:FF:FF:FF:FF:FF",
      "addr2": "AA:BB:CC:DD:EE:FF",
      "addr3": "AA:BB:CC:DD:EE:FF",
      "rssi": -48,
      "channel": 6,
      "ssid": "Cafe_WiFi"
    }
  ]
}
```

### Batch fields

| Field | Type | Description |
|---|---|---|
| `schema_version` | string | Format version. Currently `"1.0"`. |
| `sensor_id` | string | Which sensor sent the batch. |
| `boot_id` | string | Identifies one power-on session of the sensor. `timestamp_ms` restarts from 0 on every boot. |
| `batch_id` | string | Identifies this batch. |
| `frames` | list | The frames heard by the sensor. |

### Frame fields

| Field | Type | Description |
|---|---|---|
| `timestamp_ms` | integer | Milliseconds since the sensor booted. |
| `frame_type` | integer | 802.11 frame type. `0` = management. |
| `frame_subtype` | integer | 802.11 frame subtype. `12` = deauthentication, `8` = beacon. |
| `addr1` | string | Receiver MAC address. |
| `addr2` | string | Transmitter (source) MAC address. |
| `addr3` | string | BSSID (the access point's MAC address). |
| `rssi` | integer | Signal strength in dBm (for example `-45`). |
| `channel` | integer | Wi-Fi channel (2.4 GHz). |
| `ssid` | string or null | Network name. Filled for beacon frames, `null` for all other frames (including deauth). **New in this contract.** |

---

## 2. Detection Event (output)

### Example: deauthentication flood

```json
{
  "schema_version": "1.0",
  "event_id": "event_001",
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
    "description": "Abnormally high deauthentication frame rate"
  }
}
```

### Example: evil twin (evidence block only; other fields are the same)

```json
"evidence": {
  "ssid": "Cafe_WiFi",
  "suspect_bssid": "AA:BB:CC:DD:EE:99",
  "known_bssids": ["AA:BB:CC:DD:EE:FF"],
  "suspect_rssi": -40,
  "description": "Known network name advertised by an unknown device"
}
```

### Event fields

| Field | Type | Description |
|---|---|---|
| `schema_version` | string | Format version. Currently `"1.0"`. |
| `event_id` | string | Unique ID of this event. |
| `detector_id` | string | Which detector produced it: `deauth_detector` or `evil_twin_detector`. |
| `attack_type` | string | `deauthentication_flood` or `evil_twin`. |
| `severity` | integer | From 1 (low) to 10 (critical). |
| `confidence` | number | From 0.0 to 1.0. |
| `detected_at` | string | Time of detection, ISO 8601, UTC. |
| `sensor_ids` | list of strings | Sensors that observed the attack. |
| `evidence` | object | Details that support the detection. Contents depend on the attack type. |

---

## Validation rules (used by the Parser & Validator)

- `schema_version` must be `"1.0"`.
- MAC addresses must look like `AA:BB:CC:DD:EE:FF`.
- `rssi` must be a negative integer.
- `channel` must be between 1 and 14.
- `ssid` must exist in every frame (a string or `null`).
- `severity` must be between 1 and 10; `confidence` between 0.0 and 1.0.
