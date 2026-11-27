# LearnGuard Phase 5 — Advisor Workflow & Frontend Audit

**Ngày audit:** 2026-11-26  
**Kết luận:** **NOT ACCEPTED**  
**Phạm vi:** Audit chỉ đọc; không sửa source, không đổi branch, không commit/push.

## 1. Trạng thái repository và phạm vi

- Branch: `backend`
- HEAD: `5761793` — `Merge branch 'main' into backend`
- 5 commit gần nhất:
  - `5761793` Merge branch 'main' into backend
  - `f91eb96` feat: Implement multi-turn assistant features with history management, idempotency, and concurrency handling
  - `e6de131` feat: Enhance SSE handling in useAssistantChat to manage validation errors and network failures
  - `b8d4afb` feat: Implement AssistantClaim model and enhance validation for claims and evidence
  - `8bc4089` feat(audit): add Phase 0 and Phase 1 audit reports for AI-01 to AI-04 implementation
- Working tree có một rename đã stage: `docs/planning/tasks/backend-phase-5-ai-02.md` → `docs/reports/backend-phase-5-ai-02.md`. Audit không tạo hoặc sửa rename này và giữ nguyên trạng thái hiện tại.
- Roadmap Phase 5 nằm trong `docs/reference/LEARNGUARD_IMPLEMENTATION_PLAN.md`, `docs/planning/LEARNGUARD_MASTER_PROJECT_PLAN.md`, `docs/planning/FRONTEND_IMPLEMENTATION_PLAN.md` và ADR 0005. Phase 5 thực tế là Advisor dashboard, evidence/brief review, case decision, intervention/follow-up; không có endpoint để sửa điểm dự đoán. “Override” nên được hiểu theo case workflow đã định nghĩa, không phải sửa score.
- Frontend thực tế là Next.js trong `src/web`; backend là Flask API trong `src/learnguard/api.py`; SQLite là DB mặc định test/dev, PostgreSQL hỗ trợ qua adapter. Các endpoint, model và test tương ứng được liệt kê bên dưới.

## 2. Kết quả theo acceptance criteria

| Acceptance Criterion | Evidence trong repo | Trạng thái | Risk |
|---|---|---|---|
| Dashboard liệt kê sinh viên được flag, risk level và prediction phù hợp | `src/learnguard/db.py:682-717` tạo summary; `src/web/src/components/common/PredictionTable.tsx`; overview/dashboard tests trong `src/web/tests/components/dashboard-students.test.tsx` | PASS (phần cơ bản) | Medium: summary có brief/case disposition nhưng dashboard không cho biết brief đã được review hay chưa; thiếu tín hiệu outstanding review theo F02 roadmap. |
| Xem evidence/risk factors/Brief đúng prediction | `src/learnguard/api.py:902-...` exact enrollment/prediction resolver; `src/web/src/components/predictions/EvidencePanel.tsx`, `src/web/src/components/evidence/EvidenceDrawer.tsx`, `src/web/src/components/brief/BriefCard.tsx`; backend brief API tests | PARTIAL | Medium: brief observations chỉ render text, không dùng `evidence_refs` để liên kết citation trong UI (`BriefCard.tsx:166-177`). Evidence panel riêng vẫn hiển thị risk factors. |
| Advisor review/confirm/reject brief; case decision intervene/monitor/dismiss | `src/learnguard/api.py:611-686`, `688-736`; `BriefCard.tsx`; `CaseDecisionCard.tsx`; tests unit tương ứng | PARTIAL | High: review brief và case decision hiện là hai luồng riêng, nhưng backend không áp đặt thứ tự/gate. |
| Intervention chỉ tạo sau advisor review hợp lệ | `src/learnguard/api.py:688-736`, `750-785`; `tests/test_api.py::test_auth_and_brief_review_case_audit` chỉ kiểm tra happy path | **FAIL** | **High**: đã tái hiện tạo case decision `intervene` và intervention khi không có brief/review nào; cả hai trả 201. |
| Intervention có action, owner, thời điểm, follow-up | Schema `src/learnguard/db.py:196-214`; API `api.py:750-835`; UI `InterventionTimeline.tsx`; API happy-path test | PASS (SQLite) | Medium: chưa chứng minh PostgreSQL; follow-up lưu note/time. |
| Review/intervention trạng thái lưu DB và nhất quán sau reload | `CaseWorkflow.tsx` reload qua API; `tests/test_api.py::test_auth_and_brief_review_case_audit`; frontend workflow tests | PASS (SQLite/mock) | Medium: không phải bằng chứng DB PostgreSQL thật. |
| Advisor chỉ truy cập student/prediction trong phạm vi được cấp | `docs/contracts/api-contracts.md:37-43` quy định resources dùng chung mọi advisor/admin; `api.py` role decorators; không thấy bảng assignment/scope | **FAIL** so với acceptance đề bài | **High** privacy risk. Repo hiện định nghĩa quyền dùng chung; chưa có khái niệm cohort/student assignment để cưỡng chế. |
| Frontend BFF buộc xác thực user và truyền danh tính advisor | `src/web/src/auth.ts:74-80`; `src/web/src/app/api/v1/[...path]/route.ts:6-22` | **FAIL** | **High**: token BFF là shared env/local token; `assertSameOrigin()` no-op; proxy không kiểm tra session. Cần xác định deployment exposure, nhưng code không chứng minh request gắn với advisor đã xác thực. |
| Loading/empty/error/unauthorized/validation/safe fallback | Dashboard/student/detail có loading, error, empty/retry; case workflow báo lỗi; `BriefCard.tsx` xử lý 404 và lỗi khác | PARTIAL | Medium: không có luồng unauthorized/login rõ; `BRIEF_FALLBACK` bị ẩn nhãn trạng thái tại `BriefCard.tsx:138-142`, dễ bị hiểu là brief đã validate. |
| LLM claims/citation không bị trình bày sai | `contracts.py`/advisor validator validate refs; Brief API có latest review; UI chỉ trình bày observation text và không dùng `evidence_refs` | PARTIAL | Medium: citation không được gắn tương tác/hiển thị tại từng observation; fallback status không được báo rõ. Chưa chứng minh claim không hợp lệ lọt qua bằng test giao diện. |
| API contract, DTO, error codes, frontend integration nhất quán | `docs/contracts/api-contracts.md:244-279`; `contracts.py`; BFF route handlers; frontend unit suite pass | PARTIAL | High: contract không yêu cầu review trước case decision/intervention và cho phép truy cập chung; khác với acceptance của audit này. |

