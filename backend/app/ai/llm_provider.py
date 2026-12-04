"""LLM explanations over any OpenAI-compatible chat-completions endpoint.

Deliberately not the `openai` SDK: the spec only needs base URL + model + key, and
a raw POST is ~30 lines. That keeps the provider swappable (OpenAI, Ollama,
LM Studio, vLLM, a mock) without a dependency per vendor.

Every failure mode raises. `alerts.handle_detection_event` catches, logs a
warning and falls back to the template, so an unreachable model costs tone, not
the alert.
"""

import json
import logging

import httpx

from ..schemas import DetectionEvent
from .explanation import Explanation

# from prompt import build_prompt, get_system_prompt

from app.ai.event_prompt_builder import *
from app.ai.Context_builder import *
from app.ai.Reply_checker import *

log = logging.getLogger(__name__)

prompt_builder = promptBuilder()
context_builder = ContextBuilder()

MAX_PROMPT_TOKENS = 1900
UNIFIED_SYS_PROMPT_VERSION = "2.2"
MAX_RETRY_COUNT = 2

# def _extract(content: str) -> Explanation:
#     """Pull the three fields out of a reply that may be fenced or chatty."""
#     text = content.strip()
#     if text.startswith("```"):
#         # ```json ... ``` or ``` ... ```
#         text = text.split("\n", 1)[-1] if "\n" in text else text
#         text = text.rsplit("```", 1)[0].strip()

#     start, end = text.find("{"), text.rfind("}")
#     if start == -1 or end <= start:
#         raise ValueError(f"no JSON object in reply: {content[:200]!r}")
#     data = json.loads(text[start : end + 1])

#     fields = {
#         key: str(data[key]).strip()
#         for key in ("title", "explanation", "recommended_action")
#         if data.get(key)
#     }
#     if len(fields) != 3:
#         raise ValueError(f"reply missing fields, got {sorted(fields)}")
#     return Explanation(**fields)

def _build_prompts(event: DetectionEvent, context: Context = None, lang: str = "en") -> tuple[str, str, int]:
    """returns system, user prompts, and total token count in order in a tuple."""

    total_token_count = 0
    context_freedom_level = 4
    min_context_freedom = 2

    sys_prompt = prompt_builder.getSystemPrompt(lang=lang, version=UNIFIED_SYS_PROMPT_VERSION)

    total_token_count += sys_prompt[1]

    user_prompt = prompt_builder.getUserPrompt(event=event, context=context, lang=lang)

    while((user_prompt[1] + total_token_count) > MAX_PROMPT_TOKENS):
        if context_freedom_level < min_context_freedom:
            user_prompt = prompt_builder.getUserPrompt(
                event=event, event_compact=True, context=context, context_freedom_level=min_context_freedom, lang=lang
            )
            break

        user_prompt = prompt_builder.getUserPrompt(
            event=event, context=context, context_freedom_level=context_freedom_level, lang=lang
            )
        context_freedom_level -= 1
    total_token_count += user_prompt[1]

    return sys_prompt[0], user_prompt[0], total_token_count

class LLMProvider:
    """Chat-completions provider. Raises on any failure so the caller can fall back."""

    name = "llm"

    def __init__(self, base: str, model: str, api_key: str, timeout: float = 5.0) -> None:
        self._url = f"{base.rstrip('/')}/chat/completions"
        self._model = model
        self._key = api_key
        self._timeout = timeout
        self._prompts: tuple[str, str, int] | None = None

    def get_prompts(self) -> str:
        if self._prompts:
            return f"System:\n{self._prompts[0]}\nUser:\n{self._prompts[1]}\nTokens: {self._prompts[2]}"
        return ""

    async def _call_model(self, client: httpx.AsyncClient, system: str, user: str) -> str:
        payload = {
            "model": self._model,
            "temperature": 0.3,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        response = await client.post(
            self._url,
            json=payload,
            headers={
                "Authorization": f"Bearer {self._key}",
                "Content-Type": "application/json",
            },
        )
        response.raise_for_status()
        body = response.json()
        try:
            return body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError(f"unexpected chat-completions shape: {body}") from exc

    async def explain(
        self,
        event: DetectionEvent,
        site_id: str,
        lang: str = "en",
    ) -> Explanation | ExplainedAlert:
        context = await context_builder.abuild(event=event, site_id=site_id, lang=lang)

        if context.explained_alert:
            return context.explained_alert

        system, user, tokens = _build_prompts(event=event, context=context, lang=lang)
        self._prompts = (system, user, tokens)

        evidence = context.evidence() or None
        feedback_header = "\nThese are some reasons that makes an explanation get rejected, make sure to avoid them: "
        feedback = ""
        last_failure = None

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            for _attempt in range(MAX_RETRY_COUNT + 1):
                content = await self._call_model(client, system, user + feedback)
                result = check_alert(reply=content, event=event, lang=lang, evidence=evidence)

                if result.ok:
                    return result.explanation

                last_failure = result
                if not feedback:
                    feedback = feedback_header
                feedback = feedback + "\n" + result.retry_feedback()

        # maximum retries reached: raise so the caller falls back to the template.
        raise ValueError(f"LLM reply failed checker after {MAX_RETRY_COUNT + 1} attempts: {last_failure}")