"""
Main testing for the whole event flow on the 50 test events.
Alerts are written into the alerts sub folder.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime
from pathlib import Path

from app.alerts import handle_detection_event
from app.schemas import DetectionEvent
from app.models import Alert, SiteProfile
from app.ai.Context_builder.database import Database

DATA_BASE = Path(__file__).resolve().parent / "data"
RESULTS_BASE = Path(__file__).resolve().parent / "alerts"


def _parse_dt(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _addSite(profile: dict) -> None:
    data = dict(profile)
    for key in ("created_at", "updated_at"):
        data[key] = _parse_dt(data[key])
    with Database().session() as s:
        s.merge(SiteProfile(**data))
        s.commit()


def _loadEvents(jsonFile: str) -> list[tuple[str, str, list[DetectionEvent]]]:
    path = DATA_BASE / f"{jsonFile}.json"
    with open(path, "r", encoding="utf-8") as file:
        fullData = json.load(file)

    eventData = []
    for row in fullData["sites"]:
        profile = row["profile"]
        _addSite(profile)
        events = [DetectionEvent(**ev) for ev in row["events"]]
        eventData.append((profile["site_id"], profile["primary_language"], events))
    return eventData


async def _testEvents(
    eventData: list[tuple[str, str, list[DetectionEvent]]],
) -> dict[str, list[Alert | None]]:
    tested: dict[str, list[Alert | None]] = {}
    for site_id, lang, events in eventData:
        tested[site_id] = []
        for event in events:
            tested[site_id].append(await handle_detection_event(event, site_id, lang))
    return tested


def _writeAlerts(resultFile: str, alerts: dict[str, list[Alert | None]]) -> None:
    RESULTS_BASE.mkdir(exist_ok=True)
    path = RESULTS_BASE / f"{resultFile}.txt"
    count = 0

    with open(path, "w", encoding="utf-8") as file:
        for site_id, als in alerts.items():
            file.write(f"========================= Site ID: {site_id} =========================\n")
            for al in als:
                count += 1
                if not al:
                    body = "(no alert returned: duplicate event_id or handler skipped it)"
                else:
                    body = json.dumps(al.to_dict(), ensure_ascii=False, indent=2, default=str)
                file.write(f"\n===== Event: {count} =====\n{body}\n\n==============\n")
        file.write("======================================= END =======================================")


def run_flow(dataFileJson: str, resultFileTxt: str) -> None:
    eventData = _loadEvents(dataFileJson)
    testAlerts = asyncio.run(_testEvents(eventData))
    _writeAlerts(resultFileTxt, testAlerts)
    print(f"Done, alerts written to {RESULTS_BASE / (resultFileTxt + '.txt')}")


if __name__ == "__main__":
    run_flow("dataV1", "results")