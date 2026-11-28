# Contract tích hợp LLM — Assistant orchestration

Tài liệu bàn giao giữa **Backend** và **Prompt Engine / LLM adapter (Đạt)**.
Mọi mô tả dưới đây phản ánh code hiện tại trong `src/learnguard/assistant_context.py`,
`src/learnguard/advisor.py`, `src/learnguard/api.py`; không có hành vi "dự kiến tương lai"
nào được viết như đã triển khai.

## 1. Phân định trách nhiệm

| Thành phần | Chủ sở hữu | Trách nhiệm |
|---|---|---|
| `assistant_threads`, `assistant_messages` | Backend | Lưu thread/message, thứ tự, audit, phân quyền theo thread |
| `api._chat_history()` | Backend | Chọn ≤ 6 message đã lưu của đúng thread, ASC, loại message hiện tại và reply `pending` |
| `api._generate_assistant_reply()` | Backend | Chọn prediction theo 3 khóa, gọi orchestration, map kết quả sang response |
| `api._execute_assistant_turn()` | Backend | Chọn đường truyền history (native nếu Prompt Engine hỗ trợ, ngược lại bọc provider) |
| `assistant_context.build_student_assistant_context()` | Prompt Engine | Dựng context có cấu trúc (evidence, cohort, limitations) |
| `assistant_context.build_assistant_system_prompt()` | Prompt Engine | System prompt + guardrails |
| `assistant_context.build_assistant_user_prompt()` | Prompt Engine | User prompt từ context + câu hỏi |
| `assistant_context.execute_assistant_turn()` | Prompt Engine | Gọi provider, validate citation/unsafe terms, fallback |
| `assistant_context.validate_assistant_response()` | Prompt Engine | Kiểm tra hallucinated evidence + unsafe terms |
| `advisor.configured_assistant_provider()` | LLM adapter | Trả callable `(system_prompt, user_prompt) -> str` |
| `advisor.configured_assistant_stream_provider()` | LLM adapter | Trả callable `(system_prompt, user_prompt) -> Iterator[str]`, hoặc `None` |

Backend **không** sửa `SYSTEM_PROMPT`, `UNSAFE_TERMS`, `EVIDENCE_TAG_PATTERN`,
`ALLOWED_SUPPORT_OPTIONS`, `validate_assistant_response()` hay
`generate_assistant_fallback()`.

## 2. `execute_assistant_turn` — signature hiện tại

### 2.1 Prompt version và provider adapter

- AI Chat dùng `CHAT_PROMPT_VERSION` (giá trị hiện tại `assistant-chat-v3`); tên cũ
  `ASSISTANT_PROMPT_VERSION` vẫn được giữ làm alias tương thích.
- Advisor Brief dùng `ADVISOR_BRIEF_PROMPT_VERSION` (giá trị `advisor-v1`); `PROMPT_VERSION`
  tiếp tục là alias được ghi vào `AdvisorBrief.prompt_version` và `brief.created` audit.
- Chat JSON response giữ schema hiện tại. SSE metadata không còn trả trường `model` để tránh
  lộ cấu hình provider; event audit `assistant_response` ghi `prompt_version=CHAT_PROMPT_VERSION`
  trong cột audit hiện hữu, không thêm cột database.
- Timeout theo từng provider: 30 giây cho OpenAI-compatible cloud và Claude, 10 giây cho
  Gemini (mỗi lần thử), và `LEARNGUARD_OPENSOURCE_TIMEOUT_SECONDS` (mặc định 240) cho
  self-hosted OpenAI-compatible. HTTP error/timeout/response rỗng được truyền về orchestration
  để chạy fallback; chỉ Gemini retry 429/503/504/timeout (tối đa 4 lần thử).

### 2.2 Citation, claim validation và streaming

- Mỗi nhận định thực tế về sinh viên phải gắn `[evidence:<id>]` ngay sau mệnh đề được hỗ trợ.
  Backend xác minh evidence thuộc đúng student/enrollment, prediction và feature snapshot; kiểm
  `source_refs`, feature, observed value, ngữ cảnh topic, số liệu và cutoff trước khi trả
  `validation_status=passed`.
