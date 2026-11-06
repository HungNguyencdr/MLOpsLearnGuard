"""Context aggregator, prompt builder, citation validator, and safe fallback for AI Assistant."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

EVIDENCE_TAG_PATTERN = re.compile(r"\[evidence:([^\]]+)\]")

ALLOWED_SUPPORT_OPTIONS: list[str] = [
    "Cố vấn chủ động liên hệ sinh viên để tìm hiểu khó khăn và trao đổi về những hình thức hỗ trợ phù hợp.",
    "Cố vấn kiểm tra tiến độ học tập và giới thiệu nguồn học liệu bổ trợ.",
    "Cố vấn hướng dẫn sinh viên tham gia nhóm học tập hoặc buổi trợ giảng chuyên môn.",
]

UNCERTAINTY_STATEMENT: str = "Kết quả dự báo chỉ mang tính hỗ trợ ra quyết định; cố vấn là người đánh giá và quyết định cuối cùng."

UNSAFE_TERMS: tuple[str, ...] = (
    "chắc chắn",
    "lười",
    "thiếu động lực",
    "trầm cảm",
    "bỏ cuộc",
    "tại vì sinh viên",
    "nguyên nhân là",
)

FEATURE_LABELS: dict[str, str] = {
    "vle_active_days_0_27": "số ngày hoạt động trên hệ thống LMS",
    "vle_total_clicks": "lượt tương tác trên hệ thống học tập",
    "vle_clicks_week_1": "lượt tương tác ở tuần thứ nhất",
    "vle_clicks_week_2": "lượt tương tác ở tuần thứ hai",
    "vle_clicks_week_3": "lượt tương tác ở tuần thứ ba",
    "vle_clicks_week_4": "lượt tương tác ở tuần thứ tư",
    "vle_clicks_before_day_0": "lượt tương tác trước ngày khai giảng",
    "vle_forumng_clicks": "lượt tương tác trên diễn đàn môn học",
    "vle_oucontent_clicks": "lượt truy cập nội dung bài học",
    "vle_resource_clicks": "lượt xem tài nguyên học tập",
    "vle_url_clicks": "lượt truy cập liên kết tài liệu",
    "vle_subpage_clicks": "lượt xem các trang mục con",
    "vle_quiz_clicks": "lượt làm bài trắc nghiệm luyện tập",
    "vle_homepage_clicks": "lượt truy cập trang chủ học phần",
    "vle_click_homepage": "lượt tương tác trang chủ môn học",
    "assessment_submitted_count": "số bài tập đã nộp",
    "assess_submitted_count": "số bài tập đã nộp",
    "assessment_avg_score": "điểm trung bình bài tập",
    "assess_avg_score": "điểm trung bình bài tập",
    "studied_credits": "số tín chỉ đăng ký",
    "num_of_prev_attempts": "số lần học lại trước đó",
}


def format_feature_signal(feature: str, value: Any) -> str:
    """Chuyển feature name và giá trị quan sát thành câu tiếng Việt tự nhiên, phân biệt 0 và null."""
    label = FEATURE_LABELS.get(feature)
    if not label:
        clean = feature.replace("vle_", "").replace("_", " ").strip()
        label = f"chỉ số {clean}"

    if value is None:
        return f"chưa ghi nhận dữ liệu về {label}"

    try:
        num = float(value)
    except (ValueError, TypeError):
        return f"{label} ghi nhận giá trị {value}"

    if num == 0:
        if "ngày hoạt động" in label:
            return "không ghi nhận ngày hoạt động nào trên LMS trong giai đoạn quan sát"
        if "tuần" in label:
            return f"không ghi nhận {label}"
        if "bài tập" in label and "nộp" in label:
            return "chưa nộp bài tập nào"
        if "học lại" in label:
            return "chưa từng học lại môn này trước đó"
        return f"chưa ghi nhận {label}"

    # Giá trị > 0
    formatted_val = f"{int(num)}" if num.is_integer() else f"{num:.1f}"
    if "điểm" in label:
        return f"{label} đạt {formatted_val} điểm"
    if "ngày" in label:
        return f"ghi nhận {formatted_val} ngày hoạt động trên LMS"
    if "tuần" in label or "lượt" in label:
        return f"ghi nhận {formatted_val} {label}"
    return f"{label} đạt mức {formatted_val}"


SYSTEM_PROMPT: str = """VAI TRÒ VÀ NGUYÊN TẮC HOẠT ĐỘNG:
Bạn là LearnGuard AI Copilot — Trợ lý Trí tuệ Nhân tạo hỗ trợ Cố vấn Học tập (Academic Advisor).
Nhiệm vụ của bạn là giải thích kết quả dự báo rủi ro học tập, cung cấp bằng chứng khách quan bằng tiếng Việt tự nhiên, và gợi ý giải pháp can thiệp học tập phù hợp.

