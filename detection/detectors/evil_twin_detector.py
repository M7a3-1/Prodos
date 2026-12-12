"""Evil Twin Detector (simple version): finds a fake copy of the venue's network.

Rule:
    The venue's real networks are written in the baseline (config.py): each has a
    name (SSID) and the addresses (BSSID) of its real access points.
    If a device advertises one of those names but its address is NOT in the
    baseline, in at least `min_beacons_in_window` frames within the window,
    it is an evil twin.

Extra evidence only raises the confidence/severity (it never creates a detection):
    - its signal strength differs a lot from the real access point's,
    - it works on a different channel than the real network.

An evil twin raises ONE detection when it appears. While it keeps advertising no
new detection is raised; if it disappears and comes back, a new one is raised.

Limitation: any access point of the venue that is missing from the baseline
will be reported. Keep the baseline complete.
"""

from __future__ import annotations

from collections import Counter, deque
from statistics import mean

from config import EvilTwinConfig
from detectors import Detector
from models import Detection, Frame, FrameBatch

TYPE_MGMT = 0
NAME_SUBTYPES = (5, 8)  # probe response and beacon: the frames that carry the network name
LEGIT_SAMPLES = 20  # how many recent signal readings of the real AP we remember

SuspectKey = tuple[str, str, str]  # (sensor_id, ssid, suspect bssid)


class EvilTwinDetector(Detector):
    detector_id = "evil_twin_detector"
    attack_type = "evil_twin"

    def __init__(self, config: EvilTwinConfig | None = None) -> None:
        self.config = config or EvilTwinConfig()
        self._networks = {network.ssid: network for network in self.config.known_networks}
        self._known_bssids = {
            network.ssid: {bssid.upper() for bssid in network.bssids}
            for network in self.config.known_networks
        }
        self.reset()

    def reset(self) -> None:
        self._boot_ids: dict[str, str] = {}
        # (sensor, ssid) -> recent signal strengths of the real access points
        self._legit_rssi: dict[tuple[str, str], deque[int]] = {}
        # (sensor, ssid, suspect bssid) -> recent frames still inside the window: (timestamp_ms, rssi, channel)
        self._suspects: dict[SuspectKey, deque[tuple[int, int, int]]] = {}
        self._active: set[SuspectKey] = set()

    # ------------------------------------------------------------------ main

    def process(self, batch: FrameBatch) -> list[Detection]:
        sensor = batch.sensor_id

        # Sensor restarted: its clock starts from 0 again, so old data is useless.
        if self._boot_ids.get(sensor) != batch.boot_id:
            self._forget_sensor(sensor)
            self._boot_ids[sensor] = batch.boot_id

        if not batch.frames:
            return []

        frames = sorted(batch.frames, key=lambda f: f.timestamp_ms)
        now_ms = frames[-1].timestamp_ms
        window_ms = self.config.window_seconds * 1000

        for frame in frames:
            if not self._carries_name(frame) or frame.ssid not in self._networks:
                continue  # not a frame about a network we protect
            bssid = frame.addr3.upper()
            if bssid in self._known_bssids[frame.ssid]:
                self._legit_rssi.setdefault((sensor, frame.ssid), deque(maxlen=LEGIT_SAMPLES)).append(frame.rssi)
            else:
                key = (sensor, frame.ssid, bssid)
                self._suspects.setdefault(key, deque()).append((frame.timestamp_ms, frame.rssi, frame.channel))

        detections: list[Detection] = []
        for key in [k for k in self._suspects if k[0] == sensor]:
            queue = self._suspects[key]
            while queue and queue[0][0] <= now_ms - window_ms:
                queue.popleft()
            if not queue:
                del self._suspects[key]
                self._active.discard(key)
                continue

            suspicious = len(queue) >= self.config.min_beacons_in_window
            if suspicious and key not in self._active:
                self._active.add(key)
                detections.append(self._make_detection(batch, key, queue))
            elif not suspicious:
                self._active.discard(key)

        return detections

    # --------------------------------------------------------------- helpers

    @staticmethod
    def _carries_name(frame: Frame) -> bool:
        return frame.frame_type == TYPE_MGMT and frame.frame_subtype in NAME_SUBTYPES and frame.ssid is not None

    def _forget_sensor(self, sensor: str) -> None:
        self._legit_rssi = {k: v for k, v in self._legit_rssi.items() if k[0] != sensor}
        self._suspects = {k: v for k, v in self._suspects.items() if k[0] != sensor}
        self._active = {k for k in self._active if k[0] != sensor}

    def _make_detection(
        self, batch: FrameBatch, key: SuspectKey, queue: deque[tuple[int, int, int]]
    ) -> Detection:
        sensor, ssid, suspect_bssid = key
        network = self._networks[ssid]
        suspect_rssi = round(mean(rssi for _, rssi, _ in queue))
        channel = Counter(ch for _, _, ch in queue).most_common(1)[0][0]

        legit = self._legit_rssi.get((sensor, ssid))
        legit_rssi = mean(legit) if legit else None
        threshold = self.config.rssi_difference_db
        signal_differs = legit_rssi is not None and abs(suspect_rssi - legit_rssi) >= threshold
        signal_stronger = legit_rssi is not None and suspect_rssi - legit_rssi >= threshold
        channel_differs = network.channel is not None and channel != network.channel

        confidence = 0.6 + (0.15 if signal_differs else 0.0) + (0.15 if channel_differs else 0.0)
        severity = 7 + (1 if signal_stronger else 0)  # a stronger fake pulls customers in more easily

        return Detection(
            detector_id=self.detector_id,
            attack_type=self.attack_type,
            severity=severity,
            confidence=round(confidence, 2),
            sensor_ids=[sensor],
            evidence={
                "ssid": ssid,
                "suspect_bssid": suspect_bssid,
                "known_bssids": sorted(self._known_bssids[ssid]),
                "suspect_rssi": suspect_rssi,
                "description": "Known network name advertised by an unknown device",
            },
            batch_id=batch.batch_id,
        )
