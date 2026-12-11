"""Output model: one detection event produced by the engine.

This class implements the "Detection Event" format from docs/data_contract.md.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

DetectorId = Literal["deauth_detector", "evil_twin_detector"]
AttackType = Literal["deauthentication_flood", "evil_twin"]


@dataclass(frozen=True)
class Detection:
    """The raw result of a detector, before the Event Builder turns it into a DetectionEvent.

    A detector only decides *what* it found. The Event Builder adds the
    event_id and the detection time.
    """

    detector_id: str
    attack_type: str
    severity: int
    confidence: float
    sensor_ids: list[str]
    evidence: dict[str, Any]
    batch_id: str  # the batch that triggered the detection


class DetectionEvent(BaseModel):
    """An alert raised by a detector."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
    event_id: str = Field(min_length=1)
    detector_id: DetectorId
    attack_type: AttackType
    severity: int = Field(ge=1, le=10, description="1 (low) to 10 (critical)")
    confidence: float = Field(ge=0.0, le=1.0)
    detected_at: datetime
    sensor_ids: list[str] = Field(min_length=1)
    # Contents depend on the attack type (see docs/data_contract.md).
    evidence: dict[str, Any]
