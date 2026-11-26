# LearnGuard Backend — Phase 4 Integration & Acceptance Review

**Ngày:** 26/11/2026 (Asia/Bangkok)  
**Phạm vi:** tích hợp AI-01, AI-03, AI-04; không triển khai AI-02  
**Kết quả tổng quát:** targeted regression pass; full pytest pass với PostgreSQL skips; PostgreSQL integration và CI zero-skip gate bị blocked do thiếu test service/configuration.

## 1. Executive Summary

Kiểm tra trên HEAD hiện tại `b8d4afb` xác nhận các thay đổi Phase 1–3 đã được commit trên
branch `backend`. Targeted cross-phase suite pass với **128 tests, 58 subtests**. Toàn bộ
backend pytest suite pass với **167 tests, 8 skipped, 61 subtests**; toàn bộ 8 skip đều là
PostgreSQL integration cần `LEARNGUARD_TEST_POSTGRES_URL`. Repo CI runner chạy 174 unittest,
không có lỗi test nhưng trả exit 1 vì được thiết kế để fail khi có skip.

Integration review phát hiện hai lỗi có thể tái hiện và đã sửa kèm regression tests:

1. Frontend hook ném lỗi khi nhận SSE `error`, nên bỏ qua safe fallback token theo contract mới
   và chạy mock analysis. Hook giờ tiếp tục đọc event, hiển thị fallback từ backend và giữ trạng
   thái validation; lỗi mạng không còn được thay bằng mock analysis.
2. Advisor Brief tạo summary chứa `model_version` và observation chứa raw feature key. Summary
   giờ không công khai model version; observation dùng nhãn tiếng Việt đã có trong Context Builder.

Không thay đổi schema/database migrations. Không gọi provider thật, không dùng database production,
không checkout branch và không commit/push. Vì không có PostgreSQL test endpoint và Docker daemon
không truy cập được, PostgreSQL persistence/migrations chưa được kiểm chứng trên server thật;
không thể đánh giá toàn hệ thống là production-ready.

## 2. Workspace / branch / commit

### Trạng thái lúc bắt đầu Phase 4

```text
pwd: /home/cank/Desktop/MLOpsLearnGuard
branch: backend
HEAD: b8d4afb309704fd1e03e7fcb15a7bd0169df8284
upstream: origin/backend
ahead: 3 commits
git status --short: clean
git diff --stat: empty
git diff --cached --stat: empty
untracked files: none
```

`git log -5 --oneline --decorate`:

```text
b8d4afb (HEAD -> backend) feat: Implement AssistantClaim model and enhance validation for claims and evidence
8bc4089 feat(audit): add Phase 0 and Phase 1 audit reports for AI-01 to AI-04 implementation
ef782fd Refactor assessment score feature from assess_avg_score to assess_cma_avg_score...
8efc244 (origin/backend) Merge branch 'main' into backend
db14a57 ci: update backend test suite to enforce zero skipped tests and add run_ci_tests script
```

Không có thay đổi Phase 1–3 còn local khi bắt đầu; chúng nằm trong commit `b8d4afb`. Các
working changes cuối Phase 4 được liệt kê ở mục 13, chưa staged.

## 3. Stage 1 — Đối chiếu báo cáo với code thực tế

