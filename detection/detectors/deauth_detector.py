"""Deauth Detector: finds deauthentication floods.

Rule (simple and explainable):
    Look at the last `window_seconds` of sensor time. If ONE source address sent
    at least `min_frames_in_window` deauth frames, at a rate of at least
    `rate_threshold_fps` frames per second, that source is flooding.

An attack raises ONE detection when it starts. While the same source keeps
flooding no new detection is raised; once it goes quiet, the next flood
raises a new one.

Time comes from the frames' own `timestamp_ms` (sensor uptime). A new `boot_id`
means the sensor restarted, so its old state is dropped.
"""

from __future__ import annotations

from collections import Counter, deque

from config import DeauthConfig
from detectors import Detector
from models import Detection, FrameBatch

Key = tuple[str, str]  # (sensor_id, source MAC)


class DeauthDetector(Detector):
    detector_id = "deauth_detector"
    attack_type = "deauthentication_flood"

    def __init__(self, config: DeauthConfig | None = None) -> None:
        self.config = config or DeauthConfig()
        self.reset()

    def reset(self) -> None:
        self._boot_ids: dict[str, str] = {}
        # (sensor, source) -> deauth frames still inside the window: (timestamp_ms, bssid)
        self._frames: dict[Key, deque[tuple[int, str]]] = {}
        self._active: set[Key] = set()  # sources currently flooding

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
            if frame.is_deauth:
                key = (sensor, frame.addr2.upper())
                self._frames.setdefault(key, deque()).append((frame.timestamp_ms, frame.addr3.upper()))

        detections: list[Detection] = []
        for key in [k for k in self._frames if k[0] == sensor]:
            queue = self._frames[key]
            while queue and queue[0][0] <= now_ms - window_ms:
                queue.popleft()
            if not queue:
                del self._frames[key]
                self._active.discard(key)
                continue

            count = len(queue)
            rate = self._rate(queue)
            flooding = count >= self.config.min_frames_in_window and rate >= self.config.rate_threshold_fps

            if flooding and key not in self._active:
                self._active.add(key)
                detections.append(self._make_detection(batch, key, queue, count, rate))
            elif not flooding:
                self._active.discard(key)

        return detections

    # --------------------------------------------------------------- helpers

    def _forget_sensor(self, sensor: str) -> None:
        for key in [k for k in self._frames if k[0] == sensor]:
            del self._frames[key]
        self._active = {k for k in self._active if k[0] != sensor}

    def _rate(self, queue: deque[tuple[int, str]]) -> float:
        """Deauth frames per second, measured over the time the frames actually span.

        The span is at least 1 s (so a tiny burst is not inflated) and at most
        the window length.
        """
        span_s = (queue[-1][0] - queue[0][0]) / 1000
        span_s = min(max(span_s, 1.0), float(self.config.window_seconds))
        return len(queue) / span_s

    def _severity(self, rate: float) -> int:
        severity = 1
        for min_rate, level in self.config.severity_tiers:
            if rate >= min_rate:
                severity = level
        return severity

    def _confidence(self, rate: float) -> float:
        """0.5 right at the threshold, growing towards 0.99 as the rate gets higher."""
        threshold = self.config.rate_threshold_fps
        confidence = 0.5 + 0.5 * (1 - threshold / rate)
        return round(min(0.99, max(0.5, confidence)), 2)

    def _make_detection(
        self, batch: FrameBatch, key: Key, queue: deque[tuple[int, str]], count: int, rate: float
    ) -> Detection:
        sensor, source_mac = key
        bssid = Counter(bssid for _, bssid in queue).most_common(1)[0][0]
        return Detection(
            detector_id=self.detector_id,
            attack_type=self.attack_type,
            severity=self._severity(rate),
            confidence=self._confidence(rate),
            sensor_ids=[sensor],
            evidence={
                "source_mac": source_mac,
                "bssid": bssid,
                "window_seconds": self.config.window_seconds,
                "observed_frame_count": count,
                "description": "Abnormally high deauthentication frame rate",
            },
            batch_id=batch.batch_id,
        )
