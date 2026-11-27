# Backend Phase 0 Audit — AI-01 đến AI-04

**Ngày audit:** 26/11/2026 (Asia/Bangkok)  
**Mục tiêu branch:** `llm`  
**Ref được audit:** `origin/llm` tại `6ca63f3080a6e4f024c035b8e71880702fe950c1`  
**Review tham chiếu:** commit `2a935d2` ngày 25/11/2026  
**Phạm vi:** read-only audit implementation và test; chỉ tạo báo cáo này, không đổi code hoặc schema.

## 1. Trạng thái checkout và phương pháp

Checkout đang mở thực tế **không phải branch `llm`**: branch hiện hành `backend`, `HEAD=ef782fdf57cc9d8cbd47c4288e7355098c505b7c`, `origin/backend` phía sau một commit (`ahead 1`). Có thay đổi sẵn của người dùng: `src/learnguard/api.py` modified; `docs/planning/tasks/PLAN_CONG_ANH_AI_REVIEW.md` và `tests/provenance_fixtures.py` untracked. Không file nào trong số này bị sửa bởi audit. Vì vậy implementation baseline bên dưới được đọc từ ref `origin/llm`, còn test runtime được thử bằng bản archive ref đó trong `/tmp/llm-audit` để không đụng working tree.

`origin/llm` là commit `6ca63f3` (“Merge branch 'llm' … into llm”), descendant của review `2a935d2`. Ref đã khác `backend` đáng kể (68 paths thay đổi, gồm refactor docs, CI/test và AI code). Đường dẫn tài liệu đã được di chuyển giữa hai ref: trên `origin/llm`, `TASKS_DAT_LLM.md` ở `docs/tasks/TASKS_DAT_LLM.md`, `assistant-llm-contract.md` ở `docs/assistant-llm-contract.md`, API contract ở `docs/api-contracts.md`; trên checkout hiện tại các file tương ứng ở `docs/planning/tasks/` và `docs/contracts/`.

## 2. Current architecture

1. **HTTP/auth/orchestration — `api.py`:** Flask API xác thực advisor/admin và sở hữu thread/message. Assistant kiểm tra thread ownership trước side effects; backend đọc lịch sử của đúng thread, chọn prediction theo student + module + presentation (+ optional prediction ID), dựng context và điều phối brief/chat/streaming.
2. **Persistence — `db.py`:** SQLite local hoặc PostgreSQL qua compatibility wrapper. Mô hình gồm `prediction_runs`, `feature_snapshots`, `risk_predictions`, `risk_factors`, `advisor_briefs/reviews`, `audit_events`, `assistant_threads/messages/feedback`. PostgreSQL schema được quản lý bằng Alembic; SQLite có `SCHEMA` và migration nhẹ trong `init_db`.
3. **Domain/API payload — `contracts.py`:** `StudentKey`, `FeatureSnapshot`, `RiskFactor`, `SHAPMetadata`, `RiskPrediction`; cutoff ngày 27, feature schema và allowlist 33 cột được định nghĩa ở đây.
4. **AI context & chat guardrails — `assistant_context.py`:** context builder, prompt system/user tiếng Việt, history serialization, citation/claim checks, output sanitizer và deterministic fallback.
5. **Brief/provider adapter — `advisor.py`:** chuẩn hóa/validate Advisor Brief, deterministic fallback, OpenAI/Gemini/Claude/OpenAI-compatible adapter, opt-in qua env + data-sharing approvals; có non-streaming và SSE streaming adapter.
6. **Request lifecycle:** chat tách transaction ghi câu hỏi/reserve reply, generation bên ngoài transaction, rồi transaction hoàn tất reply/audit. Multi-turn nạp tối đa sáu message đã lưu; stream gửi token rồi mới kiểm tra output ở cuối.

## 3. AI-01–AI-04 implementation status

