"Converts from dicts to objects the prompt buildr can use"

import uuid
from datetime import datetime, timedelta

from app.ai.Context_builder import *
from app.ai.Context_builder import Incident, SiteState
from app.ai.Context_builder.Incidents import incident_key
from app.ai.Context_builder.types import ensure_utc
from app.schemas import DetectionEvent

def _dt(s: str) -> datetime:
    return ensure_utc(datetime.fromisoformat(s.replace("Z", "+00:00")))

def toEvent(eventDict: dict) -> DetectionEvent:
    eventDict["detected_at"] = _dt(eventDict["detected_at"])
    event = DetectionEvent.model_validate(eventDict)
    return event

def toContext(contextDict: dict, event_id: str, site_id: str = "default") -> Context:
    d = contextDict
    ev, inc, s = d["event"], d["incident"], d["site"]
    sensor_ids = [a["id"] for a in d["affected_sensors"]]
    detected_at = _dt(ev["detected_at_utc"])

    event = DetectionEvent(
        event_id=event_id, # not in the context dict
        event_type=ev["type"],
        detected_at=detected_at,
        severity=ev["severity"],
        confidence=ev["confidence"],
        sensor_ids=sensor_ids,
        details=ev["details"],
    )
    key = incident_key(event)

    current = Incident(
        incident_id=str(uuid.uuid4()),
        site_id=site_id,
        incident_key=key,
        event_type=event.event_type,
        first_seen_at=_dt(inc["first_seen_utc"]),
        last_seen_at=_dt(inc["last_seen_utc"]),
        event_count=inc["incident_event_count"],
        max_severity=inc["max_severity"],
        max_confidence=inc["confidence"],
        sensor_ids=sensor_ids,
    )

    related = []
    for i, r in enumerate(d["related_incidents"]):
        seen = detected_at - timedelta(hours=r["hours_ago"])
        related.append(Incident(
            incident_id=str(uuid.uuid4()),
            site_id=site_id,
            incident_key=key if r["same_source"] else f"{r['event_type']}:related-{i}",
            event_type=r["event_type"],
            first_seen_at=seen,
            last_seen_at=seen,
            event_count=r["event_count"],
            max_severity=r["max_severity"],
            max_confidence=0.0,              # not in the prompt dict
        ))

    # the prompt's site.sensors has no ids; recover them from affected_sensors where possible
    ids = {(a["name"], a["location"]): a["id"] for a in d["affected_sensors"]}
    site = SiteState(
        site_id=site_id,
        found=s["known_found"],
        name=s["name"],
        business_type=s["type"],
        wifi_ssids=s["wifi_names"],
        known_access_points=s["known_access_points"],
        notes=s.get("notes"),
        sensors=[{"id": ids.get((x["name"], x["location"])), "name": x["name"],
                  "location": x["location"], "status": x["status"], "last_seen_at": None}
                 for x in s.get("sensors", [])],
    )

    return Context(
        event=event,
        site_id=site_id,
        lang=d["language"],
        current=current,
        related=related,
        site=site,
        explained_alert=None,
        is_new_incident=inc["is_new_incident"],
        warnings=list(d["data_warnings"]),
        built_at=detected_at,                # makes hours_ago reproduce exactly
    )