"""Convert a context object to a dict"""

from __future__ import annotations

import json
from app.ai.Context_builder import Context

from app.ai.event_prompt_builder.config import (
    ARABIC_CONTEXT_FREEDOM_INCREMENT,
    CONTEXT_CHARS_PER_FREEDOM_LEVEL,
    DEFAULT_CONTEXT_FREEDOM_LEVEL,
)

def _convertContext(context: Context, max_chars: int) -> dict:

    conDict = context.to_prompt_dict(max_chars=max_chars)
    return conDict

def extractContext(context: Context, freedom_level: int | None = None) -> str:
    """freedom_level default: 5. max chars = freedom_level * 300"""

    if freedom_level is None:
        freedom_level = DEFAULT_CONTEXT_FREEDOM_LEVEL

    if context.lang == "ar":
        freedom_level += ARABIC_CONTEXT_FREEDOM_INCREMENT

    max_chars = freedom_level * CONTEXT_CHARS_PER_FREEDOM_LEVEL

    con = _convertContext(context, max_chars)
    return json.dumps(con, ensure_ascii=False, indent=2, default=str)
