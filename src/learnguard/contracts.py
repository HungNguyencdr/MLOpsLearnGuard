"""Shared API/data contracts. No target or future fields belong in FEATURES."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from typing import Any

PREDICTION_SCHEMA_VERSION = "learnguard-ml-prediction-v1"
CUTOFF_DAY = 27
FEATURE_SCHEMA_VERSION = "oulad-notebook-day27-v2"
STATIC_FEATURES = (
    "gender",
    "region",
    "highest_education",
    "imd_band",
    "age_band",
    "num_of_prev_attempts",
    "studied_credits",
    "disability",
    "date_registration",
)
VLE_ACTIVITY_TYPES = (
    "dataplus",
    "dualpane",
    "externalquiz",
    "forumng",
    "glossary",
    "homepage",
    "htmlactivity",
    "oucollaborate",
    "oucontent",
    "ouelluminate",
    "ouwiki",
    "page",
    "questionnaire",
    "quiz",
    "resource",
    "sharedsubpage",
    "subpage",
    "url",
)
VLE_FEATURES = ("vle_total_clicks", "vle_active_days", "vle_distinct_resources") + tuple(
    f"vle_click_{activity}" for activity in VLE_ACTIVITY_TYPES
)
ASSESSMENT_FEATURES = (
    "assess_submitted_count",
    "assess_cma_avg_score",
    "assess_avg_days_late",
    "assess_cma_avg_score",
)
FEATURES = STATIC_FEATURES + VLE_FEATURES + ASSESSMENT_FEATURES
PREDICTION_STATUSES = {"READY", "INSUFFICIENT_DATA", "PREDICTION_FAILED"}
BRIEF_STATUSES = {"BRIEF_VALIDATED", "BRIEF_FALLBACK", "BRIEF_FAILED"}


@dataclass(frozen=True)
class StudentKey:
    id_student: str
    code_module: str
    code_presentation: str

    def __post_init__(self) -> None:
        if not all((self.id_student, self.code_module, self.code_presentation)):
            raise ValueError("student key fields are required")


@dataclass(frozen=True)
class FeatureSnapshot:
    snapshot_id: str
    student_key: StudentKey
    cutoff_day: int
    schema_version: str
    features: dict[str, Any]
    source_refs: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.cutoff_day != CUTOFF_DAY or self.schema_version != FEATURE_SCHEMA_VERSION:
            raise ValueError("cutoff/schema mismatch")
        if set(self.features) != set(FEATURES):
            raise ValueError("feature allowlist mismatch")
        if any(value is None for value in self.features.values()):
            raise ValueError("features cannot be null")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RiskFactor:
    feature: str
    observed_value: int | float | str
    shap_value: float
    evidence_id: str
    source_refs: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.feature not in FEATURES or not self.evidence_id:
            raise ValueError("invalid risk factor")
        if not math.isfinite(self.shap_value):
            raise ValueError("SHAP value must be finite")


@dataclass(frozen=True)
class AssistantClaim:
    """Internal claim representation used by output guardrails (not an API model)."""

    claim_text: str
    evidence_refs: tuple[str, ...] = ()
    related_feature: str | None = None
    numeric_values: tuple[float, ...] = ()
    verification_status: str = "unverified"

    def __post_init__(self) -> None:
        if not self.claim_text.strip():
            raise ValueError("claim_text is required")
        if self.related_feature is not None and self.related_feature not in FEATURES:
            raise ValueError("unsupported claim feature")
        if self.verification_status not in {"verified", "unverified", "rejected"}:
            raise ValueError("unsupported claim verification status")
        if any(not math.isfinite(value) for value in self.numeric_values):
            raise ValueError("claim numeric values must be finite")


@dataclass(frozen=True)
class SHAPMetadata:
    explained_class: str
    output_space: str
    base_value: float
    contribution_scope: str

    def __post_init__(self) -> None:
        if self.explained_class != "at_risk":
            raise ValueError("unsupported explained class")
        if self.output_space not in {"raw", "probability"}:
            raise ValueError("unsupported SHAP output space")
        if not math.isfinite(self.base_value):
            raise ValueError("SHAP base value must be finite")
        if self.contribution_scope not in {"top_k", "all_features"}:
            raise ValueError("unsupported SHAP contribution scope")


@dataclass(frozen=True)
class RiskPrediction:
    prediction_id: str
    student_key: StudentKey
    cutoff_day: int
    status: str
    model_version: str
    feature_snapshot_id: str
    risk_score: float | None = None
    predicted_label: int | None = None
    threshold: float | None = None
    risk_factors: list[RiskFactor] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    is_demo: bool = False
    schema_version: str = PREDICTION_SCHEMA_VERSION
    shap: SHAPMetadata | None = None

    def __post_init__(self) -> None:
        if self.cutoff_day != CUTOFF_DAY or self.status not in PREDICTION_STATUSES:
            raise ValueError("invalid cutoff/status")
        if not self.model_version or not self.feature_snapshot_id:
            raise ValueError("version and snapshot are required")
        if self.status == "READY":
            if self.risk_score is None or self.threshold is None:
                raise ValueError("READY requires score and threshold")
            if not 0 <= self.risk_score <= 1 or not 0 <= self.threshold <= 1:
                raise ValueError("score/threshold out of range")
            if self.predicted_label != int(self.risk_score >= self.threshold):
                raise ValueError("label must derive from threshold")
        elif any(x is not None for x in (self.risk_score, self.threshold, self.predicted_label)):
            raise ValueError("non-READY prediction cannot carry a score")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@lru_cache(maxsize=1)
def _prediction_validator():
    import json
    from importlib.resources import files

    from jsonschema import Draft202012Validator

    schema_path = files("learnguard").joinpath("ml_prediction.schema.json")
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def validate_prediction_schema(prediction: dict[str, Any]) -> None:
    _prediction_validator().validate(prediction)


@dataclass(frozen=True)
class AdvisorBrief:
    brief_id: str
    prediction_id: str
    status: str
    summary: str
    observations: list[dict[str, Any]]
    uncertainties: list[str]
    suggested_support_options: list[str]
    requires_human_review: bool
    prompt_version: str
    guidelines_version: str
    generation_method: str
    version: int = 1
    provider_model: str | None = None
    latency_ms: int | None = None
    validation_status: str = "not_checked"

    def __post_init__(self) -> None:
        if self.status not in BRIEF_STATUSES or not self.requires_human_review:
            raise ValueError("invalid brief status/review flag")
        if self.status == "BRIEF_FALLBACK" and self.generation_method != "rule_template":
            raise ValueError("fallback must be labeled")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AdvisorReview:
    brief_id: str
    base_version: int
    decision: str
    actor_id: str
    reason: str
    edited_text: str | None = None

    def __post_init__(self) -> None:
        if isinstance(self.base_version, bool) or self.base_version < 1:
            raise ValueError("base_version must be a positive integer")
        if self.decision not in {"approve", "edit", "reject"}:
            raise ValueError("invalid review decision")
        if not isinstance(self.reason, str) or not self.reason.strip():
            raise ValueError("reason required")
        if self.decision == "edit" and (
            not isinstance(self.edited_text, str) or not self.edited_text.strip()
        ):
            raise ValueError("edit requires edited_text")
        if self.edited_text is not None and not isinstance(self.edited_text, str):
            raise ValueError("edited_text must be a string")


@dataclass(frozen=True)
class CaseDecision:
    prediction_id: str
    disposition: str
    actor_id: str
    reason: str
    action_owner: str | None = None
    follow_up_day: str | None = None

    def __post_init__(self) -> None:
        if self.disposition not in {"intervene", "monitor", "dismiss"}:
            raise ValueError("invalid case decision")
        if not isinstance(self.reason, str) or not self.reason.strip():
            raise ValueError("reason required")
        if self.action_owner is not None and not isinstance(self.action_owner, str):
            raise ValueError("action_owner must be a string")
        if self.follow_up_day is not None and not isinstance(self.follow_up_day, str):
            raise ValueError("follow_up_day must be a string")
        if self.disposition == "intervene" and (
            not isinstance(self.action_owner, str) or not self.action_owner.strip()
        ):
            raise ValueError("intervention requires owner")