| Area | Expected state theo Phase 1–3 | Actual state trên `b8d4afb` | Result |
|---|---|---|---|
| Workspace | branch `backend`, giữ thay đổi hiện có | đúng branch; working tree ban đầu sạch; ahead 3 | **PASS** |
| AI-01 Context Builder | đúng snapshot 33 features, enrollment, cutoff, schema, evidence | `build_student_assistant_context` kiểm các invariant này; output evidence kèm student/module/presentation/prediction/snapshot/source refs | **PASS** cho snapshot identity/provenance |
| AI-01 API lookup | không fallback prediction khác; invalid provenance trước provider | `_student_prediction` lọc exact enrollment/prediction/snapshot và evidence đã persist; targeted negative tests có assertion provider không được gọi | **PASS** |
| AI-01 thời gian nguồn | cutoff 27 không tự chứng minh raw TMA/VLE | snapshot schema không có timestamp/window theo từng record; limitation vẫn được gắn vào context | **PARTIAL** |
| AI-03 provider | auth/request/timeout/response/stream cleanup có mock coverage | adapters OpenAI, Gemini, Claude, OpenAI-compatible; mock tests nằm trong suite | **PASS** cho request contract; live smoke **BLOCKED/not run** |
| AI-03 prompt/audit | Chat và Brief prompt version lưu vào metadata | `CHAT_PROMPT_VERSION` và `ADVISOR_BRIEF_PROMPT_VERSION`; Chat audit dùng cột hiện có | **PASS** |
| AI-04 citation | scope, source, numeric và output checks | validator kiểm ID, enrollment, prediction, snapshot, source refs, feature topic/value, cutoff và một số unsafe patterns | **PARTIAL** về entailment tự nhiên; kiểm tra cơ học pass |
| AI-04 streaming | không gửi text trước validation/persistence | backend buffer–validate–persist–send; frontend giờ tiếp tục fallback event an toàn | **PASS** trên backend/frontend tests |
| Advisor Brief display | không đưa raw feature/model labels vào phần hiển thị | phát hiện `observation_for` lộ feature key và `summary_for` lộ model version; đã sửa | **PASS** sau fix/regression |
| Schema | không đổi nếu không cần | Phase 1–4 không sửa `db.py` schema hoặc migration; Phase 4 chỉ sửa adapter output/UI consumer | **PASS** |

Report Phase 1 ghi HEAD trước đó là `ef782fd`; Phase 2/3 ghi `8bc4089`. Workspace hiện có
commit kế tiếp `b8d4afb` gộp implementation Phase 2/3 và báo cáo, nên các commit IDs trong
report cũ không còn là HEAD. Các mô tả chính được đối chiếu trực tiếp với code/tests hiện tại.

## 4. Stage 2 — Test environment và discovery

- Backend interpreter dùng để test: `.venv312/bin/python`, **Python 3.12.16**; `.venv/bin/python`
  là **Python 3.14.4**. Lệnh `python` không có trên PATH trong shell này.
- `.venv312` có pytest **9.2.0** và các dependency dự án đang dùng: Flask 3.1.3, requests 2.34.2,
  SQLAlchemy 2.1.9, Alembic 1.20.1, psycopg 3.3.9, pandas 2.3.3, NumPy 2.2.6,
  scikit-learn 1.6.1, LightGBM 4.7.0, XGBoost 3.4.1, SHAP 0.49.1. `pip` module không có trong
  `.venv312`; không cài/nâng cấp dependency.
- Ruff **0.17.2** từ `.venv/bin/python -m ruff`.
- Frontend: Node **v24.22.3**, npm **11.19.1**, node_modules có sẵn.
- Docker **29.10.0** và Docker Compose **v5.6.0** có CLI, nhưng `docker ps` bị từ chối quyền truy
  cập Docker Desktop socket. Không chạy `docker compose up`: `compose.yaml` dùng named persistent
  volume `postgres`, không phải service disposable dành riêng cho integration test.
- `LEARNGUARD_TEST_POSTGRES_URL`, `CI`, `GITHUB_ACTIONS` đều chưa được cấu hình.
- `pytest --collect-only` trước khi thêm regression Advisor Brief thu nhận 174 tests. Pytest suite
  gồm `tests/test_*.py` và `scripts/e2e_test.py`; CI wrapper `scripts/run_ci_tests.py` dùng unittest
  discovery. Test PostgreSQL thực là `test_audit_postgres.py` và `test_postgres_oulad.py`;
  `test_postgres_compat.py` là unit tests cho SQL translation. API/assistant tests dùng DB tạm
  SQLite, không đại diện cho PostgreSQL integration.

## 5. Stage 3 — Cross-phase regression matrix