- Risk score được đối chiếu trực tiếp với prediction metadata. Các claim dạng khuyến nghị chỉ
  được duyệt nếu nằm trong những hình thức hỗ trợ an toàn đã được contract cho phép. Claim
  không citation nhưng không phải dữ kiện cụ thể về sinh viên (ví dụ hướng dẫn hội thoại chung)
  vẫn có thể qua; backend không tự gắn citation để chữa thiếu nguồn.
- Claim nội bộ có cấu trúc gồm text, evidence refs, feature liên quan, numeric values và
  verification status. Đây là representation nội bộ; không đổi JSON/SSE response hiện tại.
- Streaming Chat buffer toàn bộ output, validate, ghi message/audit rồi mới phát event `token`.
  Nếu validator/provider lỗi hoặc output không hợp lệ, nội dung sinh không được gửi; dùng phản
  hồi rule fallback với trạng thái lỗi/validation tương ứng. `metadata` không tiết lộ model
  metadata. Client có thể thấy độ trễ đến khi generation hoàn tất; payload `token` không đổi,
  còn việc loại field `model` khỏi `metadata` và thời điểm phát token được mô tả trong API contract.
- Validator kiểm tra scope và một tập claim/ngữ nghĩa/số liệu bằng quy tắc backend; hệ thống không
  thể chứng minh đầy đủ mọi suy luận tự nhiên bằng máy. Nội dung không được phân loại/mechanically
  verified cần tiếp tục ở dạng limitation hoặc được đưa về fallback. Raw TMA/VLE temporal
  provenance vẫn thiếu timestamp/window theo Phase 1.

Adapter endpoint/authentication:

| Provider | Non-stream endpoint | Streaming endpoint | Authentication |
|---|---|---|---|
| OpenAI chat | `https://api.openai.com/v1/chat/completions` | Cùng endpoint, `stream=true` | `Authorization: Bearer …` |
| OpenAI Advisor Brief | `https://api.openai.com/v1/responses` | Không dùng cho Brief | `Authorization: Bearer …` |
| Gemini | `.../v1beta/models/{model}:generateContent` | `.../{model}:streamGenerateContent?alt=sse` | `x-goog-api-key`; không đặt key trong URL |
| Claude | `https://api.anthropic.com/v1/messages` | Cùng endpoint, `stream=true` | `x-api-key` và `anthropic-version` |
| OpenAI-compatible | `{base_url}/chat/completions` | Cùng endpoint, `stream=true` | `Authorization: Bearer …` (hoặc cấu hình provider local) |

Các adapter dùng JSON request body, timeout hữu hạn và kiểm tra response text trước khi trả.
SSE generator đóng response khi hoàn thành, khi lỗi HTTP hoặc khi consumer đóng generator.

```python
def execute_assistant_turn(
    context: dict[str, Any],
    user_query: str,
    provider: Callable[[str, str], str] | None = None,
) -> dict[str, Any]:
```

Trả `dict` với một trong hai `status`:

| `status` | Khóa kèm theo | Ý nghĩa |
|---|---|---|
| `ASSISTANT_READY` | `content`, `citations`, `generation_method="llm"`, `validation_status="passed"` | Provider trả nội dung hợp lệ, không có evidence tag lạ, không có unsafe term |
| `ASSISTANT_FALLBACK` | `content`, `citations`, `generation_method="rule_template"`, `validation_status="passed_fallback"` | Provider `None`, lỗi, unsafe term, hoặc hallucinated evidence |

Backend đọc `content`, `citations`, `generation_method`, `validation_status`.
`status` không được đưa vào response HTTP (giữ nội bộ).

Hành vi bên trong (không thay đổi bởi backend):

1. Nếu `provider is None` → `generate_assistant_fallback()`.
2. Gọi `provider(system_prompt, user_prompt)` với system prompt và user prompt do Prompt Engine dựng.
3. Quét `UNSAFE_TERMS` trong văn bản (lowercase).
4. Ánh xạ citation alias `[evidence:REFn]` trong output sang evidence ID chuẩn trước khi validate.
5. Quét `EVIDENCE_TAG_PATTERN` để tìm tag không nằm trong `valid_evidence`; yêu cầu provider sửa một lần, sau đó fallback nếu vẫn không hợp lệ.
6. Nếu output không có tag, chỉ suy luận citation khi chủ đề đặc trưng khớp và có giá trị quan sát hoặc SHAP khớp với evidence. Claim định lượng không có citation khớp bị từ chối.
7. SHAP trong một mệnh đề có tag phải khớp SHAP của chính evidence được tag; kiểm tra SHAP toàn cục cũng từ chối giá trị không tồn tại trong metadata đã xác minh.
8. Với câu hỏi yếu tố đóng góp lớn nhất hoặc câu hỏi nhắc lại yếu tố đó, kiểm tra câu trả lời với evidence SHAP dẫn đầu do backend chọn. Nếu câu trả lời sai sau một lần yêu cầu sửa, trả fallback tập trung vào đúng evidence đó.
9. Chuẩn hoá citations và loại mọi token `[evidence:...]` khỏi `content`.
10. Bắt `ValueError/KeyError/TypeError/TimeoutError/OSError/RuntimeError/IndexError` → fallback.

