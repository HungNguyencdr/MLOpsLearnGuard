# Kế hoạch backend cho review AI-01 → AI-04

**Nguồn:** [`docs/tasks/AI-01_02_03_04_REVIEW.md`](../../tasks/AI-01_02_03_04_REVIEW.md) (review nhánh `llm` @ `2a935d2`)
**Người lập:** Công Anh · **Ngày:** 26/11/2026 · **Nhánh làm việc:** `backend` @ `ef782fd`
**Baseline trước khi làm:** [`docs/operations/baseline-2026-11-26.md`](../operations/baseline-2026-11-26.md) (146 passed, 8 skipped; ruff fail 1 lỗi F401)

> Review ghi rõ: logic Context/Prompt/Guardrail và test AI thuộc **Đạt**; thay đổi **truy vấn DB, fixture import và contract API** cần **Công Anh** review; **provenance/cutoff** cần **Hùng** xác nhận; **UI citation** cần **Quý**. Kế hoạch này chỉ nhận phần backend, phần còn lại ghi thành handoff.

---

## 1. Phần việc backend rút ra từ review

| Mã | Phát hiện trong review | Phần thuộc backend | Trạng thái code hiện tại |
| --- | --- | --- | --- |
| **AI01-01** (P0) | Fixture tích hợp không tạo snapshot/evidence đúng contract → 35 failures/8 errors ở review commit | Tạo **fixture factory** ghi `feature_snapshots` đủ 33 feature, cutoff 27, và `RiskFactor.source_refs = [snapshot_id]`; sửa `tests/test_api.py`, `tests/test_assistant_api.py`, `test_assistant_streaming.py`, `test_assistant_transactions.py` dùng factory | **Chưa có**: `tests/test_assistant_api.py:56` tạo `feature_snapshot_id="snap-2065691"` nhưng không insert snapshot; `RiskFactor` không có `source_refs` |
| **AI01-01b** (P0) | Review: "Không dùng cờ môi trường để bỏ kiểm tra provenance" | Bỏ nhánh `strict_snapshot = ENVIRONMENT == "production" and not TESTING` (`api.py:874`); provenance phải được kiểm tra **giống nhau ở mọi môi trường**, test cũng phải qua dữ liệu hợp lệ | **Đang vi phạm**: dev/test chấp nhận snapshot rỗng; đây là lý do 146 test "xanh" dù fixture thiếu provenance |
| **AI02-01** (P0) | `AssistantMultiTurnTests` không có snapshot 33 feature → provider mock không được gọi, `IndexError` | Cùng fixture factory của AI01-01; đảm bảo test multi-turn gọi được provider | Test hiện xanh nhưng chạy trên fixture thiếu provenance (che lỗi) |
| **AI04-03** (P0) | Streaming `yield` token trước khi validate; validator exception bị coi là `passed` | Buffer output đến khi validate xong rồi mới phát, hoặc tắt true-stream cho nội dung có claim; `_stream_validation_status` phải **fail closed** | **Còn nguyên**: `api.py:1388-1396` yield token rồi mới validate; `api.py:1311` `except ... return "passed"` |
| **AI02-02** (P1) | Chỉ cắt 6 message, chưa có budget token/ký tự | Backend đặt **budget ký tự** trong `_chat_history` (cắt từ message cũ nhất, giới hạn từng message); budget token trong Prompt Engine là của Đạt | Chưa có: `ASSISTANT_HISTORY_LIMIT = 6`, không giới hạn độ dài |
| **AI02-03** (P1) | Chưa chốt chính sách replay `pending`/`generation_failed`/`interrupted`/fallback | Backend chốt danh sách `_IGNORED_HISTORY_STATUSES` + test cho từng trạng thái, và không replay nội dung fallback như dữ kiện | Một phần: đã ignore 6 trạng thái (`api.py:56`), chưa có test cho từng trạng thái, chưa rõ fallback |
| **AI03-03** (P1) | Chat chưa lưu `prompt_version` trong message/contract | Thêm cột `prompt_version` vào `assistant_messages` (SQLite DDL + Alembic), truyền từ `assistant_context.ASSISTANT_PROMPT_VERSION` vào lúc lưu, trả trong response | **Chưa có**: bảng `assistant_messages` (`db.py:228`) không có cột này; `audit_events` thì có |
| **AI04-04** (P1) | `citations` chỉ là list ID; thiếu contract evidence đã xác minh và trạng thái `unverified` | Chốt contract response: `citations[]` kèm metadata đã xác minh (feature/observed/SHAP/direction/source_refs) hoặc `verification: "verified" | "unverified"`; đảm bảo stream cũng trả metadata này; cập nhật `docs/contracts/api-contracts.md` + `assistant-llm-contract.md` | Chỉ non-stream có `citation_metadata` (`api.py:1835`); stream không; chưa có trạng thái `unverified` |
| **AI01-02** (P1) | Context Builder còn nhánh chấp nhận prediction thiếu provenance | **Không sửa** `assistant_context.py` (Đạt). Backend chỉ đảm bảo **không truyền** pred_data chưa xác minh vào builder/stream | API đã chỉ dùng kết quả `_student_prediction`; cần test khoá lại |
| **AI03-01** (P0, URL provider) | URL dạng Markdown trong adapter | **Không thuộc backend** (Đạt — `advisor.py`). Backend chỉ chạy mock adapter test | — |
| **AI03-02/03-04/04-01/04-02** | Nội dung brief, prompt version constant, validator claim–evidence, tự gắn citation | **Không thuộc backend** (Đạt). Backend chịu phần persist/response/contract như AI03-03, AI04-04 | — |