| Flow | Kiểm tra và bằng chứng | Result |
|---|---|---|
| A — Valid prediction | API → exact prediction/snapshot → context → mocked provider → validator → persistence/audit; `test_api`, `test_assistant_api`, `test_assistant_llm`, `test_assistant_transactions` | **PASS** |
| B — Invalid provenance | sai/thiếu snapshot, enrollment, feature, evidence bị từ chối; Chat/Brief provider không được gọi; invalid Brief không tạo `brief.created` | **PASS** |
| C — Invalid LLM output | fake/unrelated citation, thiếu citation cho factual claim, 4→40, sai score/cutoff, unsafe output → fallback; không auto-citation model | **PASS** |
| D — Provider failure | timeout/HTTP/malformed response mock cho provider; lỗi không retry ngoài ý muốn; Chat fallback, Brief status phân loại; không có live calls | **PASS** qua mocks; live provider **BLOCKED/not run** |
| E — Streaming | valid output, invalid output, validator exception, provider exception, disconnect trước/sau validation; persistence status được kiểm; frontend test xác nhận fallback token được đọc | **PASS** targeted |
| F — Advisor Brief | structured OpenAI response validation, prompt version, exact evidence refs, support options, fallback; regression mới chặn raw feature key/model hash | **PASS** targeted |

Targeted cross-phase command chạy trên HEAD sau fix:

```text
LEARNGUARD_LLM_PROVIDER=none .venv312/bin/python -m pytest -q \
  tests/test_provider_adapters.py tests/test_api.py tests/test_assistant_api.py \
  tests/test_assistant_llm.py tests/test_assistant_streaming.py \
  tests/test_assistant_transactions.py tests/test_advisor.py
128 passed, 58 subtests passed
```

## 6. Stage 4 — API / SSE / frontend compatibility

- Non-stream Chat JSON response schema không thay đổi. HTTP errors cho request validation và các
  response hiện có được giữ nguyên.
- SSE event names không đổi: `metadata`, `token`, `error`, `citations`, `done`. `metadata.model`
  đã bị loại để tránh lộ cấu hình model. `token.delta` vẫn giữ kiểu string, nhưng backend phát
  một delta đã validate/persist thay vì nhiều token tăng dần.
- Đối chiếu code frontend cho thấy `src/web/src/hooks/useAssistantChat.ts` **đã đọc**
  `parsed.model` để phân loại `generation_method` (không đúng với nhận định trước đó trong report
  Phase 3). Trường này không cần thiết cho nội dung response; hook hiện lấy `generation_method` từ
  `done`, ghi nhận `validation_status`, và không tham chiếu `metadata.model`.
- Hook trước fix throw trên mọi SSE `error`, dừng đọc trước token fallback và gọi
  `simulateMockStream`; lỗi mạng cũng được thay bằng một mock analysis. Hai đường đó có thể khiến
  nội dung mock bị hiển thị như phản hồi server. Hook nay giữ SSE reader hoạt động sau error để
  đọc fallback an toàn; lỗi mạng hiển thị trạng thái lỗi thay vì giả lập câu trả lời.
- Local web unit test đã được chuyển sang mock một server SSE thực tế, không dựa vào implicit
  network-failure→mock behavior. Không cần frontend thay schema hay tên event.
- Frontend compatibility được test bằng toàn bộ unit suite; Playwright browser E2E chưa chạy.

## 7. Stage 5 — Full suite, lint và database integration

### Backend full pytest

```text
LEARNGUARD_LLM_PROVIDER=none .venv312/bin/python -m pytest -q -rs
167 passed, 8 skipped, 61 subtests passed in 9.66s
```

Không có test failure. Tất cả 8 skips đều do không có `LEARNGUARD_TEST_POSTGRES_URL`:

- 7 tests trong `tests/test_audit_postgres.py`.
- 1 test trong `tests/test_postgres_oulad.py`.

### CI runner

```text
LEARNGUARD_LLM_PROVIDER=none .venv312/bin/python scripts/run_ci_tests.py
Ran 174 tests; OK (skipped=8); exit 1
```

Runner trả exit 1 vì quy định repo bắt buộc zero skipped, không phải vì test assertion lỗi.
PostgreSQL integration **BLOCKED**: URL không có và Docker daemon socket trả permission denied.
Không thay bằng SQLite để tuyên bố PostgreSQL pass.

### Lint / format

- Ruff trên file Python thay đổi/liên quan: **pass**.
- `ruff format --check src/learnguard tests scripts`: **40 files already formatted**.
- `git diff --check`: **pass**.
- Lint toàn `src/learnguard tests scripts` có đúng một lỗi ngoài phạm vi: `F401` import
  `learnguard.ml_service` không dùng ở `tests/test_ml.py:12`. Không sửa file ML này.