NGUYÊN TẮC BẮT BUỘC (GUARDRAILS):
1. TRUNG THỰC VÀ GROUNDING:
   - Tuyệt đối chỉ sử dụng các số liệu và thông tin được cung cấp trong CONTEXT. Không bịa đặt số liệu hay tự suy diễn nguyên nhân cá nhân/chủ quan của sinh viên.
2. PHONG CÁCH DIỄN ĐẠT TỰ NHIÊN:
   - Trả lời bằng tiếng Việt tự nhiên, chuẩn mực, giống một trợ lý đang trao đổi trực tiếp với Cố vấn học tập, KHÔNG dùng văn phong báo cáo kỹ thuật.
   - Trình bày ngắn gọn theo 4 phần mạch lạc: Nhận định rủi ro -> Tín hiệu học tập nổi bật -> Hướng hỗ trợ -> Giới hạn dự báo.
   - KHÔNG hiển thị raw feature key (như vle_active_days, vle_clicks), KHÔNG nhắc mã băm mô hình (model hash), KHÔNG chèn chuỗi [evidence:...] vào văn bản. Hãy dùng tên tiếng Việt dễ hiểu.
3. MỐC THỜI GIAN (CUTOFF DAY 27):
   - Mọi dữ liệu dừng ở cuối ngày 27 (kết thúc tuần 4). Không đưa ra khuyến nghị quay về quá khứ trước mốc ngày 27.
4. TÔN TRỌNG TÍNH BẤT ĐỊNH (UNCERTAINTY):
   - Điểm rủi ro là ước lượng xác suất hỗ trợ nhận diện sớm, không phải kết luận khẳng định hay định mệnh.
   - Tuyệt đối KHÔNG dùng các từ khẳng định tuyệt đối hay phán xét: "chắc chắn", "lười", "thiếu động lực", "trầm cảm", "bỏ cuộc", "tại vì sinh viên", "nguyên nhân là".
5. KHÔNG TỰ HÀNH ĐỘNG:
   - Bạn chỉ đóng vai trò tư vấn, gợi ý. Quyết định can thiệp cuối cùng luôn thuộc về Cố vấn học tập."""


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
        feat = info["feature"]
        lbl = FEATURE_LABELS.get(feat, feat)
        val = info["observed_value"]
        direction = info.get("direction", "N/A")
        evidence_lines.append(
            f"- [evidence:{eid}] {lbl} ({feat}): giá trị={val}, hướng={direction}"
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
- Trả lời bằng tiếng Việt tự nhiên, mạch lạc, dễ hiểu theo phong cách trò chuyện với Cố vấn học tập.
- Không hiển thị raw feature key, model hash hay mã token [evidence:...].
- Tuyệt đối không dùng từ "chắc chắn" trong phản hồi (hãy dùng "ước lượng xác suất" hoặc "chưa thể khẳng định").
- Không phỏng đoán tâm lý hay nguyên nhân chủ quan của sinh viên.
- Mọi khuyến nghị phải nằm trong khuôn khổ sau mốc Ngày 27."""
    return prompt


def validate_assistant_response(
    response_text: str, valid_evidence_ids: set[str]
) -> tuple[bool, list[str]]:
    """Kiểm tra xem câu trả lời có chứa mã bằng chứng giả lập hay từ ngữ phán xét không."""
    cited_ids = set(EVIDENCE_TAG_PATTERN.findall(response_text))
    hallucinated = sorted(eid for eid in cited_ids if eid not in valid_evidence_ids)
    if hallucinated:
        return False, [f"Hallucinated evidence IDs: {hallucinated}"]

    prose_lower = response_text.lower()
    found_unsafe = [term for term in UNSAFE_TERMS if term in prose_lower]
    if found_unsafe:
        return False, [f"Unsafe terms detected: {found_unsafe}"]

    return True, []


validate_response_citations = validate_assistant_response


