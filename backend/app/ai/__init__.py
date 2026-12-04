"""AI explanation layer.

Mohamed Ahmed co-owns this package (AGENTS.md section 2). F-4 pulled the
protocol and the offline template provider forward so alerts work without
waiting on the LLM; the LLM provider and the explanation_logs table are still
F-5.
"""

from app.ai.Context_builder import *
from app.ai.event_prompt_builder import *
from app.ai.Reply_checker import *
from app.ai.llm_provider import LLMProvider
from app.ai.explanation import Explanation
from app.ai.template_provider import TemplateProvider

__all__ = [
    "LLMProvider",
    "Explanation",
    "TemplateProvider"
    "ContextBuilder",
    "Context",
    "promptBuilder",
    "check_alert",
    "check_explanation",
    "CheckResult",
    "Failure",
    "retry_feedback"
]