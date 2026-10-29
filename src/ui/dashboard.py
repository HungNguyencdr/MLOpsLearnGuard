"""Advisor dashboard: risk list, SHAP drivers, and advisor brief (FR-04)."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from config.settings import PROJECT_ROOT, get_settings
from src.core.orchestrator import OrchestratorService, StudentCase
from src.ui.hitl_review import render_hitl_review

DEFAULT_FEATURES_PATH = PROJECT_ROOT / "data" / "processed" / "sample_features.csv"


def _ensure_session() -> None:
    if "advisor_user_id" not in st.session_state:
        st.session_state.advisor_user_id = "advisor-001"
    if "completed_cases" not in st.session_state:
        st.session_state.completed_cases = []
    if "last_action" not in st.session_state:
        st.session_state.last_action = None
    if "inference_error" not in st.session_state:
        st.session_state.inference_error = None


def _get_orchestrator() -> OrchestratorService | None:
    if "orchestrator" in st.session_state:
        return st.session_state.orchestrator
    return None


def _load_features(upload: Any) -> pd.DataFrame:
    if upload is not None:
        return pd.read_csv(upload)
    if DEFAULT_FEATURES_PATH.exists():
        return pd.read_csv(DEFAULT_FEATURES_PATH)
    raise FileNotFoundError(
        f"No inference CSV provided and default sample missing at {DEFAULT_FEATURES_PATH}."
    )


def _run_batch(frame: pd.DataFrame) -> None:
    settings = get_settings()
    try:
        orchestrator = OrchestratorService(settings=settings)
        orchestrator.run_inference(frame)
        st.session_state.orchestrator = orchestrator
        st.session_state.inference_error = None
        st.session_state.last_action = f"Loaded {len(orchestrator.queue)} at-risk students."
    except FileNotFoundError as exc:
        st.session_state.inference_error = str(exc)
        st.session_state.pop("orchestrator", None)
    except Exception as exc:  # noqa: BLE001 — surface inference failures in the UI
        st.session_state.inference_error = f"{type(exc).__name__}: {exc}"
        st.session_state.pop("orchestrator", None)


def _render_shap(case: StudentCase) -> None:
    st.markdown("**Top SHAP features**")
    rows = []
    for name, details in (case.top_shap_features or {}).items():
        rows.append(
            {
                "feature": name,
                "shap_value": details.get("shap_value"),
                "feature_value": details.get("feature_value"),
            }
        )
    if rows:
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("No SHAP values available for this student.")


def _render_brief(case: StudentCase) -> None:
    brief = case.advisor_brief or {}
    source = brief.get("source", "unknown")
    st.markdown(f"**Advisor brief** (`{source}`)")
    st.write(brief.get("summary", ""))
    st.markdown("Risk factors")
    for item in brief.get("risk_factors") or []:
        st.markdown(f"- {item}")
    st.markdown("Action plan")
    for item in brief.get("action_plan") or []:
        st.markdown(f"1. {item}")


def render_dashboard() -> None:
    """Main Streamlit view. Queue lives in `st.session_state` so HITL clicks persist."""
    _ensure_session()
    settings = get_settings()

    st.title("LearnGuard")
    st.caption("Student Success Early-Warning Assistant — inference & advisor review")

    with st.sidebar:
        st.header("Session")
        st.session_state.advisor_user_id = st.text_input(
            "Advisor user id",
            value=st.session_state.advisor_user_id,
        )
        st.write(f"Risk threshold: **{settings.risk_threshold:.2f}**")
        st.write(f"VLE cutoff: **date ≤ {settings.vle_date_cutoff}**")
        st.write(f"Model version: `{settings.model_version}`")
        upload = st.file_uploader("Inference CSV (processed Kaggle features)", type=["csv"])
        if st.button("Run inference batch", type="primary"):
            try:
                frame = _load_features(upload)
                _run_batch(frame)
            except FileNotFoundError as exc:
                st.session_state.inference_error = str(exc)
            st.rerun()

        if st.session_state.last_action:
            st.success(st.session_state.last_action)

    if st.session_state.inference_error:
        st.error(st.session_state.inference_error)
        st.info("Place `models/lgb_model.pkl` and `models/feature_names.json` from Kaggle, then rerun.")
        return

    orchestrator = _get_orchestrator()
    if orchestrator is None:
        st.info("Upload a processed feature CSV (or use the bundled sample) and run an inference batch.")
        return

    queue = orchestrator.queue
    st.subheader("At-risk student queue")
    if not queue:
        st.success("Queue is empty. All flagged cases have been reviewed, or none met the threshold.")
        completed = st.session_state.get("completed_cases") or []
        if completed:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "student_id": item.student_id,
                            "risk_score": item.risk_score,
                            "status": item.status,
                        }
                        for item in completed
                    ]
                ),
                use_container_width=True,
                hide_index=True,
            )
        return

    table = pd.DataFrame(
        [
            {
                "student_id": case.student_id,
                "risk_score": round(case.risk_score, 4),
                "brief_source": (case.advisor_brief or {}).get("source"),
                "status": case.status,
            }
            for case in queue
        ]
    )
    st.dataframe(table, use_container_width=True, hide_index=True)

    current = orchestrator.current_case()
    if current is None:
        return

    st.divider()
    st.subheader(f"Student `{current.student_id}`")
    st.metric("Risk score P(Risk)", f"{current.risk_score:.3f}")
    _render_shap(current)
    _render_brief(current)
    render_hitl_review(orchestrator, current, st.session_state.advisor_user_id)
