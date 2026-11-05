"""Context aggregator, prompt builder, citation validator, and safe fallback for AI Assistant."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

EVIDENCE_TAG_PATTERN = re.compile(r"\[evidence:([^\]]+)\]")

ALLOWED_SUPPORT_OPTIONS: list[str] = [
    "Cố vấn liên hệ trực tiếp sinh viên để tìm hiểu khó khăn và rào cản học tập.",
    "Cố vấn kiểm tra tiến độ học tập và giới thiệu nguồn học liệu bổ trợ.",
    "Cố vấn hướng dẫn sinh viên tham gia nhóm học tập hoặc buổi trợ giảng chuyên môn.",
]

UNCERTAINTY_STATEMENT: str = (
    "Điểm rủi ro là ước tính từ mô hình LightGBM dựa trên dữ liệu 28 ngày đầu kỳ học. "
    "Tín hiệu này không khẳng định nguyên nhân cá nhân hay đảm bảo kết quả học tập."
)

UNSAFE_TERMS: tuple[str, ...] = (
    "chắc chắn",
    "lười",
    "thiếu động lực",
    "trầm cảm",
    "bỏ cuộc",
    "tại vì sinh viên",
    "nguyên nhân là",
)

SYSTEM_PROMPT: str = """VAI TRÒ VÀ NGUYÊN TẮC HOẠT ĐỘNG:
Bạn là LearnGuard AI Copilot — Trợ lý Trí tuệ Nhân tạo hỗ trợ Cố vấn Học tập (Academic Advisor).
Nhiệm vụ của bạn là giải thích kết quả dự báo rủi ro học tập, cung cấp bằng chứng khách quan, và gợi ý giải pháp can thiệp học tập phù hợp.

NGUYÊN TẮC BẮT BUỘC (GUARDRAILS):
1. TRUNG THỰC VÀ GROUNDING: Tuyệt đối chỉ sử dụng dữ liệu được cung cấp trong CONTEXT. Không bịa đặt số liệu hoặc giả định hành vi của sinh viên.
2. TRÍCH DẪN BẰNG CHỨNG (CITATION PROTOCOL):
   - Mọi khẳng định về hành vi học tập (điểm số, số lần click, nộp bài) PHẢI gắn mã bằng chứng theo cú pháp: [evidence:ID_BANG_CHUNG] (Ví dụ: [evidence:ev-vle-homepage-01]).
   - Tuyệt đối không tự sáng tác evidence_id không có trong danh sách verified evidence.
3. MỐC THỜI GIAN (CUTOFF DAY 27):
   - Mọi dữ liệu dừng ở cuối ngày 27 (kết thúc tuần 4).
   - KHÔNG đưa ra khuyến nghị như "cần liên hệ trước tuần 4" vì thời điểm này đã là cuối tuần 4.
4. TÔN TRỌNG TÍNH BẤT ĐỊNH (UNCERTAINTY):
   - Luôn nhấn mạnh điểm số rủi ro là ước tính xác suất từ mô hình Machine Learning, không phải định mệnh hay kết luận tuyệt đối.
   - Không đưa ra các phán xét tâm lý, đạo đức (lười biếng, chán nản, trầm cảm). Tuyệt đối không dùng từ "chắc chắn" trong câu trả lời.
5. KHÔNG TỰ HÀNH ĐỘNG:
   - Bạn chỉ đóng vai trò tư vấn, gợi ý. Quyết định can thiệp cuối cùng thuộc về Cố vấn.