- Frontend `npm run test:unit`: **7 files, 46 tests passed**.
- Frontend `npm run typecheck`: **pass**.
- Frontend `npm run lint`: **pass**.
- Vite in warning về config loader/plugin; commands hoàn tất exit 0. `Failed to create stream fd`
  xuất hiện ở đầu một số npm runs nhưng không ngăn test/typecheck/lint chạy thành công.

### PostgreSQL/schema

- Không thay schema hoặc migration trong Phase 4; `git diff -- src/learnguard/db.py migrations`
  rỗng.
- Unit tests PostgreSQL SQL translation pass trong full suite.
- Migration execution, append-only audit trigger/role behavior và OULAD Postgres import/readback
  chưa chạy trên PostgreSQL thật: **BLOCKED** do test URL/service không khả dụng.

## 8. Stage 6 — Lỗi tích hợp và fixes

1. **Advisor Brief raw internals:** regression test ban đầu fail rõ ràng với summary chứa hash
   `0123456789abcdef0123456789abcdef` và observation `vle_total_clicks = 12`. Sửa `summary_for`
   bỏ tên/version mô hình khỏi prose; `observation_for` dùng `humanize_feature_name`. Test fallback
   xác nhận không còn model hash/raw feature key và có nhãn tiếng Việt. Không thay API shape.
2. **Frontend SSE error handling:** hook đọc `metadata.model` và throw trên SSE `error`; theo
   backend event order mới, fallback token bị bỏ qua và mock response được dùng. Sửa hook để nhận
   `validation_status`, giữ reader tiếp tục sau event lỗi, không dùng mock cho lỗi mạng. Regression
   tests xác nhận fallback backend hiển thị và không có student analysis giả.

Mỗi fix có regression test; backend/frontend tests đều pass sau sửa.

## 9. Stage 7 — Acceptance matrix

| Acceptance | Status | Bằng chứng / giới hạn |
|---|---|---|
| AI-01 exact snapshot identity/metadata | **PASS** | Context/API targeted tests và full suite |
| AI-01 đúng 33 features | **PASS** | Context builder kiểm exact set; positive/negative tests |
| AI-01 evidence/source refs | **PASS** | Scope/snapshot/value checks và API isolation tests |
| AI-01 invalid provenance trước provider | **PASS** | Provider-not-called tests |
| AI-01 SHAP metadata | **PASS** | Invalid metadata không suy hướng; tests |
| AI-01 raw TMA/VLE thời gian nguồn | **PARTIAL** | Upstream per-source timestamps/windows chưa có |
| AI-03 provider auth/request formats | **PASS** | Mock tests cho 4 provider |
| AI-03 timeout/error/malformed/stream cleanup | **PASS** | Mock tests và full suite |
| AI-03 prompt version audit | **PASS** | Chat + Advisor Brief audit/version tests |
| AI-03 live provider smoke | **BLOCKED/not run** | Không dùng key/cấu hình provider thật |
| AI-03 PostgreSQL/deployment config | **BLOCKED** | Không có test DB service/URL; deployment secrets chưa kiểm tra |
| AI-03 retry/backoff | **PARTIAL** | Chưa triển khai policy; request lỗi không tự retry ngoài fallback hợp đồng |
| AI-04 citation scope/value | **PASS** cơ học | ID/enrollment/prediction/snapshot/source/feature và values có test |
| AI-04 full semantic entailment | **PARTIAL** | Rule/topic-based verifier không chứng minh hết paraphrase/suy luận tự nhiên |
| AI-04 numeric/score/cutoff | **PASS** trong luật hiện có | Numeric/risk/threshold/cutoff cases pass; chưa đủ temporal source timestamps |
| AI-04 prompt/output guardrails | **PASS** cho patterns có test | Fake citation, injection phrases, raw key/hash, unsafe/cause/intervention patterns |
| AI-04 validate before SSE send | **PASS** | Buffer, validate, persist trước token; invalid/exception tests |
| AI-04 persistence status | **PASS** targeted | `failed_validation`, `generation_failed`, `interrupted` và successful status được kiểm |
| Cross-phase regression | **PASS** | 128 passed, 58 subtests |
| Backend full suite | **PASS with skips** | 167 passed, 8 PostgreSQL tests skipped |
| CI zero-skip gate | **BLOCKED** | `run_ci_tests.py` exit 1 vì 8 PostgreSQL tests skipped |
| PostgreSQL integration/migrations | **BLOCKED** | URL absent; Docker socket permission denied |
| Frontend SSE compatibility | **PASS** unit coverage | 46 tests; typecheck/lint pass; Playwright chưa chạy |
| Ruff changed-file checks/format | **PASS** | Changed Python checks pass; format 40 files |
| Ruff whole backend tree | **PARTIAL** | Một F401 hiện có ở `tests/test_ml.py:12`, ngoài phạm vi |

