# Contract tích hợp LLM — Assistant orchestration (BE-04)

Tài liệu bàn giao giữa **Backend (Công Anh)** và **Prompt Engine / LLM adapter (Đạt)**.
Mục tiêu: thống nhất cách backend truyền lịch sử hội thoại mà **không** thay đổi system prompt,
citation validator hay AI guardrails hiện có.

## 1. Phân định trách nhiệm

| Thành phần | Chủ sở hữu | Trách nhiệm |
|---|---|---|
| `assistant_threads`, `assistant_messages` | Backend | Lưu thread/message, thứ tự thời gian, audit, phân quyền theo thread |
| `api._chat_history()` | Backend | Chọn ≤6 message đã lưu của **đúng thread**, ASC, loại message hiện tại |
| `api._generate_assistant_reply()` | Backend | Chọn prediction theo 3 khóa, gọi orchestration, ánh xạ kết quả sang response |
| `assistant_context.build_student_assistant_context()` | Prompt Engine | Dựng context có cấu trúc (evidence, cohort, limitations) |
| `assistant_context.build_assistant_system_prompt()` | Prompt Engine | System prompt và guardrails |
| `assistant_context.build_assistant_user_prompt()` | Prompt Engine | Định dạng user prompt từ context + câu hỏi |
| `assistant_context.execute_assistant_turn()` | Prompt Engine | Gọi provider, validate citation/unsafe terms, fallback |
| `advisor.configured_assistant_provider()` | LLM adapter | Trả callable `(system_prompt, user_prompt) -> text` |

Backend **không** sửa system prompt, danh sách `UNSAFE_TERMS`, `EVIDENCE_TAG_PATTERN`,
`generate_assistant_fallback()` hay bất kỳ logic validate nào.

## 2. Interface hiện tại (không đổi)

```python
# assistant_context.execute_assistant_turn — nguyên trạng
def execute_assistant_turn(
    context: dict[str, Any],
    user_query: str,
    provider: Callable[[str, str], str] | None = None,
) -> dict[str, Any]: ...

# advisor.configured_assistant_provider — nguyên trạng
def configured_assistant_provider() -> Callable[[str, str], str] | None: ...
```

## 3. Cách backend truyền history (đã triển khai)

Vì `execute_assistant_turn()` chưa có tham số `chat_history`, backend bọc provider tại
`api._provider_with_history()`:

```python
def grounded(system_prompt: str, user_prompt: str) -> str:
    return provider(system_prompt, prefix + user_prompt)
```

Trong đó `prefix` là block do backend dựng:

```text
=== LỊCH SỬ HỘI THOẠI (cũ → mới, tối đa 6 tin nhắn) ===
Cố vấn: <nội dung message user>
Trợ lý: <nội dung message assistant>
=== HẾT LỊCH SỬ ===

```

Sau đó `execute_assistant_turn(ctx, user_query, grounded_provider)` chạy **nguyên vẹn**:
system prompt, user prompt của Prompt Engine, validate citation/unsafe terms, fallback.

Hệ quả cần biết: history nằm **trước** user prompt của Prompt Engine, không nằm trong
`context` và không ảnh hưởng tới `valid_evidence`.

## 4. Cấu trúc `chat_history`

```json
[
  {"role": "user", "content": "Vì sao sinh viên có rủi ro cao?"},
  {"role": "assistant", "content": "Điểm rủi ro ước lượng 77.0%..."}
]
```

Quy tắc bất biến:

1. Chỉ chứa message **đã lưu** trong `assistant_messages` của đúng `thread_id`.
2. Sắp xếp `created_at` ASC (cũ → mới).
3. Tối đa **6** phần tử (`ASSISTANT_HISTORY_LIMIT`), lấy 6 message gần nhất.
4. **Không** chứa message hiện tại (đã persist trước orchestration nhưng bị loại theo `message_id`).
5. `role` ánh xạ 1:1 từ `assistant_messages.sender_role`: `"user"` → `"user"`, `"assistant"` → `"assistant"`.
6. Không có history của thread khác; quyền truy cập thread do BE-01 bảo đảm.

## 5. Hành vi khi thiếu prediction

Nếu thread có `student_id` nhưng không có prediction `READY` khớp đủ
`(id_student, code_module, code_presentation)`:

