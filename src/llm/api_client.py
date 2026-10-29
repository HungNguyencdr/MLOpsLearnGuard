"""External LLM client with structured Advisor Brief output (FR-06, FR-08)."""

from __future__ import annotations

from typing import Any, Literal, Mapping

from config.settings import Settings, get_settings
from src.llm.context_builder import ContextBuilder
from src.llm.prompt_engine import PromptEngine
from src.llm.schemas import AdvisorBrief


class LLMAPIError(RuntimeError):
    """Raised when the external LLM cannot produce a valid structured brief."""


class LLMAPIClient:
    """Invokes OpenAI or Gemini with a JSON schema matching AdvisorBrief."""

    def __init__(
        self,
        settings: Settings | None = None,
        prompt_engine: PromptEngine | None = None,
        context_builder: ContextBuilder | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.prompt_engine = prompt_engine or PromptEngine(self.settings.prompt_version)
        self.context_builder = context_builder or ContextBuilder()

    def generate_brief(
        self,
        shap_payload: Mapping[str, Any],
        student_signals: Mapping[str, Any] | None = None,
        risk_threshold: float | None = None,
    ) -> AdvisorBrief:
        """Call the configured provider; raise LLMAPIError on any failure."""
        if not self.settings.has_llm_credentials:
            raise LLMAPIError(
                f"No API key configured for provider '{self.settings.llm_provider}'."
            )

        threshold = (
            self.settings.risk_threshold if risk_threshold is None else risk_threshold
        )
        context = self.context_builder.build(
            shap_payload, student_signals=student_signals, risk_threshold=threshold
        )
        system_prompt = self.prompt_engine.system_prompt()
        user_message = self.context_builder.render_user_message(context)

        try:
            if self.settings.llm_provider == "gemini":
                return self._invoke_gemini(system_prompt, user_message)
            return self._invoke_openai(system_prompt, user_message)
        except LLMAPIError:
            raise
        except Exception as exc:  # noqa: BLE001 — any provider failure must trip fallback
            raise LLMAPIError(str(exc)) from exc

    def _invoke_openai(self, system_prompt: str, user_message: str) -> AdvisorBrief:
        from langchain_openai import ChatOpenAI

        llm = ChatOpenAI(
            api_key=self.settings.openai_api_key,
            model=self.settings.openai_model,
            temperature=0.2,
            timeout=self.settings.llm_timeout_seconds,
            max_retries=self.settings.llm_max_retries,
        )
        structured = llm.with_structured_output(AdvisorBrief)
        result = structured.invoke(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ]
        )
        return self._coerce_brief(result, source="llm")

    def _invoke_gemini(self, system_prompt: str, user_message: str) -> AdvisorBrief:
        from langchain_google_genai import ChatGoogleGenerativeAI

        llm = ChatGoogleGenerativeAI(
            google_api_key=self.settings.gemini_api_key,
            model=self.settings.gemini_model,
            temperature=0.2,
            timeout=self.settings.llm_timeout_seconds,
            max_retries=self.settings.llm_max_retries,
        )
        structured = llm.with_structured_output(AdvisorBrief)
        result = structured.invoke(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ]
        )
        return self._coerce_brief(result, source="llm")

    @staticmethod
    def _coerce_brief(result: Any, source: Literal["llm", "fallback"]) -> AdvisorBrief:
        if isinstance(result, AdvisorBrief):
            result.source = source
            return result
        if isinstance(result, dict):
            result["source"] = source
            return AdvisorBrief.model_validate(result)
        raise LLMAPIError(f"Unexpected structured-output type: {type(result)!r}")
