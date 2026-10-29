"""Tests for rule-based fallback and missing/invalid LLM credentials (FR-08)."""

from __future__ import annotations

import pytest

from src.llm.api_client import LLMAPIClient, LLMAPIError
from src.llm.fallback import FallbackHandler, RuleBasedTemplateBrief
from src.llm.schemas import AdvisorBrief


SAMPLE_CONTEXT = {
    "student_id": "1003",
    "risk_score": 0.81,
    "risk_threshold": 0.65,
    "top_shap_features": {
        "avg_score": {"rank": 1.0, "shap_value": 0.22, "feature_value": 31.5},
        "sum_click": {"rank": 2.0, "shap_value": 0.11, "feature_value": 40.0},
    },
}


def test_rule_based_template_returns_structured_brief() -> None:
    brief = RuleBasedTemplateBrief().generate(SAMPLE_CONTEXT)
    assert isinstance(brief, AdvisorBrief)
    assert brief.source == "fallback"
    assert brief.summary
    assert len(brief.risk_factors) >= 1
    assert len(brief.action_plan) >= 1
    assert "1003" in brief.summary


def test_llm_client_raises_when_api_key_missing(tmp_settings) -> None:
    client = LLMAPIClient(settings=tmp_settings)
    with pytest.raises(LLMAPIError, match="No API key"):
        client.generate_brief(SAMPLE_CONTEXT)


def test_fallback_handler_wraps_llm_errors() -> None:
    handler = FallbackHandler()
    brief = handler.brief_from_error(SAMPLE_CONTEXT, error=LLMAPIError("timeout"))
    assert brief.source == "fallback"
    assert "LLMAPIError" in brief.summary