## 10. Remaining limitations and risks

- Backend không thể chứng minh đầy đủ natural-language entailment chỉ từ citation tags; các
  paraphrase/chủ đề chưa có rule có thể cần fallback. Representation `AssistantClaim` là nội bộ,
  không mở schema claim JSON ra API.
- Persisted feature snapshot chưa có observation windows cho từng nguồn TMA/VLE; cutoff 27 không
  tự chứng minh temporal validity của raw input. Cần ML pipeline contract và metadata theo nguồn.
- PostgreSQL migrations, append-only audit enforcement và OULAD import chưa được chạy trong môi
  trường PostgreSQL disposable.
- Chưa kiểm tra live Gemini/OpenAI/Claude/OpenAI-compatible endpoints hoặc deployment secret
  configuration.
- SSE không còn incremental. External clients phụ thuộc `metadata.model` hoặc timing token phải
  điều chỉnh; repository hook đã tương thích.
- Toàn repo Ruff vẫn bị một F401 ở `tests/test_ml.py:12`; không liên quan AI-01/03/04.

## 11. Files changed in Phase 4

- `src/learnguard/advisor.py` — loại model version khỏi Brief summary; dùng humanized feature label.
- `tests/test_advisor.py` — regression không lộ model hash/raw feature key.
- `src/web/src/hooks/useAssistantChat.ts` — xử lý SSE error/fallback/status và network failure an toàn.
- `src/web/src/__tests__/assistant-chat-stream.test.tsx` — regression SSE validation fallback và network failure.
- `src/web/src/__tests__/assistant.test.tsx` — AssistantPage test dùng mock server SSE thay vì implicit fallback mock.
- `docs/planning/tasks/backend-phase-4-integration-review.md` — báo cáo này.

Không sửa `src/learnguard/db.py`, migration, ML modules, `tests/test_ml.py` hoặc API response JSON
schema. Không thay đổi AI-02.

## 12. Git diff summary

Trước khi tạo báo cáo, tracked code diff là **4 files changed, 62 insertions, 28 deletions**;
thêm một frontend hook regression test mới chưa tracked (tệp được liệt kê riêng ở mục 11).
`git diff --cached --stat` rỗng. Không commit/push.

## 13. Recommended next steps

1. Cấp một PostgreSQL disposable test URL/service cho CI/local rồi chạy lại `scripts/run_ci_tests.py`
   để đáp ứng zero-skip gate, migration test, audit immutability tests và OULAD import/readback.
2. Chạy provider smoke test chỉ trong môi trường được duyệt, dùng secrets được quản lý và không
   log request headers.
3. Phối hợp ML pipeline bổ sung per-source `observation_day_max`, source/window/aggregation và
   enrollment linkage vào provenance contract.
4. Nếu cần xác minh entailment rộng hơn, thiết kế structured claim output/versioned response trong
   phase riêng; hiện tại không đổi response schema.
5. Review và merge Phase 4 changes; không bắt đầu AI-02 cho tới khi có chỉ đạo riêng.

## Kết luận

AI-01 đạt **PASS** cho identity/provenance của snapshot; temporal provenance raw còn **PARTIAL**.
AI-03 đạt **PASS** cho mocked adapter/prompt behavior; live provider và PostgreSQL deployment
integration **BLOCKED/not run**. AI-04 đạt **PASS** cho các cơ chế citation/numeric/stream cases
được kiểm định, nhưng semantic entailment rộng vẫn **PARTIAL**. Cross-phase/backend/frontend tests
đều có bằng chứng pass; PostgreSQL và live provider chưa được xác minh nên không tuyên bố
production-ready. Không bắt đầu Phase 5 hoặc AI-02.
