# Backend Phase 3 — AI-04: Citation & Output Guardrails

**Ngày:** 26/11/2026 (Asia/Bangkok)  
**Branch:** `backend` (`HEAD=8bc4089`); không checkout branch  
**Database schema:** không thay đổi  
**Provider calls:** chỉ mock; không gọi LLM thật

## Trạng thái workspace và bảo toàn thay đổi

Workspace vẫn ở branch `backend`, ahead 2 commit so với `origin/backend`. Các chỉnh sửa Phase 2
đã tồn tại khi bắt đầu Phase 3 được giữ nguyên; không checkout, reset, stash hoặc discard. Những
file Phase 2 còn modified/untracked nhưng không sửa trong Phase 3 gồm `advisor.py`,
`test_advisor.py`, `test_provider_adapters.py` và `backend-phase-2.md`. Hai contract files đang
có thay đổi Phase 2 cũng được cập nhật thêm cho AI-04, không ghi đè nội dung cũ.

## Implementation

### Claim/evidence validation

- Thêm representation nội bộ `AssistantClaim` gồm claim text, evidence refs, feature liên quan,
  numeric values và verification status. Đây không phải API model và không làm đổi JSON response.
- Context Builder đưa vào mỗi evidence record các khóa student, module, presentation, prediction,
  snapshot, `source_refs`, feature và observed value. Validator yêu cầu chúng khớp đúng context;
  kiểm feature thuộc schema, observed value khớp snapshot, citation ID tồn tại và citation gắn với
  nội dung phù hợp theo nhóm/chủ đề feature.
- Claim thực tế về sinh viên cần citation. Khuyến nghị không tự nhận là dữ kiện về sinh viên;
  recommendation phải thuộc các loại hỗ trợ cho phép. Backend không tự gắn top evidence khi model
  không trả citation; hướng dẫn chung không cần citation sẽ có `citations=[]`.
- Risk score và threshold được so với prediction/context. Kiểm tra số liệu feature và count vẫn
  đối chiếu snapshot/evidence. Kiểm cutoff chính xác và từ chối observation-day metadata sau ngày
  cutoff nếu metadata này có mặt.
- Guardrails từ chối unsafe/cause/certainty/intervention phrases, prompt injection dạng lộ chỉ thị,
  citation giả, nội dung feature không khớp, model hash và raw feature key. Output an toàn còn lại
  được sanitize trước khi trả.
- Lỗi bất kỳ từ validator ở đường non-stream trả rule fallback. Streaming fail closed nếu context
  thiếu hoặc validator ném exception.
- Khi chưa có prediction đã xác minh, backend không gọi provider để sinh nhận định; chỉ trả thông
  báo rule-based về thiếu hồ sơ/ngữ cảnh.

### Streaming safety và persistence

- Provider stream được buffer hoàn toàn; backend validate rồi persist message/audit, sau đó mới phát
  event `token`. Không còn token LLM từng phần ra client.
- Output không hợp lệ bị thay bằng rule fallback, lưu `failed_validation`, phát `error` và chỉ gửi
  phần fallback. Provider exception không lưu/hiển thị phần sinh dở; lưu phản hồi an toàn với trạng
  thái `generation_failed`. Client ngắt trước validation để lại safe content với `interrupted`.
- Reply được persist trước token nên client đóng kết nối sau đó không làm đổi validation status.
- SSE `metadata` không còn trường `model`; giữ tên event và shape của `token.delta`, `citations`
  và `done`. Không có migration hoặc thay đổi database schema.

## Files changed in Phase 3

- `src/learnguard/assistant_context.py` — structured claim representation, citation/scope/numeric/
  cutoff checks, output restrictions, fail-closed orchestration.
- `src/learnguard/api.py` — buffered SSE validation, fallback/error persistence and safe metadata.
- `src/learnguard/contracts.py` — internal `AssistantClaim` model.
- `tests/test_assistant_llm.py` — scope, citation relevance, missing citation, number, cutoff,
  post-cutoff metadata, unsafe text and validator exception cases.
- `tests/test_assistant_streaming.py` — buffer-before-send, invalid output, validator/provider errors,
  client disconnect and persistence cases.
- `tests/test_assistant_api.py` — no auto-citation for citation-free general text, safe valid mock
  recommendation and SSE metadata contract.
- `docs/contracts/assistant-llm-contract.md` and `docs/contracts/api-contracts.md` — guardrail and
  updated streaming contract, with compatibility note.
- `docs/reports/backend-phase-3.md` — this report.

## Tests and checks

Final regression command, using `LEARNGUARD_LLM_PROVIDER=none` and mocks for provider tests:

```text
pytest -q tests/test_provider_adapters.py tests/test_api.py tests/test_assistant_api.py \
  tests/test_assistant_llm.py tests/test_assistant_streaming.py \
  tests/test_assistant_transactions.py tests/test_advisor.py
127 passed, 58 subtests passed
```

This includes AI-01 API/provenance/context regressions and Phase 2 provider/Advisor regressions.
The final run had no failures or skips. Ruff on all changed Python files, including the Phase 2
files already present in the working tree:

```text
ruff check: All checks passed
ruff format --check: 9 files already formatted
git diff --check: passed
```

The full repository suite and a live provider integration were not run.

## API compatibility

- Non-stream JSON schema is unchanged. No database columns or HTTP response fields were added.
- SSE event names remain unchanged. `metadata.model` was removed to avoid exposing provider
  configuration. The repository frontend hook only checks the event/status and does not read
  `model`; an external client depending on that field must remove the dependency.
- Token delivery is no longer incremental: the complete validated response is emitted as one
  `token.delta` after persistence. This raises time-to-first-token but is required to prevent
  unvalidated content reaching clients. This semantic change is documented in the API contract.

## Acceptance and remaining limitations

| Criterion | Result |
|---|---|
| Citation ID, student/enrollment, prediction, snapshot and source refs checked | **PASS** |
| Evidence-feature topic/value relationship checked | **PASS** for mechanically recognized feature topics and numbers |
| Risk score, metric values and cutoff checked | **PASS** |
| No automatic citation assignment to model output | **PASS** |
| Unsupported/validator-error output cannot receive `passed` | **PASS** |
| Unvalidated generated stream content never reaches client | **PASS** |
| Persistence status reflects validation/generation/disconnect result | **PASS** |
| AI-01 and Phase 2 targeted regression suite | **PASS** — 127 tests, 58 subtests |
| Ruff and format checks on changed Python files | **PASS** |

Natural-language entailment cannot be proven completely by deterministic backend checks. Claim
classification and feature-topic association use explicit rule sets and numbers; unfamiliar
paraphrases can require fallback or may not be fully machine-verifiable. The validator therefore
does not claim formal semantic proof. Raw TMA/VLE source timestamps/windows are still absent from
the persisted snapshot contract, as recorded in the Phase 1 report; `cutoff_day=27` cannot by
itself verify upstream temporal validity. A temporal provenance contract from the ML pipeline is
still required.

## Conclusion

AI-04 passes the targeted acceptance checks for scope-bound citations, numerical/cutoff guardrails,
no auto-citations, and validate-before-send streaming. The API compatibility impact of SSE buffering
and removal of `metadata.model`, plus the limits of automatic semantic verification and upstream
temporal provenance, are documented for review. Phase 4 has not been started.
