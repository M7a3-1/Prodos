"""Input models: one Wi-Fi frame and one batch of frames from a sensor.

These classes implement the "Frame Batch" format from docs/data_contract.md.
Any data that breaks the contract's rules raises a pydantic ValidationError.
"""

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

# MAC address such as AA:BB:CC:DD:EE:FF (upper or lower case hex).
MAC_PATTERN = r"^([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$"

# 802.11 frame types / subtypes we care about.
FRAME_TYPE_MANAGEMENT = 0
SUBTYPE_BEACON = 8
SUBTYPE_DEAUTH = 12


class Frame(BaseModel):
    """One Wi-Fi frame heard by a sensor."""

    model_config = ConfigDict(extra="forbid")

    timestamp_ms: int = Field(ge=0, description="Milliseconds since the sensor booted")
    frame_type: int = Field(ge=0, le=3, description="802.11 frame type (0 = management)")
    frame_subtype: int = Field(ge=0, le=15, description="802.11 frame subtype (12 = deauth, 8 = beacon)")
    addr1: str = Field(pattern=MAC_PATTERN, description="Receiver MAC")
    addr2: str = Field(pattern=MAC_PATTERN, description="Transmitter (source) MAC")
    addr3: str = Field(pattern=MAC_PATTERN, description="BSSID")
    rssi: int = Field(lt=0, description="Signal strength in dBm (negative)")
    channel: int = Field(ge=1, le=14, description="2.4 GHz Wi-Fi channel")
    # Required key, but the value may be null (only beacon frames carry a name).
    ssid: Optional[str] = Field(max_length=32, description="Network name, or null")

    @property
    def is_deauth(self) -> bool:
        return self.frame_type == FRAME_TYPE_MANAGEMENT and self.frame_subtype == SUBTYPE_DEAUTH

    @property
    def is_beacon(self) -> bool:
        return self.frame_type == FRAME_TYPE_MANAGEMENT and self.frame_subtype == SUBTYPE_BEACON


class FrameBatch(BaseModel):
    """A batch of frames sent by one sensor."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"]
    sensor_id: str = Field(min_length=1)
    boot_id: str = Field(min_length=1)
    batch_id: str = Field(min_length=1)
    frames: list[Frame]
