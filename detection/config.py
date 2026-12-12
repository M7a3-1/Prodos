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


@dataclass(frozen=True)
class KnownNetwork:
    """A network the venue really owns (the baseline).

    List EVERY access point of the venue in `bssids`. A second access point that
    uses the same name but is not listed here will be reported as an evil twin.
    """

    ssid: str
    bssids: tuple[str, ...]
    channel: int | None = None


@dataclass(frozen=True)
class EvilTwinConfig:
    """Settings of the Evil Twin Detector.

    A device is flagged when it advertises the name of a known network, but its
    address is not one of that network's known addresses, in at least
    `min_beacons_in_window` frames within the window.
    """

    window_seconds: int = 5
    min_beacons_in_window: int = 3
    # Signal-strength difference (dB) between the suspect and the real access point
    # that makes the detection more convincing.
    rssi_difference_db: int = 8
    known_networks: tuple[KnownNetwork, ...] = (
        KnownNetwork(ssid="Cafe_WiFi", bssids=("AA:BB:CC:DD:EE:FF",), channel=6),
    )
