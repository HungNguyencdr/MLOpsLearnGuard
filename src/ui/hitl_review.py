"""Human-in-the-loop review controls (FR-07)."""

from __future__ import annotations

import streamlit as st

from src.core.database import HITLAction
from src.core.orchestrator import OrchestratorService, StudentCase


def _store_completed(case: StudentCase) -> None:
    completed = st.session_state.setdefault("completed_cases", [])
    completed.append(case)


def render_hitl_review(
    orchestrator: OrchestratorService,
    case: StudentCase,
    user_id: str,
) -> None:
    """Render Approve / Edit / Reject and dispatch control + audit signals."""
    st.subheader("Human-in-the-loop review")
    st.caption("Kết quả sau duyệt is sent to the orchestrator; the audit engine records the action.")

    reason = st.text_area(
        "Advisor reason",
        key=f"reason_{case.student_id}",
        placeholder="Why are you approving, editing, or rejecting this brief?",
    )

    with st.expander("Edit advisor brief before saving", expanded=False):
        summary = st.text_area(
            "Summary",
            value=case.advisor_brief.get("summary", ""),
            key=f"edit_summary_{case.student_id}",
        )
        risk_factors_text = st.text_area(
            "Risk factors (one per line)",
            value="\n".join(case.advisor_brief.get("risk_factors") or []),
            key=f"edit_factors_{case.student_id}",
        )
        action_plan_text = st.text_area(
            "Action plan (one per line)",
            value="\n".join(case.advisor_brief.get("action_plan") or []),
            key=f"edit_plan_{case.student_id}",
        )

    col_approve, col_edit, col_reject = st.columns(3)
    with col_approve:
        approve = st.button(
            "Approve", type="primary", use_container_width=True, key=f"approve_{case.student_id}"
        )
    with col_edit:
        edit = st.button("Edit", use_container_width=True, key=f"edit_{case.student_id}")
    with col_reject:
        reject = st.button("Reject", use_container_width=True, key=f"reject_{case.student_id}")

    if approve:
        updated = orchestrator.apply_hitl_action(
            student_id=case.student_id,
            action=HITLAction.APPROVE,
            user_id=user_id,
            reason=reason or "Approved without additional notes.",
        )
        if updated:
            _store_completed(updated)
            st.session_state["last_action"] = f"Approved {case.student_id}"
            st.rerun()

    if reject:
        updated = orchestrator.apply_hitl_action(
            student_id=case.student_id,
            action=HITLAction.REJECT,
            user_id=user_id,
            reason=reason or "Rejected without additional notes.",
        )
        if updated:
            _store_completed(updated)
            st.session_state["last_action"] = f"Rejected {case.student_id}"
            st.rerun()

    if edit:
        edited_brief = {
            "summary": summary,
            "risk_factors": [line.strip() for line in risk_factors_text.splitlines() if line.strip()],
            "action_plan": [line.strip() for line in action_plan_text.splitlines() if line.strip()],
            "source": "llm",
        }
        updated = orchestrator.apply_hitl_action(
            student_id=case.student_id,
            action=HITLAction.EDIT,
            user_id=user_id,
            reason=reason or "Edited advisor brief.",
            edited_brief=edited_brief,
        )
        if updated:
            _store_completed(updated)
            st.session_state["last_action"] = f"Edited {case.student_id}"
            st.rerun()