| Hạng mục | Trạng thái trên `origin/llm` | Bằng chứng và phần còn thiếu |
|---|---|---|
| **AI-01 Context Builder & Data Isolation** | **Đã có kiểm tra chặt ở API; còn đường legacy trong helper; chưa nghiệm thu đầy đủ** | `_student_prediction()` so khớp student/module/presentation, prediction ID, READY, cutoff, snapshot identity/schema; đối chiếu DB `risk_factors` với payload, `source_refs`, observed values và features snapshot; thiếu dữ liệu thì không tìm prediction thay thế ngoài exact match. `build_student_assistant_context()` nhánh provenance yêu cầu snapshot ID, đúng 33 feature khác null, evidence feature/observed value/source_refs khớp, SHAP metadata không hợp lệ thì hướng không xác định. Tuy vậy nhánh tương thích khi `features` không hiện diện còn chấp nhận evidence chỉ theo ID, tự gán identity cho evidence và suy hướng theo SHAP sign. Pipeline snapshot chỉ lưu map feature + cutoff/schema; không mang timestamp/window từng nguồn thô để tự chứng minh ngày nguồn TMA/VLE. Fixture API cũ thường không truyền `snapshots`, khiến helper chỉ ghi `{}` và API strict production không dùng được fixture đó. |
| **AI-02 Multi-Turn Chat** | **Orchestration hoạt động trong code; acceptance end-to-end chưa xác nhận** | API lọc message của thread, loại message hiện tại và pending, lấy tối đa 6 ASC. `execute_assistant_turn(..., chat_history=...)` đã hỗ trợ history; prompt đặt history trong vùng dữ liệu riêng, làm sạch delimiter và tránh lặp query mới. Thread/student đổi scope được xử lý ở API. Chưa có token/ký tự budget: giới hạn chỉ theo số message. Cần xác minh test 3 lượt qua API khi fixture provenance đầy đủ; lần audit này API test không collection được vì thiếu dependency môi trường. Chính sách replay fallback/interrupted/generation_failed chưa đủ cụ thể để chứng minh từng trạng thái. |
| **AI-03 Prompt Engine & Vietnamese** | **Nền tảng đã triển khai; chất lượng và đồng nhất brief/chat còn mở** | Chat có `assistant-chat-v2`, system/user prompt riêng, hướng dẫn tiếng Việt, không nhân quả, cutoff ngày 27, human-in-the-loop và câu hỏi follow-up đi thẳng trọng tâm. Advisor Brief có prompt version `advisor-v1`, schema/validator riêng và fallback tiếng Việt. Còn nội dung brief `summary_for`/`observation_for` chứa raw feature/model-version kỹ thuật; prompt version có metadata Chat nhưng API persistence/response contract cần thống nhất. Chưa có quality evaluation đủ chứng minh tự nhiên/tính hành động; phần lớn kiểm tra là unit assertions và rules. |
| **AI-04 Citation & Output Guardrails** | **Non-stream đã mở rộng đáng kể; streaming và bao phủ mọi claim còn rủi ro P0** | Validator kiểm ID tồn tại, student/prediction scope, từ unsafe, số liệu evidence trong clause có citation, risk score/threshold/cutoff toàn cục, SHAP direction/topic; LLM trả structured citation metadata, sanitizer xóa evidence token/raw feature/hash. Unit tests có cases ID giả, evidence student khác, mismatch 4/40 và score giả. Validator không phải semantic entailment tổng quát; claim phức tạp/văn bản không gắn citation có thể không được chứng minh đầy đủ. Streaming hiện gửi token trước khi validate toàn response; sau đó chỉ đánh dấu `failed_validation`/gửi error, nên nội dung đã tới client trước khi phát hiện. Đây là giới hạn quan trọng với yêu cầu “không trả nội dung chưa vượt guardrails”. |

**Đánh giá so với review `2a935d2`:** nhiều hạng mục đã được cải thiện kể từ review: helper context strict hơn, chat nhận history native, chat có prompt version, citation validator kiểm tra số liệu/scope, structured metadata; provider URL trong `origin/llm` đã là URL thường. Những cải thiện này không xóa được rủi ro streaming, token budget, provenance đường helper legacy, fixture/API acceptance và brief kỹ thuật. Không thể gán kết quả review cũ (143 tests, 35 failures, 9 errors, 8 skipped theo báo cáo 25/11) thành kết quả của ref hiện tại.

## 4. Test baseline

### Lần chạy trong môi trường audit (ref `origin/llm`, `LEARNGUARD_LLM_PROVIDER=none`)