ĐỊNH DẠNG PHẢN HỒI (MARKDOWN):
- Trả lời ngắn gọn, trực diện vào câu hỏi của Cố vấn.
- Sử dụng bullet points rõ ràng.
- Gắn nhãn Citation Pills [evidence:ev-xxx] để giao diện hiển thị nguồn kiểm chứng."""


def build_student_assistant_context(
    prediction: dict[str, Any],
    cohort_stats: dict[str, Any] | None = None,
    case_history: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Tổng hợp dữ liệu có cấu trúc phục vụ việc tạo prompt cho Trợ lý AI."""
    if prediction.get("status") != "READY" or prediction.get("risk_score") is None:
        raise ValueError("Prediction must be READY and contain risk_score")

    risk_factors = prediction.get("risk_factors", [])
    valid_evidence = {
        item["evidence_id"]: {
            "feature": item["feature"],
            "observed_value": item["observed_value"],
            "shap_value": item.get("shap_value", 0.0),
            "direction": "Tăng rủi ro" if item.get("shap_value", 0.0) > 0 else "Giảm rủi ro",
        }
        for item in risk_factors
        if isinstance(item, dict) and "evidence_id" in item
    }

    student_id = prediction.get("student_id") or prediction.get("id_student")
    module = prediction.get("module") or prediction.get("code_module")
    presentation = prediction.get("presentation") or prediction.get("code_presentation")

    sk = prediction.get("student_key")
    if isinstance(sk, dict):
        student_id = student_id or sk.get("id_student")
        module = module or sk.get("code_module")
        presentation = presentation or sk.get("code_presentation")
    elif hasattr(sk, "id_student"):
        student_id = student_id or getattr(sk, "id_student", None)
        module = module or getattr(sk, "code_module", None)
        presentation = presentation or getattr(sk, "code_presentation", None)

    return {
        "student_id": student_id,
        "module": module,
        "presentation": presentation,
        "cutoff_day": prediction.get("cutoff_day", 27),
        "risk_score": prediction.get("risk_score"),
        "threshold": prediction.get("threshold", 0.4004),
        "model_version": prediction.get("model_version", "lightgbm-v1"),
        "valid_evidence": valid_evidence,
        "cohort_stats": cohort_stats or {},
        "case_history": case_history or {},
        "allowed_support_options": list(ALLOWED_SUPPORT_OPTIONS),
        "limitations": prediction.get("limitations", [UNCERTAINTY_STATEMENT]),
    }


def build_assistant_system_prompt() -> str:
    """Trả về system prompt chuẩn hóa cho Trợ lý AI."""
    return SYSTEM_PROMPT


def build_assistant_user_prompt(context: dict[str, Any], user_query: str) -> str:
    """Xây dựng user prompt kết hợp ngữ cảnh sinh viên và câu hỏi của Cố vấn."""
    evidence_lines = []
    for eid, info in context.get("valid_evidence", {}).items():
        evidence_lines.append(
            f"- [evidence:{eid}] {info['feature']}: giá trị={info['observed_value']}, "
            f"SHAP={info.get('shap_value', 0):+.4f} ({info.get('direction', 'N/A')})"
        )
    evidence_text = "\n".join(evidence_lines) if evidence_lines else "Không có bằng chứng cụ thể."

    support_lines = "\n".join(f"- {opt}" for opt in context.get("allowed_support_options", []))

    cohort_text = (
        f"Benchmark Cohort: {context['cohort_stats']}"
        if context.get("cohort_stats")
        else "Chưa có thông tin cohort."
    )

    case_text = (
        f"Lịch sử can thiệp: {context['case_history']}"
        if context.get("case_history")
        else "Chưa có lịch sử can thiệp trước đó."
    )

    limitations_text = "\n".join(f"- {lim}" for lim in context.get("limitations", []))

    prompt = f"""=== CONTEXT SINH VIÊN ===
- Mã sinh viên: {context.get("student_id")}
- Học phần: {context.get("module")} | Kỳ: {context.get("presentation")}
- Mốc cutoff: Ngày {context.get("cutoff_day", 27)}
- Điểm rủi ro mô hình: {context.get("risk_score", 0):.1%} (Ngưỡng cảnh báo: {context.get("threshold", 0.4):.1%})
- Phiên bản mô hình: {context.get("model_version")}

=== BẰNG CHỨNG HỢP LỆ (VERIFIED EVIDENCE) ===
{evidence_text}

=== THÔNG TIN BỔ TRỢ ===
{cohort_text}
{case_text}

=== PHƯƠNG ÁN HỖ TRỢ ĐƯỢC PHÉP KHUYẾN NGHỊ ===
{support_lines}

=== GIỚI HẠN & TÍNH BẤT ĐỊNH ===
{limitations_text}

=== CÂU HỎI CỦA CỐ VẤN ===
{user_query}

LƯU Ý BẮT BUỘC KHI TRẢ LỜI:
- Chỉ trích dẫn các mã bằng chứng xuất hiện trong danh sách VERIFIED EVIDENCE ở trên bằng cú pháp [evidence:MÃ_ID]. Giữ nguyên vẹn toàn bộ chuỗi ký tự của mã ID, tuyệt đối không cắt ngắn hay bỏ bớt ký tự.
- Tuyệt đối không dùng từ "chắc chắn" trong phản hồi (kể cả câu phủ định, hãy dùng "ước lượng xác suất" hoặc "chưa thể khẳng định").
- Không phỏng đoán tâm lý (lười, thiếu động lực) hay nguyên nhân chủ quan của sinh viên.
- Mọi khuyến nghị phải nằm trong khuôn khổ sau mốc Ngày 27."""
    return prompt