## 3. Lỗi và bằng chứng

### High — Intervention bypasses brief review

`src/learnguard/api.py:688-736` cho phép POST case decision dựa trên prediction tồn tại. `src/learnguard/api.py:750-769` chỉ kiểm tra decision tồn tại và `disposition == "intervene"`; không truy vấn `advisor_briefs`/`advisor_reviews`. UI cũng cho chọn intervene mà không kiểm tra review (`src/web/src/components/cases/CaseDecisionCard.tsx`).

**Tái hiện:** dùng Flask test client và DB SQLite cô lập, POST case-decision `disposition=intervene` cho prediction hợp lệ khi chưa tạo brief/review; sau đó POST intervention cho decision ID trả về. Kết quả: `decision_status=201`, `intervention_status=201`, `brief_count=0`. Request không bị từ chối trước khi lưu case/intervention/audit. Đây là bằng chứng trực tiếp acceptance “review là điều kiện bắt buộc” chưa đạt.

### High — Không có authorization scope theo advisor

Contract `docs/contracts/api-contracts.md:41` chủ ý chia sẻ cohort/prediction/brief/case/intervention cho mọi advisor/admin. Backend kiểm tra role chứ không kiểm tra student/enrollment/cohort assignment. Không tìm thấy model/bảng assignment trong schema. Không thể xác nhận phạm vi advisor cụ thể vì repo chưa định nghĩa phạm vi đó.

### High — Next.js BFF không buộc phiên đăng nhập và audit actor không đại diện user

`auth.ts:74-80` trả token cấu hình chung hoặc local dev; `assertSameOrigin()` trả ngay. Catch-all BFF `src/web/src/app/api/v1/[...path]/route.ts:6-22` chuyển tiếp request và thêm token chung, không gọi `auth()`/kiểm tra session. Các route này không chứng minh backend nhận identity/role của advisor đang sử dụng UI. Đây là thiếu kiểm soát ở source; mức khai thác thực tế phụ thuộc cấu hình deployment chưa được audit.

### Medium — Fallback brief không có nhãn rõ

`src/web/src/components/brief/BriefCard.tsx:138-142` cố ý không render status badge với `BRIEF_FALLBACK`. Backend contract cho biết `BRIEF_FALLBACK` là trạng thái riêng (`docs/contracts/api-contracts.md:210`). UI vẫn render nội dung mà không ghi chú fallback, không đáp ứng roadmap yêu cầu báo trạng thái rõ.

### Technical debt ngoài Phase 5 — 6 backend data/snapshot tests fail

Full backend suite lỗi tại `src/learnguard/data.py:314-316`: DataFrame có cột `assess_cma_avg_score` bị trùng sau merge; pandas báo `ValueError: Columns must be same length as key`. Sáu test fail thuộc `tests/test_data.py` và `tests/test_dataset_traceability.py`, đều dừng trong `build_snapshots()`/`prepare()`. Đây là lỗi pipeline data/snapshot hiện tại, không phải nguyên nhân trực tiếp của workflow Phase 5; cần xử lý riêng trước release vì ảnh hưởng tạo snapshot.

## 4. Kiểm thử và lệnh đã chạy