## 3. `chat_history` — format, giới hạn, cách truyền

### 3.1 Format

```json
[
  {"role": "user", "content": "Vì sao sinh viên này rủi ro cao?"},
  {"role": "assistant", "content": "Điểm rủi ro ước lượng 77.0%…"}
]
```

Quy tắc bất biến (backend bảo đảm, có test):

1. Chỉ chứa message **đã lưu** trong `assistant_messages` của đúng `thread_id`.
2. Mỗi phần tử chỉ có đúng hai khóa `role`, `content`; `role` lấy 1:1 từ `sender_role`
   (`user`/`assistant`).
3. Sắp xếp `created_at` ASC (cũ → mới); lấy **6 phần tử cuối** (`ASSISTANT_HISTORY_LIMIT = 6`).
4. Không chứa message hiện tại (loại theo `message_id`).
5. Không chứa reply `validation_status="pending"` (chưa có nội dung để replay).
6. Bỏ message có `content` rỗng/sau `strip()`.
7. Không bao giờ chứa message của thread khác hoặc actor khác.

### 3.2 Cách truyền (đã triển khai)

`execute_assistant_turn()` **chưa** có tham số `chat_history`. Backend chọn đường truyền tại
`api._execute_assistant_turn()`:

- Nếu signature của Prompt Engine có tham số `chat_history` → truyền native:
  `execute_assistant_turn(context, user_query, provider, chat_history=history)`.
- Ngược lại → bọc provider tại `api._provider_with_history()` và chèn block lịch sử
  **trước** user prompt:

```text
=== LỊCH SỬ HỘI THOẠI (cũ → mới, tối đa 6 tin nhắn) ===
Cố vấn: <nội dung message user>
Trợ lý: <nội dung message assistant>
=== HẾT LỊCH SỬ ===

<user prompt của Prompt Engine>
```

Hệ quả: ở đường wrapper, history không nằm trong `context`, không ảnh hưởng `valid_evidence`,
và system prompt/guardrails của Prompt Engine giữ nguyên. Đường native chỉ kích hoạt khi
Đạt thêm tham số (xem §11, mục O1).

## 4. Student context input

```python
def build_student_assistant_context(
    prediction: dict[str, Any],
    cohort_stats: dict[str, Any] | None = None,
    case_history: dict[str, Any] | None = None,
) -> dict[str, Any]:
```

`prediction` là payload `RiskPrediction` đã được API xác minh cùng snapshot. Context Builder
không còn chấp nhận legacy payload chỉ có risk factors. Hàm từ chối nếu thiếu prediction ID,
student/enrollment identity, snapshot ID, snapshot student key, cutoff/schema metadata, đủ đúng
33 feature hoặc evidence không trỏ chính xác snapshot/feature/observed value đã xác minh.
Prediction `READY` phải có risk score và threshold hữu hạn. Các giá trị feature `0` hợp lệ;
`null`/missing bị từ chối.

Đầu ra:

| Khóa | Nội dung |
|---|---|
| `student_id`, `module`, `presentation` | Lấy từ `student_key` (dict hoặc object) hoặc các khóa phẳng |
| `cutoff_day` | Phải bằng `27` trên prediction và verified snapshot |
| `risk_score`, `threshold` | Giá trị hữu hạn từ prediction; thiếu/không hợp lệ thì từ chối context |
| `model_version` | Lấy từ prediction |
| `feature_snapshot_id`, `features` | Snapshot đã kiểm tra đúng enrollment/schema, đủ 33 feature không null |
| `valid_evidence` | `{evidence_id: {feature, observed_value, shap_value, direction}}`; direction chỉ suy ra khi SHAP metadata hợp lệ (`explained_class=at_risk`, `output_space=raw`, `base_value` hữu hạn và contribution scope hợp lệ) |
| `cohort_stats`, `case_history` | Do caller truyền; backend hiện truyền `{}` |
| `allowed_support_options` | `ALLOWED_SUPPORT_OPTIONS` của Prompt Engine |
| `limitations` | Từ prediction, mặc định `UNCERTAINTY_STATEMENT` |