---

## 2. Chú ý bắt buộc

1. **Không hạ chuẩn provenance để test xanh.** Đúng ý review: sửa **dữ liệu test**, không dùng `TESTING`/`ENVIRONMENT` để bỏ kiểm tra. Xoá `strict_snapshot` sẽ làm hàng loạt test đỏ — đó là mục tiêu của Phase 1, không phải lý do để giữ cờ.
2. **Fail closed.** Mọi lỗi validator/ImportError thiếu hàm phải là `failed_validation`/fallback, **không bao giờ** `passed`. Đặc biệt `_stream_validation_status`.
3. **Không sửa** `assistant_context.py`, `advisor.py` (Prompt Engine, validator, adapter của Đạt). Nếu cần đổi chữ ký validator để nhận structured context → handoff, backend chỉ chuẩn bị dữ liệu và gọi đúng.
4. **Không đổi response shape đang dùng** mà không báo Quý. Thêm field thì được (additive), đổi tên/xoá field phải cập nhật `docs/contracts/api-contracts.md` và frontend.
5. **DB migration phải chạy được cả SQLite và PostgreSQL.** `db.py` tạo bảng SQLite; `migrations/versions/` cho Postgres. Thêm cột phải có migration mới (ví dụ `0004_assistant_prompt_version.py`) và cập nhật `TABLE_ORDER`/migration test nếu cần.
6. **Audit append-only**: không UPDATE/DELETE `audit_events`; test dùng `event_id` unique.
7. **Fixture 33 feature phải lấy từ `contracts.FEATURES`**, không hardcode danh sách rời — tránh lệch khi schema đổi (hiện `FEATURES = STATIC + VLE + ASSESSMENT`).
8. **`source_refs` phải đúng `[snapshot_id]`**, không phải list rỗng; và `observed_value` trong factor phải khớp `features_json` của snapshot (hàm `_student_prediction` kiểm tra điều này).
9. **Cutoff/nguồn thô**: backend chỉ kiểm tra cutoff=27 và khớp snapshot; việc chứng minh dữ liệu thô không chứa sự kiện sau ngày 27 là của Hùng/pipeline ML — ghi rõ giới hạn, không tự suy diễn.
10. **Không in secret**, không dùng DB dev `learnguard` cho test ghi dữ liệu.
11. **Ruff pin 0.17.2**: `.venv312` không có ruff, dùng `uvx ruff@0.17.2`; CI đang đỏ vì F401 `tests/test_ml.py:12` (sửa ở Phase 5, không phải Phase 0).

---

## 3. Phase và prompt thực thi

### Phase 1 — Fixture provenance & bỏ cờ môi trường (AI01-01, AI01-01b, AI02-01) — 1–2 ngày

**Đây là phase chặn mọi phase khác**: review nói 35 failures/8 errors đều từ fixture; hiện test xanh vì cờ `TESTING` bỏ qua kiểm tra.

**Việc:**
1. Tạo `tests/fixtures/verified_prediction.py` (helper dùng chung):
   - `build_snapshot(...)`: đủ `contracts.FEATURES`, `cutoff_day=27`, `schema_version=FEATURE_SCHEMA_VERSION`, `student_key_json` khớp.
   - `build_risk_factors(...)`: `source_refs=[snapshot_id]`, `observed_value` khớp feature trong snapshot.
   - `seed_verified_prediction(db, ...)`: insert snapshot + prediction + factors, trả `prediction_id`.