| Lệnh | Exit | Kết quả |
|---|---:|---|
| `LEARNGUARD_LLM_PROVIDER=none .venv312/bin/python -m pytest -q tests/test_api.py` | 0 | 9 passed (SQLite). Happy path approve → intervene → intervention → follow-up/reload có chạy. |
| Repro Flask test client cô lập: intervention không có brief/review | 0 | Decision 201, intervention 201, không có brief. FAIL acceptance. |
| `npm run test:unit -- --run tests/components/dashboard-students.test.tsx tests/components/brief-review.test.tsx tests/components/context-cases-assistant.test.tsx tests/components/profile-evidence.test.tsx tests/components/api-errors.test.ts` | 0 | 5 files, 34 tests passed. |
| `LEARNGUARD_LLM_PROVIDER=none .venv312/bin/python -m pytest -q -rs` | 1 | 164 passed, 6 failed, 8 skipped, 61 subtests passed. 6 lỗi data/snapshot nêu trên; 8 PostgreSQL tests skipped vì thiếu `LEARNGUARD_TEST_POSTGRES_URL`. |
| `npm run test:unit` | 0 | 7 files, 47 tests passed. |
| `npm run typecheck` | 0 | `tsc --noEmit` thành công. |
| `npm run lint` | 0 | ESLint thành công. |
| `npm run build` | 1 | Next compile thành công; bước TypeScript dừng với `Could not parse output from TypeScript's --showConfig`. Build chưa được chứng minh thành công; nguyên nhân toolchain/integration chưa cô lập. |
| `npm run test:e2e:mock` | 1 | Playwright webServer không khởi động được (exit 1), do yêu cầu server build mà build chưa hoàn tất. E2E NOT TESTED. |

Các lệnh frontend có thông báo môi trường `Failed to create stream fd: Operation not permitted`; unit/typecheck/lint vẫn exit 0. Không có provider thật được gọi. Không có cấu hình PostgreSQL integration được cung cấp nên PostgreSQL NOT TESTED. Mock/unit tests không được tính là bằng chứng PostgreSQL hay provider thật.

## 5. Lỗi theo mức độ

- **Critical:** Không ghi nhận trong audit này.
- **High:** Intervention không đòi brief review; không có advisor resource scope; BFF không cưỡng chế user session/identity.
- **Medium:** Fallback brief không được dán nhãn; citation refs không gắn với observation trong UI; dashboard thiếu trạng thái review/outstanding queue.
- **Low:** Build/e2e không xác định được nguyên nhân ngoài TypeScript `--showConfig`/webServer; cần khắc phục môi trường/toolchain để nghiệm thu build.
- **Ngoài Phase 5:** 6 lỗi pipeline snapshot trong `data.py`; 8 PostgreSQL test skipped.

## 6. Phụ thuộc module

1. `db.py` giữ prediction/snapshot, brief, review, case decision, intervention, follow-up và audit.
2. `api.py` xác thực role, tải prediction, tạo brief/review/case/intervention/follow-up và trả DTO.
3. `contracts.py` định nghĩa request/response validation và trạng thái.
4. Next.js route handlers/BFF trong `src/web/src/app/api` gọi backend; `auth.ts` cung cấp token.
5. Pages/components (`OverviewDashboard`, `PredictionDetail`, `EvidencePanel`, `BriefCard`, `CaseWorkflow`) đọc DTO và gửi mutations; tests unit chủ yếu mock API.
6. Các test `tests/test_api.py` dùng DB test SQLite; PostgreSQL chỉ kiểm tra khi có URL riêng. Frontend unit/E2E mock không chứng minh tích hợp với backend/PostgreSQL thật.

## 7. Thứ tự sửa đề xuất — chờ phê duyệt

1. Chốt quy tắc nghiệp vụ: brief review nào (approve hay edit) là tiền điều kiện của case decision `intervene`; quyết định `monitor/dismiss` có cần review không. Enforce điều kiện trong backend transaction và thêm negative API tests; UI chỉ phản ánh điều kiện server.
2. Chốt authorization model với chủ dự án/ML/product: advisor assignment theo cohort/enrollment hay quyền toàn cục. Sau khi chốt, cập nhật schema/API contract và enforce server-side; test hai advisor truy cập chéo.
3. Sửa BFF xác thực session, kiểm tra origin/CSRF phù hợp, truyền identity/role đã xác minh tới backend và bảo đảm actor audit là user; thêm route-level tests.
4. Hiển thị rõ `BRIEF_FALLBACK`/`BRIEF_FAILED` và gắn observation với evidence refs; kiểm tra unknown refs/empty states.
5. Thêm review state vào dashboard summary/DTO nếu vẫn là tiêu chí Phase 5; thêm reload/error/unauthorized assertions.
6. Khắc phục lỗi data snapshot độc lập; sau đó chạy PostgreSQL integration với DB disposable và chạy lại backend suite.
7. Cô lập lỗi Next build TypeScript `--showConfig`, chạy build thành công rồi chạy Playwright E2E; cuối cùng đánh giá lại acceptance.

## 8. Kết luận

**NOT ACCEPTED.** Có bằng chứng tái hiện intervention được tạo thành công khi không có Advisor Brief hoặc review, nên điều kiện bắt buộc trước intervention chưa được chứng minh và thực tế đang bị backend bỏ qua. Authorization theo phạm vi advisor cũng chưa được định nghĩa/cưỡng chế. Chưa chạy được PostgreSQL integration và E2E; production build thất bại ở bước TypeScript. Không triển khai Phase 6 và không sửa code trong audit này. Chờ phê duyệt cho các sửa đổi Phase 5 theo thứ tự trên.