Backend chỉ truyền prediction đã xác minh; `cohort_stats`/`case_history` chưa được dùng trong
luồng hiện tại. Khi thiếu SHAP metadata hợp lệ, evidence vẫn có thể được giữ nhưng hướng là
`Chưa xác định` và context thêm limitation thay vì suy hướng từ dấu SHAP. Backend hiện kiểm tra
snapshot cutoff/schema, nhưng không lưu timestamp/window cho từng bản ghi nguồn TMA/VLE; context
đưa limitation này ra prompt và không tuyên bố đã xác minh thời điểm dữ liệu thô.

## 5. Prediction identity requirements

Backend chọn prediction bằng `_student_prediction()` trước khi gọi bất kỳ LLM nào:

1. `payload_json.student_key.id_student == student_id` (so khớp chuỗi).
2. `status == "READY"` trong SQL; sau đó kiểm lại `risk_score is not None` trong Python.
3. Nếu thread có `module_code` → `code_module` phải khớp; nếu có `presentation_code` →
   `code_presentation` phải khớp.
4. Nhiều bản ghi khớp → chọn run mới nhất (`prediction_runs.created_at`, tie-break
   `prediction_id`).
5. Snapshot phải có đúng allowlist 33 feature, không có null, giá trị scalar hợp lệ; evidence
   phải tồn tại trong cả DB và prediction payload, có `source_refs=[snapshot_id]`, feature và
   observed value khớp snapshot.
6. Không khớp đủ → trả `None`; backend **không** gọi LLM và trả template
   `no_prediction`, `citations=[]`. Không bao giờ dùng prediction của sinh viên khác.

## 6. Citation format

- Prompt đưa cho model các alias ngắn như `[evidence:REF1]`, mỗi alias ánh xạ tới đúng một evidence trong context.
- Backend ánh xạ alias về `evidence_id` chuẩn từ `context["valid_evidence"]` trước khi validate; đây là ID từ
  `risk_factors[].evidence_id` của prediction hiện tại.
- Alias không được cung cấp hoặc evidence ID không hợp lệ → yêu cầu provider sửa một lần; vẫn không hợp lệ thì fallback.
- `citations` non-streaming luôn chứa evidence ID chuẩn đã xác minh. Nếu output không có tag, backend chỉ suy luận citation
  khi từ khóa chủ đề đặc trưng khớp và giá trị quan sát hoặc SHAP khớp evidence; không suy luận theo vị trí. Claim định lượng không có khớp xác minh bị từ chối. Không tìm được khớp thì `citations=[]`.
- Giá trị SHAP được kiểm tra riêng với metadata SHAP đã xác minh và phải khớp evidence được cite; không bị tính nhầm là số liệu quan sát của đặc trưng.
- Câu hỏi cụ thể về yếu tố đóng góp cao nhất hoặc nhắc lại yếu tố đó được đối chiếu với evidence SHAP dẫn đầu đã chọn từ context (so khớp cụm từ theo ranh giới từ để tránh nhầm “yếu tố đóng góp” thành “yếu tố đó”). Nếu LLM nêu yếu tố khác, bỏ qua số liệu quan sát, SHAP hoặc citation tương ứng sau lần sửa duy nhất, fallback trả lời trực tiếp bằng evidence dẫn đầu đã xác minh.
- Fallback tổng quát xếp các evidence có SHAP cao nhất trước và chỉ trình bày tối đa ba tín hiệu quan sát cùng giá trị SHAP tương ứng.
- Backend xoá mọi tag `[evidence:...]` khỏi `content` trước khi trả/lưu.
- Streaming: backend chỉ phát kết quả sau khi output hoàn chỉnh vượt guardrails; `citations`
  chỉ chứa evidence id được cite trong output hợp lệ — xem §8.

## 7. Guardrail execution boundaries