2. Sửa fixture trong `tests/test_api.py`, `tests/test_assistant_api.py`, `tests/test_assistant_streaming.py`, `tests/test_assistant_transactions.py` sang helper.
3. Xoá `strict_snapshot` và nhánh `if not has_populated_snapshot and strict_snapshot: continue`; yêu cầu snapshot có dữ liệu + `source_refs` đúng ở **mọi** môi trường. Chỉ giữ nhánh tương thích nếu có lý do chính đáng và ghi rõ trong docstring — mặc định là bỏ.
4. Thêm test âm: snapshot thiếu, `features_json={}`, `source_refs=[]`, `source_refs` trỏ snapshot khác, `observed_value` lệch snapshot → API trả 422/không có prediction **trước** khi gọi LLM.
5. Chạy full suite; sửa test cũ theo contract mới, **không** nới assertion.

**DONE:** `pytest -q` xanh với fixture có provenance; không còn tham chiếu `strict_snapshot`; test multi-turn gọi được provider mock.

```text
Bạn là kỹ sư backend LearnGuard, nhánh `backend`. Thực hiện Phase 1 của kế hoạch backend cho review AI-01/02: sửa fixture provenance và bỏ cờ môi trường.

Bối cảnh:
- `src/learnguard/api.py` hàm `_student_prediction()` (khoảng dòng 839-1015) kiểm tra snapshot/evidence. Hiện có biến `strict_snapshot = app.config.get("ENVIRONMENT") == "production" and not app.config.get("TESTING")` (khoảng dòng 874); khi False, prediction thiếu snapshot vẫn được chấp nhận. Review AI-01 nói rõ: KHÔNG được dùng cờ môi trường để bỏ kiểm tra provenance; phải sửa dữ liệu test.
- Fixture hiện tại (ví dụ `tests/test_assistant_api.py:56`) tạo `feature_snapshot_id="snap-2065691"` nhưng không insert bảng `feature_snapshots`; `RiskFactor` không có `source_refs`.
- `contracts.FEATURES` là danh sách 33 feature; `db.insert_predictions(db, [prediction], manifest, run_id, key, request_id)` nhận tham số snapshot map (đọc `src/learnguard/db.py` khoảng dòng 500-570 để dùng đúng).

Việc cần làm:
1. Tạo helper dùng chung `tests/fixtures/verified_prediction.py`:
   - build features dict đủ `contracts.FEATURES` với giá trị hợp lý;
   - build snapshot row (snapshot_id, student_key_json, cutoff_day=27, schema_version=FEATURE_SCHEMA_VERSION, features_json, dataset_version);
   - build RiskFactor cho từng evidence với `source_refs=[snapshot_id]` và `observed_value` = giá trị trong features;
   - hàm `seed_verified_prediction(...)` insert đủ snapshot + prediction + factors và trả prediction_id.
2. Chuyển fixture trong `tests/test_api.py`, `tests/test_assistant_api.py`, `tests/test_assistant_streaming.py`, `tests/test_assistant_transactions.py` sang helper này. Không hardcode danh sách feature.
3. Xoá `strict_snapshot` và nhánh bỏ qua khi snapshot rỗng trong `_student_prediction`. Yêu cầu snapshot có dữ liệu và `source_refs == [snapshot_id]` ở mọi môi trường. Không thêm cờ mới để né test.
4. Thêm test âm (unittest): prediction không có snapshot; snapshot `features_json={}`; factor `source_refs=[]`; `source_refs` trỏ snapshot khác; `observed_value` lệch snapshot → API không trả prediction/trả 422 và KHÔNG gọi provider (dùng mock đếm call = 0).
5. Chạy `.venv312/bin/python -m pytest -q`; sửa test cũ theo contract mới. Không nới assertion, không skip.

Ràng buộc: không sửa `assistant_context.py`/`advisor.py`; không in secret; không xoá dữ liệu DB thật.
Báo cáo: file thêm/sửa, số test trước/sau, các test âm mới, kết quả pytest.
```

---

### Phase 2 — Streaming fail-closed (AI04-03) — 1 ngày

