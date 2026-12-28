"""
Main prompt builder for the event-explanation path for ai.
It handles system prompts, event injection, and context injection.
"""

from __future__ import annotations

from pathlib import Path

from app.ai.Context_builder import Context
from app.schemas import DetectionEvent

from app.ai.event_prompt_builder.config import (
    ARABIC_LANGUAGE,
    DEFAULT_LANGUAGE,
    ENGLISH_LANGUAGE,
    USER_PROMPT_TEMP,
    USER_PROMPT_TEMP_AR,
    USER_PROMPT_TEMP_NO_CONTEXT,
    USER_PROMPT_TEMP_NO_CONTEXT_AR,
)
from app.ai.event_prompt_builder.context import extractContext
from app.ai.event_prompt_builder.event import extractEventInfo
from app.ai.event_prompt_builder.systemPrompt import pickPrompt
from app.ai.event_prompt_builder.tokenCounter import tokenCounter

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
        lang: str = DEFAULT_LANGUAGE
    ) -> tuple[str, int]:
        """Returns a full user prompt containing a given detection event and its context if provided."""

        evStr = self._getEvent(event=event, compact=event_compact)

        if lang == ENGLISH_LANGUAGE:
            if context:
                self._USER_TEMP = USER_PROMPT_TEMP
                conStr = self._getContext(context=context, freedom_level=context_freedom_level)
            else:
                self._USER_TEMP = USER_PROMPT_TEMP_NO_CONTEXT
                conStr = None
        elif lang == ARABIC_LANGUAGE:
            if context:
                self._USER_TEMP = USER_PROMPT_TEMP_AR
                conStr = self._getContext(context=context, freedom_level=context_freedom_level)
            else:
                self._USER_TEMP = USER_PROMPT_TEMP_NO_CONTEXT_AR
                conStr = None

        kwargs = {
            "event": evStr,
            "context": conStr
            }
        userPrompt = self._USER_TEMP.format(**kwargs)
        tokenCount = self._token_counter.count(userPrompt)

        return userPrompt, tokenCount
