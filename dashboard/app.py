"""Advisor dashboard: API client only, never accesses DB/model/provider directly."""

from __future__ import annotations

import os

import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

API_URL = os.getenv("LEARNGUARD_API_URL", "http://127.0.0.1:5000").rstrip("/")
TOKEN = os.getenv("LEARNGUARD_API_TOKEN", "")


def api(method: str, path: str, payload: dict | None = None):
    response = requests.request(
        method,
        API_URL + path,
        headers={"Authorization": f"Bearer {TOKEN}"},
        json=payload,
        timeout=10,
    )
    if not response.ok:
        raise RuntimeError(f"API {response.status_code}: {response.json().get('error', 'unknown')}")
    return response.json()


st.set_page_config(page_title="LearnGuard", layout="wide")
st.title("LearnGuard · Cố vấn học tập")
st.caption("Dự báo tại cuối ngày 27; kết quả là tín hiệu để xem xét, không phải quyết định học vụ.")

cohort = st.text_input("Cohort (module|presentation)", value="DEMO|2026J")
try:
    items = api("GET", f"/api/v1/cohorts/{cohort}/predictions")["items"]
except (requests.RequestException, RuntimeError) as exc:
    st.error(f"Không truy cập được dữ liệu: {exc}")
    st.stop()

if not items:
    st.info("Chưa có dự báo cho cohort này.")
    st.stop()

show_only_risk = st.checkbox("Chỉ ca vượt ngưỡng")
items = [item for item in items if not show_only_risk or item["predicted_label"] == 1]
st.dataframe(
    [
        {
            "Sinh viên": item["student_key"]["id_student"],
            "Risk score": item["risk_score"],
            "Status": item["status"],
            "Model": item["model_version"],
            "DEMO": item["is_demo"],
        }
        for item in items
    ],
    width="stretch",
)
if not items:
    st.stop()

selected = st.selectbox(
    "Xem chi tiết", items, format_func=lambda item: item["student_key"]["id_student"]
)
prediction_id = selected["prediction_id"]
if selected["is_demo"]:
    st.warning("SYNTHETIC DEMO: Điểm và SHAP minh họa, không được tạo từ OULAD/model.")
st.subheader("Dự báo và bằng chứng")
st.write(
    f"Trạng thái: {selected['status']} · Cutoff: ngày {selected['cutoff_day']} · "
    f"Model: {selected['model_version']}"
)
if selected["status"] == "READY":
    st.metric("Risk score", f"{selected['risk_score']:.3f}")
    st.write(f"Threshold: {selected['threshold']:.3f}")
    st.dataframe(selected["risk_factors"], width="stretch")
else:
    st.warning("Dữ liệu chưa đủ hoặc dự báo lỗi; không có điểm rủi ro.")
for limitation in selected["limitations"]:
    st.caption(limitation)

st.subheader("Advisor Brief")
try:
    brief = api("GET", f"/api/v1/risk-predictions/{prediction_id}/advisor-briefs")
except RuntimeError:
    brief = None
if brief is None and selected["status"] == "READY" and st.button("Tạo brief"):
    try:
        api("POST", f"/api/v1/risk-predictions/{prediction_id}/advisor-briefs")
        st.rerun()
    except (requests.RequestException, RuntimeError) as exc:
        st.error(str(exc))
if brief:
    if brief["status"] == "BRIEF_FALLBACK":
        st.warning("Brief rule-based fallback; chưa được LLM xác thực.")
    st.write(brief["summary"])
    for observation in brief["observations"]:
        st.write(f"• {observation['text']} [{', '.join(observation['evidence_refs'])}]")
    st.write("Giới hạn:", brief["uncertainties"])
    st.write("Hướng hỗ trợ để cân nhắc:", brief["suggested_support_options"])
    if brief.get("latest_review"):
        st.info(f"Review gần nhất: {brief['latest_review']['decision']}")
        if brief.get("revised_text"):
            st.write("Nội dung cố vấn chỉnh sửa:", brief["revised_text"])
    if not brief.get("latest_review") or brief["latest_review"]["decision"] == "edit":
        with st.form("brief_review"):
            review_action = st.selectbox("Duyệt brief", ["approve", "edit", "reject"])
            edited_text = st.text_area("Nội dung chỉnh sửa (khi chọn edit)")
            review_reason = st.text_input("Lý do duyệt/chỉnh sửa/từ chối")
            if st.form_submit_button("Lưu review"):
                try:
                    api(
                        "POST",
                        f"/api/v1/advisor-briefs/{brief['brief_id']}/reviews",
                        {
                            "base_version": brief["version"],
                            "decision": review_action,
                            "edited_text": edited_text or None,
                            "reason": review_reason,
                        },
                    )
                    st.rerun()
                except (requests.RequestException, RuntimeError) as exc:
                    st.error(str(exc))

st.subheader("Case Review")
history = []
try:
    history = api("GET", f"/api/v1/risk-predictions/{prediction_id}/case-decisions")["items"]
    if history:
        st.info(f"Quyết định gần nhất: {history[0]['disposition']}")
except (requests.RequestException, RuntimeError):
    st.warning("Chưa tải được lịch sử quyết định.")
with st.form("case_decision"):
    disposition = st.selectbox("Quyết định xử lý", ["monitor", "intervene", "dismiss"])
    case_reason = st.text_input("Lý do")
    owner = st.text_input("Người phụ trách (bắt buộc khi intervene)")
    follow_up = st.text_input("Ngày theo dõi (nếu có)")
    confirm = st.checkbox("Xác nhận quyết định của cố vấn")
    if st.form_submit_button("Lưu quyết định"):
        if not confirm:
            st.error("Cần xác nhận trước khi lưu.")
        else:
            try:
                api(
                    "POST",
                    f"/api/v1/risk-predictions/{prediction_id}/case-decisions",
                    {
                        "disposition": disposition,
                        "reason": case_reason,
                        "action_owner": owner or None,
                        "follow_up_day": follow_up or None,
                    },
                )
                st.rerun()
            except (requests.RequestException, RuntimeError) as exc:
                st.error(str(exc))

if history and history[0]["disposition"] == "intervene":
    st.subheader("Intervention thủ công")
    with st.form("intervention"):
        action = st.text_input("Hành động hỗ trợ")
        intervention_owner = st.text_input(
            "Người thực hiện", value=history[0]["action_owner"] or ""
        )
        if st.form_submit_button("Tạo intervention"):
            try:
                api(
                    "POST",
                    f"/api/v1/case-decisions/{history[0]['decision_id']}/interventions",
                    {"action": action, "owner": intervention_owner},
                )
                st.rerun()
            except (requests.RequestException, RuntimeError) as exc:
                st.error(str(exc))

try:
    interventions = api("GET", f"/api/v1/risk-predictions/{prediction_id}/interventions")["items"]
except (requests.RequestException, RuntimeError):
    interventions = []
if interventions:
    st.dataframe(interventions, width="stretch")
    with st.form("follow_up"):
        chosen = st.selectbox(
            "Intervention cần theo dõi", interventions, format_func=lambda item: item["action"]
        )
        follow_note = st.text_area("Ghi chú follow-up")
        if st.form_submit_button("Lưu follow-up"):
            try:
                api(
                    "POST",
                    f"/api/v1/interventions/{chosen['intervention_id']}/follow-ups",
                    {"note": follow_note},
                )
                st.success("Đã lưu follow-up và audit.")
            except (requests.RequestException, RuntimeError) as exc:
                st.error(str(exc))