| Nhóm | Kết quả | Phân loại |
|---|---:|---|
| `pytest -q` full suite | Collection bị ngắt: **14 errors**, 0 tests executed; 2 script tests và 12 test modules không import được | **Môi trường/dependency**: thiếu `python-dotenv`, `pandas` và dependency runtime khác; không phải kết luận test code fail. Không có skipped nào được đếm vì collection chưa xong. |
| `tests/test_assistant_api.py`, `tests/test_assistant_llm.py`, `tests/test_advisor.py`, `tests/test_api.py` bằng pytest | **2 collection errors**, 0 test executed trong `assistant_api` và `api`; nguyên nhân `ModuleNotFoundError: dotenv`. | **Môi trường**; không xác định fixture/API pass/fail. |
| `unittest` `test_assistant_llm.py` (có sys.path bootstrap) | **30 passed, 0 failed/errors/skipped** | Unit tests Prompt Engine/guardrails/context; provider giả lập, không dùng API thật. |
| `unittest` `test_advisor.py` với `PYTHONPATH=src` | **5 passed, 0 failed/errors/skipped** | Brief/fallback/adapter mock. |
| `test_assistant_api.py`, `test_api.py` | Chưa chạy được; import API dừng tại thiếu `dotenv` | **Môi trường**, chưa thể phân biệt lỗi fixture với lỗi API. |
| Python AST parse `src/learnguard/*.py` | Pass | Kiểm tra cú pháp tĩnh בלבד, không thay cho lint. |
| `python -m ruff check` / `ruff format --check` | Không chạy được: `ruff` chưa cài trong interpreter hiện có | **Môi trường**. Repo khai báo Ruff trong extra `.[dev]`; CI chạy cả lint và format trước test. |
| PostgreSQL integration | Chưa chạy | Không có môi trường PostgreSQL/dependencies tương ứng trong lần audit. |

Full suite baseline **không xác định được** trong môi trường này. Báo cáo lịch sử 20/11 trên ref cũ ghi 143 tests, 35 failures, 8 errors, 8 skipped; review 25/11 ghi 143/35/9/8 và riêng AI group/API subset, nhưng đó là các lần chạy trước trên commit khác, không dùng làm kết quả của `origin/llm` hiện tại.

### Đánh giá fixture

`db.insert_predictions()` luôn ghi row `feature_snapshots`, nhưng nếu caller bỏ `snapshots`, `features_json` là `{}`. Nhiều API fixture cũ tạo `RiskPrediction` chỉ có `feature_snapshot_id`, `RiskFactor.source_refs=[]` mặc định và gọi `insert_predictions()` không có snapshot map. Trong `origin/llm`, production API từ chối snapshot rỗng; test/development có thể đi qua nhánh relaxed. Điều này tạo khác biệt coverage giữa test và production: test xanh trong mode relaxed không chứng minh đầy đủ provenance production. Không được nới validation để khớp fixture; cần factory fixture hợp lệ lưu đủ 33 feature và evidence `source_refs`.

## 5. Files cần sửa/đánh giá ở các phase tiếp theo

**Ứng viên sửa implementation (chốt phạm vi sau review):**

- `src/learnguard/api.py` — giữ nguyên identity/provenance; xử lý streaming an toàn, metadata prompt, API behavior.
- `src/learnguard/assistant_context.py` — đóng đường context legacy thiếu provenance hoặc tách helper nội bộ; history token budget; các giới hạn/metadata guardrail.
- `src/learnguard/advisor.py` — làm sạch văn bản Brief, adapter timeout/retry policy theo quyết định ML, metadata provider.
- `src/learnguard/contracts.py` — chỉ khi cần thống nhất contract evidence/provenance; không đổi schema nếu chưa có quyết định riêng.
- `tests/test_assistant_api.py`, `tests/test_assistant_llm.py`, `tests/test_advisor.py`, `tests/test_api.py` — fixture đúng schema/provenance, negative tests, multi-turn/guardrail contracts.
- `tests/test_assistant_streaming.py`, `tests/test_assistant_transactions.py` — bắt buộc đánh giá do stream/transaction là rủi ro liên quan trực tiếp.
- `tests/provenance_fixtures.py` (đã có untracked trong checkout `backend`; cần xác định quyền sở hữu/nội dung trước khi đưa vào) hoặc factory fixture tương đương.
- `docs/assistant-llm-contract.md` (đường dẫn `docs/contracts/assistant-llm-contract.md` ở checkout hiện tại), `docs/api-contracts.md` (checkout hiện tại: `docs/contracts/api-contracts.md`), tài liệu task và review — cập nhật sau khi implementation/contract được thống nhất.

**Không nằm trong thay đổi Phase 0:** `src/learnguard/db.py`, migration/Alembic/schema. Audit hiện không đề xuất thay schema để xử lý AI-01–04; tận dụng `feature_snapshots`, `risk_factors` và các trường metadata đang có trước. Nếu ML team xác nhận cần lưu provenance cấp nguồn hoặc prompt version per-message, phải mở quyết định schema/API riêng trước khi triển khai.

