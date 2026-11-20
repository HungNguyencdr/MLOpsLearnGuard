# Advisor Brief và trợ lý LLM

**Ranh giới:** LLM chuyển prediction/evidence đã có thành bản nháp giúp cố vấn xem xét; nó không sinh risk score, thay model output hay tự gửi liên hệ. Module này tương ứng Prompt Engine, Context Builder, External LLM API, API Status và Rule-based Template trong [sơ đồ gốc](../../reference/architecture.drawio).

## Hai workflow

| Workflow | Thành phần | Input và output |
|---|---|---|
| Advisor Brief | `advisor.py`, route brief trong `api.py` | `RiskPrediction READY` và evidence → brief có generation method, status, limitation; review lưu riêng. |
| Assistant chat | `assistant_context.py`, `advisor.py`, route assistant trong `api.py` | Prediction/context, câu hỏi và lịch sử thread → message, citation, validation status, feedback. |

`advisor.py` chọn provider theo cấu hình và các điều kiện phê duyệt dữ liệu, tạo prompt/brief, kiểm tra candidate, hoặc dùng template. `assistant_context.py` dựng context, system/user prompt, kiểm tra evidence tag và nội dung không phù hợp, rồi chọn LLM hoặc fallback. Backend chọn đúng prediction cho thread, giữ lịch sử message và audit. [LLM contract](../../contracts/assistant-llm-contract.md) mô tả signature, citation và cách truyền history cụ thể.

## Grounding và trạng thái

Context tối thiểu phải mang `prediction_id`, `cutoff_day`, `risk_score`, `model_version`, yếu tố quan sát và limitation. Evidence ID trong câu trả lời phải thuộc prediction hiện tại; brief fallback được gắn nhãn riêng, không trình bày như output LLM đã xác minh. Review brief của cố vấn gồm `approve`, `edit`, `reject` và `base_version`; quyết định `intervene`, `monitor`, `dismiss` nằm ở case workflow khác.

Thiết kế gốc yêu cầu không truyền PII hoặc free text không đáng tin như instruction cho provider và đề xuất kiểm tra factual claim bằng rubric có người đánh giá. Validator trong code kiểm tra schema/evidence/unsafe terms theo quy tắc; điều đó không chứng minh mọi diễn giải của LLM đều đúng. Cần thử nghiệm grounding, timeout, provider failure và guideline version trước khi dùng trên dữ liệu thật.

`tests/test_advisor.py`, `tests/test_assistant_llm.py`, `tests/test_assistant_api.py`, `tests/test_assistant_streaming.py` là điểm bắt đầu kiểm tra hành vi. Đánh giá chất lượng ngôn ngữ và hữu ích với cố vấn được ghi riêng trong [LLM evaluation](../../assistant/llm-evaluation.md).
