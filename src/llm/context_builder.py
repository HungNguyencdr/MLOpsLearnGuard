"""Assemble a privacy-compliant LLM payload (FR-06). Never send PII."""

from __future__ import annotations

from typing import Any, Mapping

PII_KEYS = frozenset(
    {
        "name",
        "full_name",
        "student_name",
        "first_name",
        "last_name",
        "email",
        "email_address",
        "phone",
        "phone_number",
        "address",
    }
)


class ContextBuilder:
    """Builds the user message from risk, SHAP, and non-PII student signals."""

    def build(
        self,
        shap_payload: Mapping[str, Any],
        student_signals: Mapping[str, Any] | None = None,
        risk_threshold: float = 0.65,
    ) -> dict[str, Any]:
        """Return a JSON-serializable context dict with PII stripped."""
        cleaned_signals = self._strip_pii(student_signals or {})
        top_shap = shap_payload.get("top_shap_features") or {}
        return {
            "student_id": str(shap_payload.get("student_id", "unknown")),
            "risk_score": float(shap_payload.get("risk_score", 0.0)),
            "risk_threshold": float(risk_threshold),
            "top_shap_features": top_shap,
            "student_signals": cleaned_signals,
        }

    def render_user_message(self, context: Mapping[str, Any]) -> str:
        """Render the structured context as the LLM user message."""
        shap_lines = []
        top_shap = context.get("top_shap_features") or {}
        for name, details in top_shap.items():
            shap_lines.append(
                f"- {name}: shap={details.get('shap_value')}, value={details.get('feature_value')}"
            )
        shap_block = "\n".join(shap_lines) if shap_lines else "- (none)"
        signals = context.get("student_signals") or {}
        signal_block = ", ".join(f"{k}={v}" for k, v in signals.items()) or "(none)"
        return (
            f"Student id: {context.get('student_id')}\n"
            f"P(Risk): {context.get('risk_score')} (flag if >= {context.get('risk_threshold')})\n"
            f"Top SHAP features:\n{shap_block}\n"
            f"Additional non-PII signals: {signal_block}\n"
            "Produce the Advisor Brief now."
        )

    @staticmethod
    def _strip_pii(payload: Mapping[str, Any]) -> dict[str, Any]:
        cleaned: dict[str, Any] = {}
        for key, value in payload.items():
            if key.lower() in PII_KEYS:
                continue
            cleaned[key] = value
        return cleaned
