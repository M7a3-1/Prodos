"""Synthetic traffic generator that imitates what an ESP32 sensor would send.

It produces frame batches (one per second) in the format defined in
docs/data_contract.md, plus "answer key" labels that say exactly where the
attacks are. The labels are used later by the evaluation module.

Everything is driven by a seed, so the same seed always gives the same data.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

SCHEMA_VERSION = "1.0"
SENSOR_ID = "ESP32_01"
BOOT_ID = "boot_001"
BOOT_OFFSET_MS = 120_000  # the sensor has already been running for 2 minutes

DEAUTH_FLOOD = "deauthentication_flood"
EVIL_TWIN = "evil_twin"

BROADCAST = "FF:FF:FF:FF:FF:FF"

# 802.11 management frame type / subtypes
TYPE_MGMT = 0
SUBTYPE_PROBE_REQUEST = 4
SUBTYPE_BEACON = 8
SUBTYPE_DEAUTH = 12


@dataclass(frozen=True)
class AccessPoint:
    ssid: str
    bssid: str
    channel: int
    base_rssi: int


# The venue's real network (this is what the evil-twin baseline will know).
VENUE_AP = AccessPoint("Cafe_WiFi", "AA:BB:CC:DD:EE:FF", 6, -50)

# Other networks that are always around (neighbours). They are NOT attacks.
NEIGHBOR_APS = [
    AccessPoint("Neighbor_Net", "B8:27:EB:11:22:33", 1, -72),
    AccessPoint("Pharmacy_WiFi", "3C:52:82:AA:BB:01", 11, -78),
]

# The attacker's fake copy of the venue network: same name, different device.
ROGUE_AP = AccessPoint("Cafe_WiFi", "AA:BB:CC:DD:EE:99", 11, -40)

CLIENT_MACS = [
    "11:22:33:44:55:66",
    "22:33:44:55:66:77",
    "33:44:55:66:77:88",
    "44:55:66:77:88:99",
    "5A:6B:7C:8D:9E:AF",
    "6C:7D:8E:9F:A0:B1",
    "7E:8F:90:A1:B2:C3",
    "8A:9B:AC:BD:CE:DF",
]

BEACONS_PER_SECOND = 10  # real access points send about 10 beacons per second
DEAUTH_FLOOD_RSSI = -38  # the attacker is closer to the sensor than the real AP


@dataclass(frozen=True)
class AttackSpec:
    """An attack that is active from start_s up to (not including) end_s."""

    attack_type: str
    start_s: int
    end_s: int


class TrafficGenerator:
    def __init__(self, seed: int | str, sensor_id: str = SENSOR_ID, boot_id: str = BOOT_ID):
        self.rng = random.Random(seed)
        self.sensor_id = sensor_id
        self.boot_id = boot_id

    # ------------------------------------------------------------------ helpers

    def _rssi(self, base: int, spread: float = 2.0) -> int:
        value = round(self.rng.gauss(base, spread))
        return max(-95, min(-1, value))

    @staticmethod
    def _frame(timestamp_ms, subtype, addr1, addr2, addr3, rssi, channel, ssid=None) -> dict:
        return {
            "timestamp_ms": timestamp_ms,
            "frame_type": TYPE_MGMT,
            "frame_subtype": subtype,
            "addr1": addr1,
            "addr2": addr2,
            "addr3": addr3,
            "rssi": rssi,
            "channel": channel,
            "ssid": ssid,
        }

    def _ts(self, second: int, slot: int = 0) -> int:
        """A timestamp inside the given second (slot 0-9 = tenth of a second)."""
        return BOOT_OFFSET_MS + second * 1000 + slot * 100 + self.rng.randint(0, 99)

    def _random_ts(self, second: int) -> int:
        return BOOT_OFFSET_MS + second * 1000 + self.rng.randint(0, 999)

    # --------------------------------------------------------- traffic building

    def _beacons(self, second: int, ap: AccessPoint) -> list[dict]:
        frames = []
        for slot in range(BEACONS_PER_SECOND):
            ts = BOOT_OFFSET_MS + second * 1000 + slot * 100 + self.rng.randint(0, 9)
            frames.append(
                self._frame(ts, SUBTYPE_BEACON, BROADCAST, ap.bssid, ap.bssid,
                            self._rssi(ap.base_rssi), ap.channel, ap.ssid)
            )
        return frames

    def _background(self, second: int) -> list[dict]:
        """Normal traffic: beacons from real networks, client probes, rare legit deauth."""
        frames: list[dict] = []
        for ap in [VENUE_AP, *NEIGHBOR_APS]:
            frames += self._beacons(second, ap)

        # clients looking for networks (probe requests carry no ssid in our format)
        for _ in range(self.rng.randint(1, 4)):
            client = self.rng.choice(CLIENT_MACS)
            frames.append(
                self._frame(self._random_ts(second), SUBTYPE_PROBE_REQUEST, BROADCAST, client,
                            BROADCAST, self._rssi(-65, 5), VENUE_AP.channel)
            )

        # a normal, occasional deauth (a client leaves the network): NOT an attack
        if self.rng.random() < 0.05:
            frames.append(
                self._frame(self._random_ts(second), SUBTYPE_DEAUTH, self.rng.choice(CLIENT_MACS),
                            VENUE_AP.bssid, VENUE_AP.bssid, self._rssi(VENUE_AP.base_rssi),
                            VENUE_AP.channel)
            )
        return frames

    def _deauth_flood(self, second: int) -> list[dict]:
        """The attacker spoofs the venue's address and floods disconnect frames."""
        frames = []
        for _ in range(self.rng.randint(25, 40)):
            target = self.rng.choice(CLIENT_MACS + [BROADCAST])
            frames.append(
                self._frame(self._random_ts(second), SUBTYPE_DEAUTH, target, VENUE_AP.bssid,
                            VENUE_AP.bssid, self._rssi(DEAUTH_FLOOD_RSSI), VENUE_AP.channel)
            )
        return frames

    def _evil_twin(self, second: int) -> list[dict]:
        """A fake access point advertises the venue's network name."""
        return self._beacons(second, ROGUE_AP)

    # -------------------------------------------------------------- main entry

    def generate(self, duration_s: int, attacks: list[AttackSpec]) -> tuple[list[dict], dict]:
        """Return (batches, labels) for `duration_s` seconds of traffic."""
        batches: list[dict] = []
        batch_labels: dict[str, list[str]] = {}

        def batch_id(second: int) -> str:
            return f"batch_{second + 1:06d}"

        for second in range(duration_s):
            frames = self._background(second)
            active: list[str] = []
            for attack in attacks:
                if attack.start_s <= second < attack.end_s:
                    active.append(attack.attack_type)
                    if attack.attack_type == DEAUTH_FLOOD:
                        frames += self._deauth_flood(second)
                    elif attack.attack_type == EVIL_TWIN:
                        frames += self._evil_twin(second)
                    else:
                        raise ValueError(f"Unknown attack type: {attack.attack_type}")

            frames.sort(key=lambda f: f["timestamp_ms"])
            bid = batch_id(second)
            batches.append(
                {
                    "schema_version": SCHEMA_VERSION,
                    "sensor_id": self.sensor_id,
                    "boot_id": self.boot_id,
                    "batch_id": bid,
                    "frames": frames,
                }
            )
            batch_labels[bid] = active

        attack_list = []
        for attack in attacks:
            end_s = min(attack.end_s, duration_s)
            info = {
                "attack_type": attack.attack_type,
                "start_second": attack.start_s,
                "end_second": end_s,
                "start_batch": batch_id(attack.start_s),
                "end_batch": batch_id(end_s - 1),
            }
            if attack.attack_type == DEAUTH_FLOOD:
                info["source_mac"] = VENUE_AP.bssid
                info["bssid"] = VENUE_AP.bssid
            else:
                info["ssid"] = ROGUE_AP.ssid
                info["suspect_bssid"] = ROGUE_AP.bssid
                info["known_bssids"] = [VENUE_AP.bssid]
            attack_list.append(info)

        labels = {
            "sensor_id": self.sensor_id,
            "num_batches": duration_s,
            "attacks": attack_list,
            "batch_labels": batch_labels,
        }
        return batches, labels