| Bước | Chạy ở đâu | Ghi chú |
|---|---|---|
| System prompt + `UNSAFE_TERMS` + `EVIDENCE_TAG_PATTERN` | Prompt Engine | Backend không sửa |
| Phát hiện unsafe term / hallucinated evidence | `execute_assistant_turn` (non-stream) | Vi phạm → yêu cầu provider sửa output một lần; vẫn vi phạm → fallback rule-template |
| Kiểm tra trước streaming | `execute_assistant_turn()` → `assistant_context.validate_assistant_response()` | Buffer toàn bộ output; chỉ phát sau khi hợp lệ |
| Fallback rule-template | `generate_assistant_fallback()` | Nội dung an toàn, `generation_method="rule_template"` |

Streaming hiện là pseudo/guarded SSE: backend buffer output, chạy guardrails, sau đó phát một
token đã được kiểm tra; nếu output vi phạm, backend phát Safe Fallback thay cho nội dung chưa
được xác thực. Không phát claim cho client trước khi validation hoàn tất.

## 8. Generation method và validation status

| Trường | Giá trị | Ý nghĩa |
|---|---|---|
| `generation_method` | `llm` | Nội dung do provider sinh và vượt guardrail |
| | `rule_template` | Fallback của Prompt Engine, hoặc câu trả lời an toàn của backend khi orchestration lỗi |
| `validation_status` | `passed` | LLM non-stream hợp lệ, hoặc stream không vi phạm |
| | `passed_fallback` | Fallback rule-template |
| | `no_prediction` | Không có prediction khớp identity; không gọi LLM |
| | `failed_validation` | Stream vi phạm guardrail (đã gửi client) |
| | `interrupted` | Client ngắt kết nối giữa stream |
| | `generation_failed` | Lỗi ngoài dự kiến khi orchestration; đã lưu câu trả lời an toàn |
| | `pending` | Reply đang tạo, hoặc phase B thất bại (xem §9) |

## 9. Xử lý lỗi

| Tình huống | Hành vi |
|---|---|
| Provider `None` (chưa cấu hình) | `ASSISTANT_FALLBACK`, `rule_template`, `passed_fallback` |
| Provider raise `OSError`/`TimeoutError`/`requests` error | `execute_assistant_turn` bắt → fallback `passed_fallback` |
| Provider trả unsafe term | Fallback rule-template; nội dung vi phạm không được lưu |
| Provider trả `[evidence:...]` không tồn tại | Fallback rule-template |
| `content` thiếu/rỗng | `422 invalid_request`; không ghi message, không gọi LLM |
| Thread không tồn tại (GET) | `404 not_found` |
| Thread thuộc actor khác | `403 forbidden`, trước mọi side effect |
| Lỗi DB ở phase B | `503 database_unavailable`; phase A đã commit nên còn cặp hỏi–đáp với reply `pending` |
| Exception ngoài dự kiến khi orchestration | Backend bắt, lưu câu trả lời an toàn (`generation_failed`), không trả 500 |
| Stream: provider lỗi giữa chừng | Lưu phần đã nhận (hoặc câu an toàn nếu chưa có gì), `generation_failed`, gửi `error` + `done(status="failed")` |

Streaming adapter (`advisor.py`) phân loại lỗi brief như sau (dùng cho `generate_brief`):
`provider_timeout` (TimeoutError/requests.Timeout), `provider_request_error`
(requests.RequestException), `provider_invalid_output` (ValueError/KeyError/TypeError/
JSONDecodeError), `provider_unavailable` (OSError). Các nhãn này **không** xuất hiện trong
`validation_status` của assistant; chúng nằm trong `advisor_briefs.validation_status`.

## 10. Timeout và cancellation

- HTTP call tới provider dùng `PROVIDER_TIMEOUT_SECONDS = 30` cho OpenAI-compatible cloud và
  Claude, `timeout=10` cho Gemini, và `_opensource_timeout()` (mặc định 240 giây) cho
  self-hosted. Gemini retry tối đa 4 lần cho 429/503/504 và timeout kết nối; provider khác
  không retry tự động.
- Không có transaction/connection/row lock nào mở trong lúc chờ provider (phase A commit trước).
- Client ngắt stream → `GeneratorExit`: backend gọi `close()` trên generator provider (nếu có),
  lưu reply với `validation_status="interrupted"` khi đã có nội dung, rồi re-raise.
  Nếu chưa có token nào, không có row nội dung nào được ghi (reply giữ `pending`).
