
"""Detection event -> stored Event -> generated Alert.

Deliberately has no WebSocket broadcaster and does not import `mqtt`: the caller
owns fan-out. That keeps the dependency one-way (mqtt -> alerts) instead of
circular, and keeps this module testable with a fake provider and no broker.
"""

import asyncio
import json
import logging
import time
import uuid

from .ai.explanation import Explanation
from .ai.llm_provider import LLMProvider
from .ai.template_provider import TemplateProvider
from .config import settings
from .database import SessionLocal
from .models import Alert, Event, ExplanationLog, Sensor, utcnow
from .schemas import DetectionEvent
from app.ai.Context_builder import ExplainedAlert

log = logging.getLogger(__name__)


def build_provider():
    """LLM when a key is configured, offline template otherwise.

    The key is the only switch on purpose: there is no other way to end up
    calling a model that nobody configured, which matters because a failed call
    silently costs the owner the LLM's tone.
    """
    if settings.llm_api_key:
        if not settings.llm_api_base or not settings.llm_model:
            log.warning(
                "LLM_API_KEY set but LLM_API_BASE/LLM_MODEL missing; using template provider"
            )
        else:
            return LLMProvider(
                base=settings.llm_api_base,
                model=settings.llm_model,
                api_key=settings.llm_api_key,
                timeout=settings.llm_timeout,
            )
    return TemplateProvider()


provider = build_provider()


def _site_id_for(session, sensor_ids: list[str]) -> str | None:
    """File the alert under the site of the event's first sensor.

    An event lists every sensor that saw it; the first one is the reporting
    sensor, so its site owns the alert. An event with no sensors, an unknown
    sensor id or an unassigned sensor all give NULL -- metadata must never block
    the alert insert.
    """
    if not sensor_ids:
        return None

    sensor = session.get(Sensor, sensor_ids[0])
    return sensor.site_id if sensor is not None else None


def _store(
    event: DetectionEvent,
    explanation: Explanation,
    provider_used: str,
    prompt: str | None,
    lang: str,
    latency_ms: int,
    fallback_reason: str | None,
) -> Alert | None:
    with SessionLocal() as session:
        if session.get(Event, event.event_id) is not None:
            log.info("event %s already stored; skipping", event.event_id)
            return None

        session.add(
            Event(
                event_id=event.event_id,
                event_type=event.event_type,
                detected_at=event.detected_at,
                severity=event.severity,
                confidence=event.confidence,
                sensor_ids=list(event.sensor_ids),
                details=dict(event.details),
            )
        )

        alert = Alert(
            alert_id=str(uuid.uuid4()),
            event_id=event.event_id,
            created_at=utcnow(),
            severity=event.severity,
            title=explanation.title,
            explanation=explanation.explanation,
            recommended_action=explanation.recommended_action,
            status="new",
            lang=lang,
        )
        session.add(alert)
        # Same transaction as the alert, and only on the path that actually
        # created one: a replay must not inflate the fine-tuning dataset.
        session.add(
            ExplanationLog(
                event=json.loads(event.model_dump_json()),
                provider_used=provider_used,
                prompt=prompt,
                output={
                    "title": explanation.title,
                    "explanation": explanation.explanation,
                    "recommended_action": explanation.recommended_action,
                },
                lang=lang,
                site_id=_site_id_for(session, list(event.sensor_ids)),
                latency_ms=latency_ms,
                fallback_reason=fallback_reason,
            )
        )

        session.commit()
        return alert


async def handle_detection_event(
    event: DetectionEvent,
    site_id: str,
    lang: str = "en",
) -> Alert | None:
    """Store the event and raise an alert for it.

    Returns None if the event was already processed.
    Falls back to the offline template if the AI provider fails.
    """
    started = time.monotonic()
    fallback_reason = None

    try:
        explanation = await provider.explain(
            event=event,
            site_id=site_id,
            lang=lang,
        )

        provider_used = getattr(provider, "name", "template")
        prompts = (
            provider.get_prompts(event)
            if isinstance(provider, LLMProvider)
            else None
        )

    except Exception as exc:
        log.warning(
            "explanation provider failed (%s); falling back to template",
            type(provider).__name__,
            exc_info=True,
        )

        explanation = await TemplateProvider().explain(event, lang)
        provider_used = "template"
        prompts = None

        fallback_reason = f"{type(exc).__name__}: {exc}"[:200]

    if isinstance(explanation, ExplainedAlert):
        explanation = explanation.to_explanation()

    latency_ms = int((time.monotonic() - started) * 1000)

    return await asyncio.to_thread(
        _store,
        event,
        explanation,
        provider_used,
        prompts,
        lang,
        latency_ms,
        fallback_reason,
    )