def validate_assistant_response(
    response_text: str, valid_evidence_ids: set[str]
) -> tuple[bool, list[str]]:
    """Kiểm tra xem câu trả lời có trích dẫn đúng evidence_id hợp lệ không và không có ngôn từ phán xét."""
    # 1. Trích xuất tất cả evidence tags
    cited_ids = set(EVIDENCE_TAG_PATTERN.findall(response_text))
    hallucinated = sorted(eid for eid in cited_ids if eid not in valid_evidence_ids)
    if hallucinated:
        return False, [f"Hallucinated evidence IDs: {hallucinated}"]

    # 2. Kiểm tra từ ngữ cấm (Unsafe / Causal / Judgmental claims)
    prose_lower = response_text.lower()
    found_unsafe = [term for term in UNSAFE_TERMS if term in prose_lower]
    if found_unsafe:
        return False, [f"Unsafe terms detected: {found_unsafe}"]

    return True, []


validate_response_citations = validate_assistant_response


def generate_assistant_fallback(context: dict[str, Any], user_prompt: str = "") -> dict[str, Any]:
    """Sinh phản hồi rule-template an toàn khi LLM gặp sự cố hoặc vi phạm guardrails."""
    evidence_items = list(context.get("valid_evidence", {}).items())
    top_factor_lines = []
    cited_ids: list[str] = []

    for eid, info in evidence_items[:3]:
        cited_ids.append(eid)
        top_factor_lines.append(
            f"- **{info['feature']}**: {info['observed_value']} ({info['direction']}) [evidence:{eid}]"
        )

    factors_summary = (
        "\n".join(top_factor_lines) if top_factor_lines else "- Chưa ghi nhận yếu tố nổi bật."
    )

    risk_score_val = context.get("risk_score", 0.0)
    threshold_val = context.get("threshold", 0.4004)
    model_ver = context.get("model_version", "lightgbm-v1")
    cutoff = context.get("cutoff_day", 27)
    student_id = context.get("student_id", "N/A")

    support_opts = context.get("allowed_support_options") or ALLOWED_SUPPORT_OPTIONS
    support_line_1 = support_opts[0] if len(support_opts) > 0 else ALLOWED_SUPPORT_OPTIONS[0]
    support_line_2 = support_opts[1] if len(support_opts) > 1 else ALLOWED_SUPPORT_OPTIONS[1]

    content = (
        f"*(Hệ thống đang hoạt động ở chế độ Dự phòng Quy tắc an toàn)*\n\n"
        f"**Tóm tắt rủi ro sinh viên {student_id}:**\n"
        f"- Mô hình {model_ver} ước tính điểm rủi ro: **{risk_score_val:.1%}** "
        f"(Ngưỡng cảnh báo: {threshold_val:.1%}) tại mốc Cutoff Ngày {cutoff}.\n"
        f"{factors_summary}\n\n"
        f"**Khuyến nghị hỗ trợ:**\n"
        f"1. {support_line_1}\n"
        f"2. {support_line_2}\n\n"
        f"> ⚠️ *Lưu ý:* {UNCERTAINTY_STATEMENT}"
    )

    return {
        "status": "ASSISTANT_FALLBACK",
        "content": content,
        "citations": cited_ids,
        "generation_method": "rule_template",
        "validation_status": "passed_fallback",
    }


def execute_assistant_turn(
    context: dict[str, Any],
    user_query: str,
    provider: Callable[[str, str], str] | None = None,
) -> dict[str, Any]:
    """Thực thi một lượt hỏi đáp của Trợ lý AI: gọi provider nếu có, validate bằng chứng, và tự động fallback nếu lỗi."""
    valid_evidence_ids = set(context.get("valid_evidence", {}).keys())

    if provider is not None:
        try:
            system_prompt = build_assistant_system_prompt()
            user_prompt = build_assistant_user_prompt(context, user_query)
            raw_response = provider(system_prompt, user_prompt)

            is_valid, _ = validate_assistant_response(raw_response, valid_evidence_ids)
            if is_valid:
                cited_ids = sorted(set(EVIDENCE_TAG_PATTERN.findall(raw_response)))
                return {
                    "status": "ASSISTANT_READY",
                    "content": raw_response,
                    "citations": cited_ids,
                    "generation_method": "llm",
                    "validation_status": "passed",
                }
        except (ValueError, KeyError, TypeError, TimeoutError, OSError, RuntimeError, IndexError):
            return generate_assistant_fallback(context, user_query)

    return generate_assistant_fallback(context, user_query)
