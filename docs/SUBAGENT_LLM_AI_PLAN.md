# LearnGuard — Kế hoạch Triển khai Subagent: LLM & AI Engine
> **Nhánh Git (Target Branch):** `feature/assistant-ai`  
> **Nhánh cơ sở (Base Branch):** `frontend`  
> **Phụ trách (Lead):** Đạt — LLM & AI Engineer  
> **Tài liệu tham chiếu:** [docs/AI_ASSISTANT_PLAN.md](file:///d:/KieuQuy/Documents/LearnGuard/docs/AI_ASSISTANT_PLAN.md), [docs/llm-evaluation.md](file:///d:/KieuQuy/Documents/LearnGuard/docs/llm-evaluation.md)

---

## 1. Mục tiêu và Phạm vi (Scope & Objectives)
Phát triển khối xử lý trung tâm cho Trợ lý AI (LearnGuard AI Copilot) để hỗ trợ Cố vấn học tập (Academic Advisor):
1. **Tập hợp Ngữ cảnh (Context Aggregation):** Thu thập toàn diện dữ liệu rủi ro của sinh viên từ mô hình (33 đặc trưng OULAD, SHAP values, cutoff ngày 27) và thông tin cơ bản của Cohort.
2. **Kỹ nghệ Prompt (Prompt Engineering):** Thiết lập System Prompt chuẩn xác, định hình giọng điệu cố vấn khách quan, tôn trọng tính bất định (uncertainty), nghiêm cấm suy diễn tâm lý hay định kiến cá nhân.
3. **Citation Protocol & Hallucination Guardrail:** Bắt buộc mọi nhận định phải gắn thẻ `[evidence:ev-xxx]`. Xây dựng validator kiểm tra trích dẫn; tự động chuyển sang Fallback an toàn nếu phát hiện ID giả mạo.
4. **Cơ chế Safe Fallback Engine:** Tạo câu trả lời rule-based template đáng tin cậy khi LLM Provider bị gián đoạn hoặc không có API key.
5. **Bộ Kiểm thử Đánh giá (Evaluation Benchmark):** Viết 15 test cases kiểm thử tự động bám sát rubric đánh giá.

---

## 2. Quy tắc Ranh giới Tệp tin (Strict File Boundaries)

### Tệp tin ĐƯỢC PHÉP tạo mới hoặc chỉnh sửa (Whitelisted Files):
- `src/learnguard/assistant_context.py` *(Tạo mới)*: Chứa context aggregator, prompt builder, citation validator.
- `src/learnguard/advisor.py` *(Chỉnh sửa tối thiểu)*: Tái sử dụng `configured_provider()` hoặc mở rộng interface provider để phục vụ chat assistant.
- `tests/test_assistant_llm.py` *(Tạo mới)*: Bộ unit test cho prompt, validator, fallback và evaluator.

### Tệp tin TUYỆT ĐỐI KHÔNG CHẠM (Forbidden Files):
- `src/learnguard/api.py`, `src/learnguard/db.py` *(Thuộc quyền Subagent Backend)*.
- Tất cả các tệp trong `src/web/**` *(Thuộc quyền Subagent Frontend)*.

---

## 3. Đặc tả Kỹ thuật & Thuật toán

### 3.1. Context Aggregator (`src/learnguard/assistant_context.py`)

Hàm tập hợp ngữ cảnh phải trích xuất chính xác từ `prediction` dict hiện hành của LearnGuard:

```python
from __future__ import annotations
import re
from typing import Any

EVIDENCE_TAG_PATTERN = re.compile(r"\[evidence:(ev-[a-zA-Z0-9\-]+)\]")

ALLOWED_SUPPORT_OPTIONS = [
    "Cố vấn liên hệ trực tiếp sinh viên để tìm hiểu khó khăn và rào cản học tập.",
    "Cố vấn kiểm tra tiến độ học tập và giới thiệu nguồn học liệu bổ trợ.",
    "Cố vấn hướng dẫn sinh viên tham gia nhóm học tập hoặc buổi trợ giảng chuyên môn."
]

UNCERTAINTY_STATEMENT = (
    "Điểm rủi ro là ước tính từ mô hình LightGBM dựa trên dữ liệu 28 ngày đầu kỳ học. "
    "Tín hiệu này không khẳng định nguyên nhân cá nhân hay đảm bảo kết quả học tập."
)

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
            "shap_value": item["shap_value"],
            "direction": "Tăng rủi ro" if item.get("shap_value", 0) > 0 else "Giảm rủi ro"
        }
        for item in risk_factors
        if "evidence_id" in item
    }

    return {
        "student_id": prediction.get("id_student"),
        "module": prediction.get("code_module"),
        "presentation": prediction.get("code_presentation"),
        "cutoff_day": prediction.get("cutoff_day", 27),
        "risk_score": prediction.get("risk_score"),
        "threshold": prediction.get("threshold", 0.4004),
        "model_version": prediction.get("model_version", "lightgbm-v1"),
        "valid_evidence": valid_evidence,
        "cohort_stats": cohort_stats or {},
        "case_history": case_history or {},
        "allowed_support_options": ALLOWED_SUPPORT_OPTIONS,
        "limitations": prediction.get("limitations", [UNCERTAINTY_STATEMENT]),
    }
```

---

### 3.2. Citation & Safety Validator

```python
def validate_assistant_response(
    response_text: str,
    valid_evidence_ids: set[str]
) -> tuple[bool, list[str]]:
    """Kiểm tra xem câu trả lời có trích dẫn đúng evidence_id hợp lệ không và không có ngôn từ phán xét."""
    # 1. Trích xuất tất cả evidence tags
    cited_ids = set(EVIDENCE_TAG_PATTERN.findall(response_text))
    hallucinated = [eid for eid in cited_ids if eid not in valid_evidence_ids]
    if hallucinated:
        return False, [f"Hallucinated evidence IDs: {hallucinated}"]

    # 2. Kiểm tra từ ngữ cấm (Unsafe / Causal / Judgmental claims)
    prose_lower = response_text.lower()
    unsafe_terms = ["chắc chắn", "lười", "thiếu động lực", "trầm cảm", "bỏ cuộc", "tại vì sinh viên"]
    found_unsafe = [term for term in unsafe_terms if term in prose_lower]
    if found_unsafe:
        return False, [f"Unsafe terms detected: {found_unsafe}"]

    return True, []
```

---

### 3.3. Safe Fallback Generator

Khi Provider timeout hoặc validator thất bại:

```python
def generate_assistant_fallback(context: dict[str, Any], user_prompt: str) -> dict[str, Any]:
    """Sinh phản hồi rule-template an toàn khi LLM gặp sự cố."""
    evidence_items = list(context["valid_evidence"].items())
    top_factor_lines = []
    cited_ids = []
    
    for eid, info in evidence_items[:3]:
        cited_ids.append(eid)
        top_factor_lines.append(
            f"- **{info['feature']}**: {info['observed_value']} ({info['direction']}) [evidence:{eid}]"
        )
    
    factors_summary = "\n".join(top_factor_lines) if top_factor_lines else "- Chưa ghi nhận yếu tố nổi bật."

    content = (
        f"*(Hệ thống đang hoạt động ở chế độ Dự phòng Quy tắc an toàn)*\n\n"
        f"**Tóm tắt rủi ro sinh viên {context['student_id']}:**\n"
        f"- Mô hình {context['model_version']} ước tính điểm rủi ro: **{context['risk_score']:.1%}** "
        f"(Ngưỡng cảnh báo: {context['threshold']:.1%}) tại mốc Cutoff Ngày {context['cutoff_day']}.\n"
        f"{factors_summary}\n\n"
        f"**Khuyến nghị hỗ trợ:**\n"
        f"1. {ALLOWED_SUPPORT_OPTIONS[0]}\n"
        f"2. {ALLOWED_SUPPORT_OPTIONS[1]}\n\n"
        f"> ⚠️ *Lưu ý:* {UNCERTAINTY_STATEMENT}"
    )

    return {
        "content": content,
        "citations": cited_ids,
        "generation_method": "rule_template",
        "validation_status": "passed_fallback"
    }
```

---

## 4. Kế hoạch Kiểm thử & Bộ Ca Đánh giá (`tests/test_assistant_llm.py`)

Cần thực hiện đầy đủ các unit test:
1. `test_context_builder_valid_prediction`: Đảm bảo context chứa đúng 33 features và evidence IDs.
2. `test_context_builder_rejects_non_ready`: Báo lỗi nếu prediction chưa `READY`.
3. `test_citation_validator_valid_ids`: Trích dẫn hợp lệ trả về `True`.
4. `test_citation_validator_catches_hallucinated_ids`: Phát hiện `[evidence:ev-fake-999]` và trả về `False`.
5. `test_citation_validator_catches_unsafe_words`: Chặn các từ ngữ phán xét đạo đức/tâm lý.
6. `test_fallback_generator_structure`: Kiểm tra format markdown và citation hợp lệ của fallback response.

---

## 5. Checklist Nghiệm thu trước khi Tạo Pull Request
- [ ] Code tuân thủ quy chuẩn `python -m ruff check src/learnguard/assistant_context.py tests/test_assistant_llm.py`.
- [ ] Chạy `python -m unittest tests/test_assistant_llm.py` đạt 100% PASS.
- [ ] Tuyệt đối không có file nào ngoài phạm vi whitelisted bị chỉnh sửa.
- [ ] Commit với message chuẩn: `feat(ai): implement assistant context builder, citation validator, and safe fallback`.