def generate_assistant_fallback(context: dict[str, Any], user_prompt: str = "") -> dict[str, Any]:
    """Sinh phản hồi rule-template an toàn bằng tiếng Việt tự nhiên khi LLM gặp sự cố hoặc vi phạm guardrails."""
    student_id = context.get("student_id") or "chưa xác định"
    cutoff = context.get("cutoff_day", 27)
    risk_score = context.get("risk_score")
    threshold = context.get("threshold", 0.4004)

    # Đoạn 1: Nhận định rủi ro
    if risk_score is not None:
        risk_pct = f"{risk_score:.1%}"
        thresh_pct = f"{threshold:.1%}"
        if risk_score >= threshold:
            comparison = f"cao hơn ngưỡng cảnh báo {thresh_pct}"
        else:
            comparison = f"thấp hơn ngưỡng cảnh báo {thresh_pct}"
        para1 = (
            f"Theo dữ liệu được ghi nhận đến cuối ngày {cutoff}, sinh viên {student_id} "
            f"có điểm rủi ro {risk_pct}, {comparison}."
        )
    else:
        para1 = f"Theo dữ liệu ghi nhận đến cuối ngày {cutoff}, sinh viên {student_id} hiện chưa có điểm rủi ro xác định."

    # Đoạn 2: Tín hiệu học tập nổi bật từ top evidence
    evidence_items = list(context.get("valid_evidence", {}).items())
    cited_ids: list[str] = []
    signals: list[str] = []

    for eid, info in evidence_items[:3]:
        cited_ids.append(eid)
        feat = info.get("feature", "")
        val = info.get("observed_value")
        sig = format_feature_signal(feat, val)
        if sig:
            signals.append(sig)

    if signals:
        if len(signals) == 1:
            signal_text = f"Hệ thống {signals[0]}."
        elif len(signals) == 2:
            signal_text = f"Hệ thống {signals[0]} và cũng {signals[1]}."
        else:
            signal_text = f"Hệ thống {signals[0]}, {signals[1]}, đồng thời {signals[2]}."

        para2 = (
            f"{signal_text} Đây là những tín hiệu đáng chú ý trong dự báo, "
            f"nhưng chưa đủ để kết luận nguyên nhân sinh viên ít tương tác."
        )
    else:
        para2 = "Hệ thống chưa ghi nhận các tín hiệu tương tác bất thường nổi bật trong giai đoạn quan sát."

    # Đoạn 3: Hướng hỗ trợ
    para3 = (
        "Cố vấn nên chủ động liên hệ sinh viên để xác minh tình hình học tập "
        "và trao đổi về những hình thức hỗ trợ phù hợp."
    )

    # Đoạn 4: Giới hạn dự báo
    para4 = "Kết quả dự báo chỉ mang tính hỗ trợ ra quyết định; cố vấn là người đánh giá và quyết định cuối cùng."

    content = f"{para1}\n\n{para2}\n\n{para3}\n\n{para4}"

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

            # 1. Kiểm tra từ ngữ cấm
            prose_lower = raw_response.lower()
            found_unsafe = [term for term in UNSAFE_TERMS if term in prose_lower]
            if found_unsafe:
                return generate_assistant_fallback(context, user_query)

            # 2. Kiểm tra hallucinated evidence tags nếu provider có gắn tag
            cited_in_text = set(EVIDENCE_TAG_PATTERN.findall(raw_response))
            hallucinated = sorted(eid for eid in cited_in_text if eid not in valid_evidence_ids)
            if hallucinated:
                return generate_assistant_fallback(context, user_query)

            # 3. Chuẩn hóa citations trong metadata có cấu trúc
            if cited_in_text:
                cited_ids = sorted(cited_in_text)
            else:
                cited_ids = sorted(list(valid_evidence_ids)[:3])

            # 4. Làm sạch văn bản: loại bỏ triệt để mọi token [evidence:...] khỏi nội dung
            clean_content = EVIDENCE_TAG_PATTERN.sub("", raw_response)
            clean_content = re.sub(r" +", " ", clean_content)
            clean_content = re.sub(r" \.", ".", clean_content)
            clean_content = re.sub(r" ,", ",", clean_content).strip()

            return {
                "status": "ASSISTANT_READY",
                "content": clean_content,
                "citations": cited_ids,
                "generation_method": "llm",
                "validation_status": "passed",
            }
        except (ValueError, KeyError, TypeError, TimeoutError, OSError, RuntimeError, IndexError):
            return generate_assistant_fallback(context, user_query)

    return generate_assistant_fallback(context, user_query)
