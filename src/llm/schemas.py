"""Shared Pydantic schemas for advisor briefs."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, field_validator


class AdvisorBrief(BaseModel):
    """Structured advisor brief returned by the LLM or the rule-based fallback."""

    summary: str
    risk_factors: list[str]
    action_plan: list[str]
    source: Literal["llm", "fallback"] = "llm"

    @field_validator("risk_factors", "action_plan")
    @classmethod
    def _non_empty_items(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value if item and item.strip()]
        if not cleaned:
            raise ValueError("Must contain at least one non-empty item.")
        return cleaned