**Việc:**
1. Chọn hướng: (a) buffer toàn bộ output, validate, rồi stream các chunk đã duyệt; hoặc (b) với nội dung có claim, trả non-streaming. Ưu tiên (a) nếu giữ được UX; nếu không, tắt true-stream và ghi rõ trong contract.
2. `_stream_validation_status`: mọi exception/thiếu hàm → `failed_validation` (fail closed), không `passed`.
3. Nếu validate fail: không phát nội dung cho client; phát event `error`/`replaced` với nội dung fallback đã duyệt; persist `failed_validation`.
4. Test: provider mock phát token vi phạm → client không nhận token đó; validator ném exception → không có `passed`; client ngắt (`GeneratorExit`) → message không kẹt `pending`.
5. Cập nhật `docs/contracts/assistant-llm-contract.md` mục streaming cho khớp hành vi.

**DONE:** không có đường nào để nội dung chưa validate tới client; test streaming xanh.

```text
Bạn là kỹ sư backend LearnGuard, nhánh `backend`. Thực hiện AI04-03: streaming phải fail closed.

Bối cảnh: `_stream_assistant_response()` trong `src/learnguard/api.py` (khoảng 1318-1490) hiện `yield _sse("token", ...)` cho từng chunk TRƯỚC khi gọi `_stream_validation_status(context, raw_text)` (khoảng dòng 1388-1396). `_stream_validation_status` (khoảng 1297-1315) trả "passed" khi validator ném ImportError/AttributeError/KeyError/TypeError/ValueError.

Việc cần làm:
1. Đổi luồng: gom output (hoặc buffer theo ngưỡng) → validate → chỉ phát token khi đã được duyệt. Nếu không giữ được true streaming an toàn, trả non-streaming cho lượt có claim và ghi rõ trong contract; KHÔNG phát nội dung chưa duyệt.
2. `_stream_validation_status`: mọi exception, thiếu hàm, context None không hợp lệ → trả "failed_validation" (fail closed). Không nuốt lỗi thành "passed".
3. Khi validation fail: không gửi nội dung vi phạm cho client; gửi event lỗi/fallback đã duyệt, persist `validation_status="failed_validation"`, vẫn ghi audit như hiện tại.
4. Giữ xử lý `GeneratorExit`: client ngắt giữa stream thì message không được kẹt `pending`, không để transaction mở.
5. Thêm test trong `tests/test_assistant_streaming.py`: (a) mock phát token vi phạm → client không nhận token đó; (b) validator raise exception → status không phải "passed"; (c) ngắt giữa stream → DB không có message pending vĩnh viễn.
6. Cập nhật `docs/contracts/assistant-llm-contract.md` mục streaming.

Ràng buộc: không sửa `assistant_context.py`/`advisor.py` (validator của Đạt) — chỉ gọi và xử lý kết quả; không đổi shape SSE hiện có ngoài việc thêm field.
Kiểm chứng: `.venv312/bin/python -m pytest tests/test_assistant_streaming.py -q` và toàn bộ suite.
```

---

### Phase 3 — History budget & replay policy (AI02-02, AI02-03) — 1 ngày

**Việc:**
1. Thêm `ASSISTANT_HISTORY_MAX_CHARS` (ví dụ 4.000 ký tự tổng, 1.000/message — chốt theo context window thực tế) trong `_chat_history`: cắt từ message cũ nhất, cắt bớt từng message quá dài, luôn giữ cặp hỏi–đáp gần nhất.
2. Chốt `_IGNORED_HISTORY_STATUSES`: thêm trạng thái fallback/`generation_failed`/`interrupted` nếu chưa; không replay nội dung fallback như dữ kiện.
3. Test: 6 message rất dài → prompt không vượt budget; message pending/failed/interrupted không vào history; injection trong history không làm đổi system prompt (chỉ là dữ liệu).
4. Handoff Đạt: chuyển `chat_history` vào `execute_assistant_turn` (Prompt Engine) — backend chỉ chuẩn bị list đúng.

**DONE:** có hằng budget + test; history gửi đi ≤ budget và chỉ chứa message hợp lệ.