## 6. Dependency giữa module

```text
contracts.py (33 features, cutoff, prediction/evidence types)
       ↓
db.py (snapshot + prediction + evidence persistence)
       ↓
api._student_prediction (identity/provenance verification)
       ↓
assistant_context.build_student_assistant_context
       ↓
assistant_context prompt/history → advisor provider adapter
       ↓
assistant_context validator/fallback → api persistence/SSE
```

- AI-01 là prerequisite của AI-02/03/04: history-only correctness không có giá trị nếu context student/evidence sai.
- AI-02 phụ thuộc ownership/history loader của API, prompt history serialization và isolation theo thread/student.
- AI-03 phụ thuộc feature labels, trusted context và provider output; Brief/chat cần prompt version riêng và đồng nhất.
- AI-04 phụ thuộc context hợp lệ (citation scope), output schema/claim semantics, và API streaming delivery boundary.
- Persistence transaction/audit chạy qua `api.py` + `db.py`; không giữ DB transaction trong lúc đợi provider.

## 7. Risk assessment

| Mức | Rủi ro | Tác động |
|---|---|---|
| **P0** | Streaming phát nội dung trước kiểm chứng | Claim sai/PII/unsafe có thể tới client dù cuối lượt báo failed. Phải chọn buffered validate-before-send hoặc chấp thuận rõ semantics khác với yêu cầu guardrail. |
| **P0** | Fixture không tạo provenance đầy đủ; API tests chưa chạy được trong môi trường audit | Không có baseline end-to-end tin cậy; có thể che regression hoặc làm attribution code-vs-fixture sai. |
| **P1** | Context helper legacy cho phép dữ liệu không có snapshot/provenance | Bypass tiềm tàng nếu bị gọi ngoài API chính. |
| **P1** | History chỉ giới hạn 6 messages, không có token/character budget | Prompt quá dài, tăng chi phí/latency hoặc làm giảm độ ưu tiên system/context. |
| **P1** | Brief hiển thị raw feature/model labels | Chất lượng UX tiếng Việt và rò rỉ chi tiết kỹ thuật tới cố vấn. |
| **P1** | Citation checks dựa rule/regex, không xác minh entailment tổng quát | Claim phức tạp có thể nhận citation ID hợp lệ nhưng support yếu. |
| **P1** | Cutoff ngày 27 chỉ được xác minh trên snapshot metadata, không có timestamp từng nguồn tại context | Chưa độc lập chứng minh upstream nguồn TMA/VLE không chứa dữ liệu tương lai. |
| **P2** | Provider retry/backoff và token budget chưa thống nhất | Lỗi tạm thời gây fallback/latency; cần quyết định với ML team và không retry auth/invalid requests. |
| **P2** | Branch/worktree không khớp yêu cầu (`backend` thay vì `llm`) | Kết quả audit có thể bị áp nhầm nếu không dùng đúng ref; thay đổi local sẵn cần được bảo toàn. |

## 8. Checklist triển khai Phase 1–5

### Phase 1 — Baseline fixtures và provenance (AI-01)
- [ ] Tạo factory fixture tạo snapshot đúng student/enrollment, cutoff 27, feature schema, đủ 33 feature.
- [ ] Mỗi evidence phải có feature nằm allowlist, `observed_value` trùng snapshot, `source_refs=[snapshot_id]`, và ID đồng nhất DB/payload.
- [ ] Thêm test âm cho student/module/presentation/prediction/snapshot mismatch, missing/null/zero, evidence mismatch, SHAP metadata thiếu/sai.
- [ ] Xác nhận policy DEV/TEST/PROD thống nhất; không nới kiểm tra production hoặc validation để pass test.
- [ ] Chạy API/brief/chat/transaction tests với provider `none` và mock; kiểm tra no-prediction không gọi provider.

### Phase 2 — Multi-turn isolation and budget (AI-02)
- [ ] Chốt replay policy cho fallback, interrupted, generation_failed, pending.
- [ ] Thêm token/character budget cấu hình được, cắt message cũ nhất; giữ system/context/current query.
- [ ] Test 3 lượt hội thoại end-to-end, câu hỏi hiện tại đúng một lần, đổi thread/student không lẫn dữ liệu.
- [ ] Test history rỗng, dài, delimiter/prompt injection, role/order và message không replay.

