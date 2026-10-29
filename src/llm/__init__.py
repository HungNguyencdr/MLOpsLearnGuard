"""LLM advisor-brief generation with structured output and rule-based fallback."""

from src.llm.api_client import LLMAPIClient
from src.llm.schemas import AdvisorBrief
from src.llm.context_builder import ContextBuilder
from src.llm.fallback import FallbackHandler, RuleBasedTemplateBrief
from src.llm.prompt_engine import PromptEngine

__all__ = [
    "AdvisorBrief",
    "ContextBuilder",
    "FallbackHandler",
    "LLMAPIClient",
    "PromptEngine",
    "RuleBasedTemplateBrief",
]
