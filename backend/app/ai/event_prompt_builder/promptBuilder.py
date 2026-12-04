"""
Main prompt builder for the event-explanation path for ai.
It handles system prompts, event injection, and context injection.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.ai.Context_builder import Context
from app.schemas import DetectionEvent

from app.ai.event_prompt_builder.context import extractContext
from app.ai.event_prompt_builder.event import extractEventInfo
from app.ai.event_prompt_builder.systemPrompt import pickPrompt
from app.ai.event_prompt_builder.tokenCounter import tokenCounter

_DEFAULT_USER_PROMPT_TEMP = """Detected event:\n{event}\nEach event belongs to an incident that represents an aggregation of related events including the given event, the event context consists of the event's incident, other related incidents by either the incident keys or the severity of them, the context also includes a summary about the site we're monitoring, it may also contain additional notes, here's the event context, use it to provide a more specialized and useful alert:\n{context}\nExplain the detection event using the given 'alert' structure."""
_USER_PROMPT_TEMP_NO_CONTEXT = """Detected event:\n{event}\nExplain the detection event using the given 'alert' structure."""

_DEFAULT_USER_PROMPT_TEMP_AR = """الحدث اللي اتكشف (البيانات بالإنجليزي):\n{event}\nكل حدث بيتبع incident، والـ incident دي تجميع لأحداث مرتبطة ببعض، وفيها الحدث ده. سياق الحدث بيتكوّن من الـ incident بتاعته، وincidents تانية مرتبطة بيها سواء بنفس الـ incident key أو بدرجة الخطورة، وكمان فيه ملخص عن الموقع اللي بنراقبه، وممكن يكون فيه ملاحظات إضافية. ده سياق الحدث (بالإنجليزي)، استخدمه عشان تكتب تنبيه أدق وأنفع:\n{context}\nاشرح الحدث باستخدام هيكل 'alert' المطلوب."""
_USER_PROMPT_TEMP_NO_CONTEXT_AR = """الحدث اللي اتكشف (البيانات بالإنجليزي):\n{event}\nاشرح الحدث باستخدام هيكل 'alert' المطلوب."""

class promptBuilder:

    def __init__(self):
        self._USER_TEMP: str
        self._token_counter: tokenCounter = tokenCounter()

    # ==== Helpers
    def _getContext(self, context: Context, freedom_level: int | None) -> str:
            cont = extractContext(context=context, freedom_level=freedom_level)
            return cont
    
    def _getEvent(self, event: DetectionEvent, compact: bool | None) -> str:
        ev = extractEventInfo(event=event, compact=compact)
        return ev

    def countTokens(self, text: str) -> int:
        return self._token_counter.count(text)

    # ==== main
    def getSystemPrompt(self, lang: str | None, version: str | None = None, path: Path | None = None) -> tuple[str, int]:
        """Returns a selected system prompt and its token count"""
        if not path:
            sysPrompt = pickPrompt(lang=lang, version=version)
        else:
            sysPrompt = pickPrompt(lang=lang, version=version, jsonPath=path)

        tokenCount = self.countTokens(sysPrompt)
        return (sysPrompt, tokenCount)

    def getUserPrompt(
        self, event: DetectionEvent, context: Context | None = None,
        event_compact: bool | None = None, context_freedom_level: int | None = None,
        lang: str = "en"
    ) -> tuple[str, int]:
        """Returns a full user prompt containing a given detection event and its context if provided."""
        
        evStr = self._getEvent(event=event, compact=event_compact)

        if lang == "en":
            if context:
                self._USER_TEMP = _DEFAULT_USER_PROMPT_TEMP
                conStr = self._getContext(context=context, freedom_level=context_freedom_level)
            else:
                self._USER_TEMP = _USER_PROMPT_TEMP_NO_CONTEXT
                conStr = None
        elif lang == "ar":
            if context:
                self._USER_TEMP = _DEFAULT_USER_PROMPT_TEMP_AR
                conStr = self._getContext(context=context, freedom_level=context_freedom_level)
            else:
                self._USER_TEMP = _USER_PROMPT_TEMP_NO_CONTEXT_AR
                conStr = None

        kwargs = {
            "event": evStr,
            "context": conStr
            }
        userPrompt = self._USER_TEMP.format(**kwargs)
        tokenCount = self._token_counter.count(userPrompt)

        return userPrompt, tokenCount