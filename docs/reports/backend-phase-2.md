# Backend Phase 2 — AI-03: Provider Adapter & Prompt Foundation

**Ngày:** 26/11/2026 (Asia/Bangkok)  
**Phạm vi:** adapter Gemini, Claude, OpenAI/OpenAI-compatible; prompt version metadata  
**Branch:** `backend` (`HEAD=8bc4089`); không checkout branch  
**Database schema:** không thay đổi  
**External provider calls:** không thực hiện; tests mock toàn bộ HTTP requests

## Trạng thái và giữ nguyên thay đổi

Workspace ở branch `backend`, hiện ahead 2 commit so với `origin/backend`. Phase 1 report
ghi nhận trạng thái trước đó; các thay đổi Phase 1 đã nằm trong commit hiện tại hoặc được giữ
nguyên. Trong Phase 2, không reset, stash, checkout hoặc discard file nào. Working tree sau
Phase 2 có thay đổi ở các file liệt kê dưới đây; Phase 1 validation trong
`assistant_context.py` và API isolation trong `api.py` vẫn được giữ nguyên.

## Implementation

### Provider adapter

- Gemini non-streaming và streaming gửi API key bằng `x-goog-api-key`; key không còn nằm
  trong URL. Streaming vẫn dùng endpoint `streamGenerateContent?alt=sse`.
- OpenAI chat dùng Chat Completions; Advisor Brief dùng Responses API với bearer auth,
  JSON content type và request `store=false` như trước.
- Claude dùng Messages API với `x-api-key` và `anthropic-version`; OpenAI-compatible dùng
  `{base_url}/chat/completions` với bearer auth.
- Tất cả adapter giữ interface hiện tại và timeout 30 giây. Non-streaming từ chối response
  malformed/rỗng thay vì chuyển `None` thành chuỗi. Stream đóng response trong `finally`,
  bao gồm khi HTTP status lỗi hoặc consumer đóng generator; stream không phát text bị từ chối.
- Advisor Brief chỉ fallback từ Responses API sang chat-compatible khi response có cấu trúc
  không hỗ trợ/không hợp lệ. Lỗi transport, auth, HTTP và timeout được truyền lên, không tạo
  request thứ hai ngoài dự kiến.
- Không có streaming Advisor Brief; behavior này chưa đổi.

### Prompt version metadata

- Chat có hằng `CHAT_PROMPT_VERSION = "assistant-chat-v2"`; hai tên cũ
  `ASSISTANT_PROMPT_VERSION` và `PROMPT_VERSION` tiếp tục là alias.
- Advisor có hằng `ADVISOR_BRIEF_PROMPT_VERSION = "advisor-v1"`; `PROMPT_VERSION` tiếp tục
  là alias tương thích.
- `assistant_response` audit ghi chat prompt version vào trường `prompt_version` hiện có;
  Advisor Brief tiếp tục lưu/audit `advisor-v1`.
- Không thêm field vào Chat HTTP/SSE response và không đổi database schema.

## Files changed

- `src/learnguard/advisor.py` — auth/endpoint behavior, validation, timeout, stream cleanup,
  Advisor prompt version constant.
- `src/learnguard/assistant_context.py` — canonical Chat prompt version constant, giữ aliases.
- `src/learnguard/api.py` — ghi Chat prompt version vào `assistant_response` audit.
- `tests/test_provider_adapters.py` — mock contract tests cho bốn provider.
- `tests/test_assistant_llm.py` — xác nhận Gemini key header, không ở URL.
- `tests/test_advisor.py` — xác nhận Advisor version, endpoint, bearer auth và timeout.
- `tests/test_assistant_api.py` — xác nhận Chat prompt version trong audit.
- `docs/contracts/assistant-llm-contract.md` — prompt version và provider adapter contract.
- `docs/contracts/api-contracts.md` — audit metadata hiện hữu.

## Tests and checks

Chạy với `LEARNGUARD_LLM_PROVIDER=none`; các test provider mock `requests.post` nên không gọi
dịch vụ thật:

```text
pytest -q tests/test_provider_adapters.py tests/test_api.py tests/test_assistant_api.py \
  tests/test_assistant_llm.py tests/test_assistant_streaming.py \
  tests/test_assistant_transactions.py tests/test_advisor.py
116 passed, 49 subtests passed
```

Regression của AI-01 nằm trong `test_api.py` và `test_assistant_api.py`; toàn bộ test context,
provenance và API isolation trong bộ regression được chạy cùng và pass. Các test provider
kiểm tra endpoint, auth header, body, timeout, response parsing, HTTP error, timeout, streaming,
non-streaming, lỗi response rỗng/malformed và đóng response. Không có test thất bại hoặc bị
skip trong lần chạy này.

Ruff trên các file Python liên quan:

```text
ruff check: All checks passed
ruff format --check: 7 files already formatted
```

Không chạy full repository suite. Phase 1 report có ghi nhận một lỗi Ruff ngoài phạm vi tại
`tests/test_ml.py:12` (`F401`); Phase 2 không sửa file này.

## Acceptance

| Tiêu chí | Kết quả |
|---|---|
| Provider endpoint/auth/payload được kiểm bằng mock | **PASS** |
| API key không xuất hiện trong URL | **PASS** |
| Timeout và HTTP errors được kiểm; không gọi thật | **PASS** |
| Streaming/non-streaming parsing và cleanup | **PASS** |
| Prompt version có trong Chat và Advisor audit metadata | **PASS** |
| Không đổi response schema hoặc database schema | **PASS** |
| AI-01 Context Builder và API isolation regression | **PASS** — gồm trong 116 tests, 49 subtests |
| Ruff check và format check trên file liên quan | **PASS** |

## Remaining issues and risks

- Chưa chạy smoke test với credential/provider thật; kết quả chỉ xác nhận request contract qua
  mocks và orchestration/regression trong môi trường local.
- Timeout cố định 30 giây; chưa có retry/backoff tự động. Đây là behavior được giữ có chủ đích
  để tránh nhân đôi request khi lỗi auth/transport.
- OpenAI-compatible authentication phụ thuộc server local; một số endpoint local có thể không
  cần bearer key. Cần xác nhận cấu hình deploy thực tế.
- Temporal provenance của raw TMA/VLE vẫn là limitation AI-01 trong
  `backend-phase-1.md`; Phase 2 không thay đổi phần đó.
- Full backend suite và PostgreSQL integration chưa được chạy.

## Kết luận

AI-03 phần Provider Adapter và Prompt Foundation đạt acceptance trong phạm vi đã kiểm: provider
mock tests, Chat/Advisor prompt version metadata, và regression AI-01 đều xanh. Không bắt đầu
AI-04; các vấn đề cần phối hợp tiếp theo là xác nhận cấu hình OpenAI-compatible ở môi trường
deploy và kiểm tra smoke/integration có credential được quản lý an toàn ngoài CI.