```text
Bạn là kỹ sư backend LearnGuard, nhánh `backend`. Thực hiện AI02-02/AI02-03 phần backend: budget và chính sách replay lịch sử hội thoại.

Bối cảnh: `_chat_history()` trong `src/learnguard/api.py` (khoảng 1119-1140) lấy tối đa `ASSISTANT_HISTORY_LIMIT = 6` message, bỏ các status trong `_IGNORED_HISTORY_STATUSES` (pending, generation_failed, no_prediction, ambiguous_student, student_id_mismatch, interrupted). Chưa giới hạn độ dài.

Việc cần làm:
1. Thêm hằng budget ký tự (tên rõ ràng, ví dụ `ASSISTANT_HISTORY_MAX_CHARS` và `ASSISTANT_HISTORY_MESSAGE_MAX_CHARS`) với giá trị hợp lý cho context window; ghi comment giải thích.
2. Trong `_chat_history`: cắt từ message cũ nhất khi vượt budget; cắt bớt từng message quá dài; luôn giữ lượt hỏi–đáp gần nhất nếu có thể.
3. Rà `_IGNORED_HISTORY_STATUSES`: bổ sung trạng thái fallback (ví dụ `passed_fallback`) nếu việc replay nội dung fallback như dữ kiện là sai; ghi rõ lý do trong comment.
4. Test (unittest, trong `tests/test_assistant_api.py`): (a) 6 message dài → tổng ký tự gửi provider ≤ budget; (b) từng status bị ignore không xuất hiện trong prompt; (c) nội dung history chứa câu injection không làm thay đổi system prompt (kiểm tra prompt gửi provider).
5. KHÔNG sửa `assistant_context.py`; nếu Prompt Engine chưa nhận `chat_history`, ghi rõ handoff cho Đạt thay vì tự sửa.

Kiểm chứng: `.venv312/bin/python -m pytest tests/test_assistant_api.py -q`.
```

---

### Phase 4 — `prompt_version` & contract citation/evidence (AI03-03, AI04-04 phần backend) — 1–2 ngày

**Việc:**
1. Thêm cột `prompt_version TEXT` vào `assistant_messages`:
   - SQLite: `db.py` DDL + migration nhẹ trong `init_db` (kiểm tra cột như `dataset_version` đã làm).
   - Postgres: migration Alembic mới, ví dụ `0004_assistant_prompt_version.py` (upgrade/downgrade).
   - `insert_assistant_message(..., prompt_version=None)`; API lấy từ `assistant_context.ASSISTANT_PROMPT_VERSION` (không hardcode).
2. Response message (non-stream + stream metadata) trả `prompt_version`.
3. Contract citation: thêm `verification: "verified" | "unverified"` và metadata đã xác minh (feature, observed_value, shap, direction, source_refs) vào `citations`/`citation_metadata`; stream cũng trả metadata event cuối.
4. Cập nhật `docs/contracts/api-contracts.md` và `docs/contracts/assistant-llm-contract.md`; báo Quý vì frontend đọc citations.
5. Test: message lưu và đọc lại có `prompt_version`; migration chạy upgrade→downgrade→upgrade trên Postgres test.

**DONE:** cột + migration chạy được 2 chiều; response có `prompt_version`; contract khớp code; frontend không vỡ (field additive).

```text
Bạn là kỹ sư backend LearnGuard, nhánh `backend`. Thực hiện phần backend của AI03-03 và AI04-04.

Bối cảnh:
- Bảng `assistant_messages` (SQLite DDL trong `src/learnguard/db.py` khoảng 228-234) chưa có `prompt_version`; `insert_assistant_message` khoảng 901-945.
- `assistant_context.ASSISTANT_PROMPT_VERSION` đã tồn tại (không sửa file này).
- Postgres migrations ở `migrations/versions/`; bảng `audit_events` đã có `prompt_version`.
- Non-stream đã trả `citation_metadata` (api.py khoảng 1830-1845); stream chưa.

Việc cần làm:
1. Thêm cột `prompt_version TEXT` vào `assistant_messages`: cập nhật DDL SQLite, thêm đoạn ALTER TABLE an toàn trong `init_db` (theo mẫu cột `dataset_version` của `feature_snapshots`), và tạo migration Alembic mới `0004_assistant_prompt_version.py` có upgrade + downgrade.
2. Mở rộng `insert_assistant_message(prompt_version=None)` và ghi giá trị lấy từ `assistant_context.ASSISTANT_PROMPT_VERSION` tại các nơi lưu message assistant (non-stream và stream). Không hardcode chuỗi version.
3. Trả `prompt_version` trong JSON message (non-stream) và trong event metadata cuối của SSE.
4. Citation contract: thêm trường `verification` ("verified"/"unverified") và metadata đã xác minh cho từng citation (feature, observed_value, shap_value, direction, source_refs) nếu có; nếu không xác minh được thì đánh dấu "unverified", KHÔNG tự gắn citation. Với stream, gửi metadata này ở event kết thúc.
5. Cập nhật `docs/contracts/api-contracts.md` và `docs/contracts/assistant-llm-contract.md`; ghi rõ field mới là additive cho frontend.
6. Test: (a) lưu/đọc message có prompt_version; (b) `alembic upgrade head` rồi `downgrade -1` rồi `upgrade head` trên Postgres test không lỗi; (c) response chứa field mới; (d) citation không xác minh được → "unverified".

Ràng buộc: không sửa `assistant_context.py`/`advisor.py`; không đổi/xoá field cũ; không in secret.
Kiểm chứng: `.venv312/bin/python -m pytest -q` + chạy migration trên Postgres test riêng.
```

