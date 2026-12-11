"""Engine settings.

All detection thresholds live here, so they can be tuned in one place
without touching the detector code.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class DeauthConfig:
    """Settings of the Deauth Detector.

    A source is flagged when, inside the sliding window, it sent at least
    `min_frames_in_window` deauth frames AND at a rate of at least
    `rate_threshold_fps` frames per second.
    """

    window_seconds: int = 5
    min_frames_in_window: int = 30
    rate_threshold_fps: float = 8.0

    # (minimum frames per second, severity). The highest tier reached wins.
    severity_tiers: tuple[tuple[float, int], ...] = (
        (8.0, 5),
        (12.0, 6),
        (20.0, 7),
        (30.0, 8),
        (50.0, 9),
        (80.0, 10),
    )