- Server không chủ động huỷ request provider đang chạy ngoài việc đóng generator ở trên.
- Adapter trả `None` → backend coi là "không hỗ trợ stream" và gửi đúng một chunk thật,
  không cắt nhỏ câu trả lời hoàn chỉnh.

## 11. Open items (trạng thái thật)

| # | Item | Trạng thái | Bằng chứng |
|---|---|---|---|
| O1 | Thêm `chat_history: list[dict[str,str]] \| None = None` vào `execute_assistant_turn` | **OPEN** — backend đã sẵn sàng tự nhận, nhưng signature hiện tại chưa có tham số | `api._execute_assistant_turn()` dò `inspect.signature`; test `test_history_is_handed_to_the_prompt_engine_when_it_accepts_it` chứng minh đường native hoạt động khi có tham số |
| O2 | Chính sách cắt token cho 6 message | **OPEN** — backend cắt theo số message, chưa có trần ký tự/token | `api._chat_history()` dùng `history[-6:]` |
| O3 | Docstring/type của provider mở rộng thành `str \| Iterator[str]` | **OPEN** — streaming đã chạy qua `configured_assistant_stream_provider()` với callable riêng; docstring provider vẫn `-> str` | `advisor.py` kiểu `Callable[[str, str], str]` |
| O4 | Xác nhận role `"user"` cho cố vấn (không dùng `"advisor"`) | **RESOLVED trong implementation**, cần Đạt ack | `api._chat_history()` map 1:1 `sender_role`; test `test_second_turn_includes_first_turn_once` |
| O5 | Cơ chế retry/recovery cho reply `pending` sau phase B thất bại | **OPEN** — hiện chỉ có thể retry bằng request mới; chưa có endpoint/job | `docs/contracts/api-contracts.md` §11; test `test_audit_failure_in_phase_b_keeps_the_turn_without_a_partial_reply` |
| O6 | Guardrail cho streaming (chặn trước khi tới client) | **OPEN, giới hạn cố hữu** — đã thống nhất đánh dấu `failed_validation` + event `error` | `api._stream_validation_status()` |

Không có item nào ở trên được đánh dấu hoàn thành khi code chưa có.

## 12. Checklist review — Đạt (Prompt Engine / LLM adapter)

- [ ] Xác nhận `execute_assistant_turn` giữ signature `(context, user_query, provider)`; nếu
      thêm `chat_history` thì dùng keyword-only hoặc tham số thứ 4 như §11 O1.
- [ ] Xác nhận `chat_history` được render đúng thứ tự cũ → mới khi dùng đường native.
- [ ] Xác nhận role `"user"`/`"assistant"` là đúng cho mọi provider.
- [ ] Xác nhận `valid_evidence` keys trùng `risk_factors[].evidence_id`.
- [ ] Xác nhận alias `[evidence:REFn]` được ánh xạ chính xác về evidence ID chuẩn trước validation.
- [ ] Xác nhận `ASSISTANT_READY`/`ASSISTANT_FALLBACK` và các khóa `content`, `citations`,
      `generation_method`, `validation_status` là contract ổn định.
- [ ] Xác nhận hành vi fallback khi provider `None`, unsafe term, hallucinated evidence.
- [ ] Xác nhận `configured_assistant_stream_provider()` trả `None` khi không có stream thật.
- [ ] Chốt chính sách token (O2) và retry `pending` (O5).

## 13. Checklist review — Backend (implementation khớp docs)

- [ ] `tests.test_assistant_api` + `tests.test_assistant_streaming` +
      `tests.test_assistant_transactions` pass.
- [ ] Chạy full suite với PostgreSQL tạm để bao gồm integration tests.
- [ ] Mọi thay đổi `validation_status` mới được cập nhật §8 và `docs/contracts/api-contracts.md` §9.
- [ ] Mọi thay đổi kiểu dữ liệu `citations` được cập nhật §6.
- [ ] Không có đoạn code nào sửa `SYSTEM_PROMPT`, `UNSAFE_TERMS`, `EVIDENCE_TAG_PATTERN`,
      `generate_assistant_fallback`, `validate_assistant_response`.
- [ ] Không có transaction mở trong lúc gọi provider/stream (kiểm tra phase A/B).