---

### Phase 5 — Đóng cổng CI & bàn giao — 0,5–1 ngày

**Việc:**
1. Sửa F401 `tests/test_ml.py:12` (unused `learnguard.ml_service`) — lỗi có sẵn làm CI đỏ.
2. Chạy `ruff check`, `ruff format --check`, `unittest` đầy đủ, `run_ci_tests.py` với Postgres test riêng.
3. Ghi bằng chứng vào `docs/operations/progress.md`; cập nhật bảng trạng thái AI trong review hoặc tạo `docs/tasks/AI_REVIEW_BACKEND_STATUS.md`.
4. Handoff rõ cho Đạt (validator structured context, URL adapter, prompt version constant) và Quý (citation UI), Hùng (cutoff/nguồn thô).

**DONE:** CI xanh 0 skip; tài liệu trạng thái + handoff đã ghi.

```text
Bạn là kỹ sư backend/DevOps LearnGuard. Thực hiện Phase 5: đóng cổng CI và ghi bàn giao cho review AI-01→04.

Bối cảnh baseline: `uvx ruff@0.17.2 check` fail 1 lỗi F401 tại `tests/test_ml.py:12` (`from learnguard import ml_service` không dùng); format sạch; pytest 146 passed/8 skipped (skip do thiếu LEARNGUARD_TEST_POSTGRES_URL).

Việc cần làm:
1. Xoá import thừa trong `tests/test_ml.py` (chỉ dòng import, không đổi test).
2. Chạy đúng chuỗi CI bằng `.venv312`: ruff check, ruff format --check, dựng Postgres test tạm ở cổng riêng, set LEARNGUARD_TEST_POSTGRES_URL, chạy `python -m unittest tests.test_postgres_oulad tests.test_audit_postgres -v`, rồi `python scripts/run_ci_tests.py`; yêu cầu 0 skip.
3. Ghi kết quả thật vào `docs/operations/progress.md` (ngày, lệnh, số test, các mục AI-01→04 phần backend đã đóng/chưa).
4. Tạo mục handoff rõ ràng: Đạt (validator structured context, URL adapter, prompt version), Quý (citation UI + field mới), Hùng (chứng minh cutoff nguồn thô).
5. Không tự push/merge; nêu lệnh push và chờ xác nhận.

Ràng buộc: không skip test, không nới assertion, không sửa file của Đạt.
```

---

## 4. Thứ tự & phụ thuộc

```text
Phase 1 (fixture + bỏ cờ)  ──► mở khoá mọi test AI
        │
        ├──► Phase 2 (streaming fail-closed)
        ├──► Phase 3 (history budget/replay)
        └──► Phase 4 (prompt_version + contract)
                        │
                        └──► Phase 5 (CI + handoff)
```

- **Phase 1 là bắt buộc trước**: nếu không sửa fixture, mọi test mới của Phase 2–4 sẽ lại chạy trên dữ liệu thiếu provenance và không chứng minh được gì.
- Phase 2 phụ thuộc chữ ký validator của Đạt; nếu Đạt chưa đổi, backend vẫn buffer + fail closed được.
- Phase 4 cần Quý xác nhận field mới trước khi merge.

## 5. Rủi ro

| Rủi ro | Dấu hiệu | Xử lý |
| --- | --- | --- |
| Bỏ `strict_snapshot` làm đỏ hàng loạt test | 30+ failures sau khi xoá | Đúng dự kiến — sửa fixture, không khôi phục cờ |
| Fixture 33 feature lệch schema | test báo thiếu/thừa feature | Lấy từ `contracts.FEATURES`, không hardcode |
| Buffer streaming làm UX chậm | First token trễ | Buffer theo ngưỡng hoặc fallback non-streaming có thông báo |
| Migration Postgres lỗi trên DB có dữ liệu | `alembic upgrade` fail | Test upgrade/downgrade trên DB test; cột nullable |
| Đổi citation shape làm vỡ frontend | Quý báo lỗi type | Chỉ thêm field, không đổi field cũ; cập nhật contract trước |
| Lấn sang Prompt Engine | diff chạm `assistant_context.py`/`advisor.py` | Tách handoff, không tự sửa |