- Backend **không** gọi `build_student_assistant_context()` và **không** gọi LLM.
- Trả template cố định: `Hiện chưa tìm thấy hồ sơ dự báo rủi ro cho sinh viên <id> tại mốc Ngày 27.`
- Kết quả ghi vào message: `generation_method="rule_template"`, `validation_status="no_prediction"`, `citations=[]`.
- Không có SHAP/risk score của sinh viên khác trong mọi trường hợp.

Nếu thread chưa có `student_id`, backend trả hướng dẫn chọn sinh viên (có thể qua LLM với
system prompt tối giản, không kèm dữ liệu dự báo).

## 6. Xử lý lỗi

| Tình huống | Hành vi |
|---|---|
| Provider ném `OSError`/`TimeoutError`/lỗi HTTP | `execute_assistant_turn` bắt và trả `generate_assistant_fallback()`; message lưu với `generation_method="rule_template"`, `validation_status="passed_fallback"` |
| Provider trả văn bản chứa `UNSAFE_TERMS` | Fallback rule-template (guardrails của Prompt Engine), không lưu nội dung vi phạm |
| Provider trả `[evidence:<id>]` không tồn tại | Fallback rule-template (hallucination guard) |
| Thiếu `content`/rỗng | `422 invalid_request`, không ghi message, không gọi LLM |
| Thread không tồn tại | `404 not_found` (GET) — POST tự tạo thread mới với `actor_id` của caller |
| Thread không thuộc actor | `403 forbidden` trước khi ghi bất cứ thứ gì |
| Lỗi DB ở phase ghi thứ hai | `503 database_unavailable`; phase A đã commit nên thread giữ nguyên cặp hỏi–đáp với reply `pending`, không có ghi dở dang |
| Lỗi ngoài dự kiến trong orchestration | Backend bắt, lưu câu trả lời an toàn với `generation_method="rule_template"`, `validation_status="generation_failed"` (không lộ stack trace) |

## 7. Điểm cần phối hợp (open items với Đạt)

1. **Đề xuất tham số native** (chưa áp dụng, cần Đạt review):

```python
def execute_assistant_turn(
    context: dict[str, Any],
    user_query: str,
    provider: Callable[[str, str], str] | None = None,
    chat_history: list[dict[str, str]] | None = None,
) -> dict[str, Any]: ...
```

Khi đó backend sẽ bỏ wrapper và truyền `chat_history` trực tiếp; Prompt Engine tự quyết định
cách render history (vị trí, định dạng, giới hạn token) — vẫn giữ nguyên guardrails và validator.

2. **Giới hạn token**: 6 message có thể dài; đề xuất Prompt Engine cắt theo ký tự/token thay vì
   backend cắt cứng, hoặc backend thêm trần ký tự (ví dụ 4.000 ký tự/thread) nếu Đạt đồng ý.
3. **Provider streaming**: backend đã thêm `configured_assistant_stream_provider()` trả về
   `(system, user) -> Iterator[str]` (OpenAI/Open-source: `stream: true`; Gemini:
   `:streamGenerateContent?alt=sse`; Claude: SSE `content_block_delta`). Hàm
   `execute_assistant_turn(context, query, provider)` vẫn giữ nguyên và tiếp tục dùng cho
   non-streaming. Docstring của hàm provider hiện là `-> str`; nếu Đạt muốn chuẩn hoá, có thể mở
   rộng type thành `str | Iterator[str]` mà không đổi hành vi.
   Giới hạn của streaming: guardrails `validate_assistant_response` chỉ chạy sau khi stream xong,
   nên nội dung vi phạm đã tới client; backend đánh dấu `validation_status="failed_validation"`
   và gửi event `error` để frontend xử lý, không tự sửa nội dung model.
4. **Vai trò**: xác nhận dùng `"user"` cho cố vấn (không dùng `"advisor"`) để tương thích
   OpenAI/Gemini/Anthropic role conventions.

## 8. Kiểm thử hiện có

`tests/test_assistant_api.py::AssistantMultiTurnTests` xác minh: lượt 1 không có history, lượt 2 có
đúng lượt 1 một lần, giới hạn 6 message, history không vượt thread, thứ tự ASC, `count` chính xác,
provider lỗi vẫn lưu fallback an toàn, `content` rỗng bị từ chối mà không ghi dữ liệu.
