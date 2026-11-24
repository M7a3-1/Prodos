# Evil-twin / rogue-AP detection wiring - handoff spec for detection (Zaki + Omar)

Written by the integrator 2026-11-23. detection/ is DO-NOT-MODIFY outside your
team; this file is the exact ask, read from the current tree. The integrator
will not start it.

## Situation
- The demo injects a rogue AP (CafeWiFi clone from DE:AD:BE:EF:00:99, beacons
  from t=15s onward - fixed 2026-11-23; it was inverted before).
- detectors/evil_twin.py exists and is unit-tested, but the runtime list
  detection/main.py:24 DETECTORS = [DeauthDetector()] never runs it, so
  --scenario evil-twin|both is frames-only (the run_demo banner says so).
- The backend is fully ready: EventType includes evil_twin/rogue_ap
  (schemas.py:12), template_provider.py ships en+ar copy for both,
  Context_builder incident keys and the Reply_checker cover them,
  test_explanation.py parametrizes them, docs/API.md:412 documents the
  evidence shape {ssid, known_bssid, rogue_bssid}. Only detection wiring
  is missing.

## The ask - an EvilTwinAdapter(Detector)
One new file in detectors/ implementing process_batch(sensor_id, frames) per
detectors/base.py, plus one line:
DETECTORS = [DeauthDetector(), EvilTwinAdapter(EvilTwinDetector.from_config())]
(load path overridable by env, default config/known_aps.json - main.py's pattern).

1. Aggregate beacon frames into AccessPoint(ssid, bssid, channel, security):
   WiFiFrame carries no security field, so synthesize "WPA2" for v1 with a
   comment saying why; security_downgrade then stays dormant until the frame
   contract grows a security field (a CONTRACT change - coordinate it, do not
   improvise it).
2. Call EvilTwinDetector.analyze(scan) and map each Alert to a DetectionEvent:
   - unknown_bssid, security_downgrade -> event_type "evil_twin"
   - lookalike_ssid, unexpected_channel -> "rogue_ap"
     (your judgment; document whichever mapping you choose)
   - severity proposal LOW->2 MEDIUM->4 HIGH->6 CRITICAL->8 (deauth uses 6),
     confidence proposal 0.8, sensor_ids=[sensor_id], event_id uuid4,
     detected_at now, details {ssid, known_bssid, rogue_bssid} per docs/API.md.
3. Cooldown/dedupe is REQUIRED: the clone now beacons once per second for the
   rest of the run; without dedupe (e.g. one event per (ssid,bssid) per 60s)
   the adapter emits an event every second. DeauthDetector already dedupes
   (the demo floods for minutes yet emits one event) - mirror that approach.
4. Config gap, must fix for demo parity: config/known_aps.json has no CafeWiFi
   entry, so a wired detector still never fires on demo data. Add:
     {"ssid": "CafeWiFi",
      "bssids": ["AA:BB:CC:00:00:01", "AA:BB:CC:00:00:02", "AA:BB:CC:00:00:03"],
      "channels": [1, 6, 11], "security": ["WPA2"]}
   Design note for v2: site_profile.known_access_points in the DB is the real
   source of truth; pulling from the backend beats a static file. File first.
5. Suite must be green first: tests/test_evil_twin.py::test_lookalike_ssid_flagged
   fails today for "Kosa" and "Cota " (difflib ratio 0.75 vs LOOKALIKE_THRESHOLD
   0.85; "BigKosa123" passes at ~0.9). Either lower the threshold or fix the
   fakes - your call; a threshold near 0.75 will flag legitimate SSIDs in
   production, so choose deliberately.
6. Hygiene, required before any pilot/customer exposure: rename the
   "m7md'sBigAss" network in config/known_aps.json and the "m7mdIsGay" fake
   in tests/test_evil_twin.py to neutral names. Teammate-directed mockery
   cannot live in a client-facing repo.
7. Tests: adapter unit test in tests/ following test_deauth.py's make_frame
   pattern - beacon frames with a rogue BSSID -> one evil_twin event with the
   documented details; cooldown honored on a second batch.

## Acceptance (integrator runs once you say it is done)
- detection suite green (existing + adapter tests).
- python scripts/run_demo.py --scenario evil-twin -> console shows
  "Event sent: evil_twin (severity 6)", ONE alert lands with the evil-twin
  copy (template or LLM) - not one per second.
- --scenario both -> deauth_flood AND evil_twin both fire.
- backend suite stays 180.