### Phase 3 — Prompt and Vietnamese (AI-03)
- [ ] Tách phiên bản và metadata Prompt Chat/Brief; thống nhất nơi trả/lưu prompt version với API/Frontend/ML.
- [ ] Loại model version, raw feature keys, evidence ID khỏi prose Brief; giữ metadata ở field riêng.
- [ ] Test câu hỏi trực tiếp/follow-up, thiếu dữ liệu, không suy diễn SHAP thành nhân quả, khuyến nghị sau ngày 27.
- [ ] ML team review ngôn ngữ, labels, prompt versioning và bộ ví dụ chuẩn.

### Phase 4 — Citation/output guardrails (AI-04)
- [ ] Duy trì kiểm ID + prediction/student scope + numeric consistency + cutoff + risk score/threshold.
- [ ] Chốt mức bảo đảm cho claim không thể kiểm tra entailment tổng quát; không gắn nhãn fully verified cho claim phức tạp.
- [ ] Không phát raw stream trước kiểm chứng nếu yêu cầu là “validate before output”; thiết kế buffered/approved safe semantics và cập nhật SSE contract.
- [ ] Test hallucinated/mismatched citation, 4-vs-40, score altered, unsafe/causal/out-of-cutoff, output fallback và structured citations.

### Phase 5 — Integration, lint, regression and acceptance
- [ ] Chạy lint + format theo cấu hình Ruff của repo.
- [ ] Chạy AI/API/streaming/transaction tests, toàn bộ backend suite và PostgreSQL integration trên môi trường dependency được cài chuẩn.
- [ ] Phân loại mỗi failure: code, fixture, environment, hoặc external integration; giữ nguyên các failure chưa xử lý.
- [ ] Đối chiếu API/Assistant contract, test output và branch diff; ghi CI baseline thực tế trước khi nghiệm thu.

## 9. Đề xuất thứ tự và vấn đề cần xác nhận với ML team

**Thứ tự đề xuất:** Phase 1 (fixture/provenance AI-01) → Phase 2 (multi-turn AI-02) → Phase 3 (prompt Vietnamese AI-03) → Phase 4 (guardrails/citation AI-04, quyết định streaming sớm) → Phase 5 (full integration/lint/PostgreSQL acceptance). Phase 1 phải làm trước để API-level test thực sự đi vào pipeline AI. Trong Phase 4, streaming decision cần chốt trước khi triển khai vì current SSE contract và yêu cầu không phát nội dung chưa validate đang xung đột.

**Cần ML team xác nhận:**

1. Nguồn sở hữu việc chứng minh cutoff 27: pipeline tạo snapshot hay backend cần provenance/timestamp từng nguồn TMA/VLE? Schema hiện tại không giữ timestamp từng nguồn.
2. `explained_class="at_risk"` và `output_space="raw"` là điều kiện bắt buộc cho diễn giải hướng SHAP hay cho phép metadata probability với quy tắc riêng? Bản contract hiện cho phép `probability` ở `SHAPMetadata`, trong khi context direction yêu cầu `raw`.
3. Ngưỡng assurance cho claim–evidence: rule kiểm tra số liệu/topic/direction đủ cho các claim đơn giản nào, và claim nào phải từ chối/fallback hoặc review thủ công?
4. Streaming: chấp nhận buffered response sau validate để bảo toàn guardrail, hay cần UX streaming với trạng thái provisional rõ ràng và quy tắc xử lý nội dung sai?
5. History budget: giới hạn token/ký tự, cách cắt và trạng thái reply nào được replay; có model tokenizer chuẩn không?
6. Prompt versioning: cần lưu per assistant message/audit hay chỉ trả trong response; ai cấp version và quy trình đánh giá prompt?
7. Retry policy/provider SLO: provider mặc định, timeout tổng, retry status (429/503/504), backoff và giới hạn độ trễ demo.

---

**Kết luận baseline:** AI-01–AI-04 có nhiều phần implementation mới trên `origin/llm`, đặc biệt provenance API, native history và output checks; tuy nhiên chưa nên đánh dấu hoàn thành. Các chặn acceptance chính là fixture/API baseline chưa thực thi được trong môi trường hiện có, token budget chưa có, semantics của provenance/SHAP cần chốt, Brief còn kỹ thuật và streaming đang gửi trước validate. Phase 0 dừng tại báo cáo này.
