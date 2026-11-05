# LEARNGUARD — KẾ HOẠCH KIỂM TRA HIỆN TRẠNG BACKEND

**Mục tiêu:** Xác định Công Anh đã làm được gì, chưa làm gì, phần nào chỉ có mock, phần nào chạy thật, phần nào bị chặn và còn gì để có demo LearnGuard có kiểm thử.  
**Phạm vi:** Flask REST API · System Database · Orchestrator · ML/SHAP Integration · AI Advisor/Chat · Human Review · Auth/Audit · Backend Tests · Ops/CI/CD · System Integration.  
**Owner audit:** Công Anh. **Reviewer:** Quý (Frontend/Ops), Hùng (ML), Đạt (LLM/AI).  
**Căn cứ:** `CHỦ ĐỀ 4.docx`, `architecture`, `LEARNGUARD_MASTER_PROJECT_PLAN.md` (B01–B10), các data contracts và repo thực tế.  
**Nguyên tắc:** Tài liệu này là **kế hoạch audit**, **không** xác nhận bất kỳ task Backend nào đã DONE. Hiện chưa có mã nguồn Backend hoặc log CI được cung cấp để kiểm chứng.

---

## 1. Kết quả audit bắt buộc phải trả lời

1. Flask Backend hiện có chạy được từ **clean checkout** không? Cần lệnh và biến môi trường nào?
2. DB schema/migrations có thật và khởi tạo được không? Có dữ liệu thực của project hay chỉ dữ liệu seed/mock?
3. Những API nào **đã hoạt động**, đúng request/response, phân quyền và mã lỗi?
4. ML inference: đang gọi artifact thật của Hùng, import output từ file, hay chỉ trả JSON mock? Có lưu model version, cutoff ngày 27 và SHAP provenance không?
5. LLM: đang gọi module của Đạt/provider thật hay dùng mock? Advisor Brief có `validated/fallback/failed` và citation đúng evidence ID không?
6. Human Review: `approve/edit/reject` có lưu riêng với `intervene/monitor/dismiss`, có audit và giữ lịch sử không?
7. Các tests nào chạy được: unit, DB, API, contract, integration, smoke, failure/recovery? Có thực sự chạy trên CI không?
8. Những blocker nào phải giải quyết để demo một luồng end-to-end với dữ liệu **thật** từ prediction đã được Hùng tạo?

### Trạng thái đánh giá

| Trạng thái | Khi nào dùng |
|---|---|
| `DONE` | Có code thực, test/chạy thử đã qua, và bằng chứng đủ để nghiệm thu đúng contract |
| `PARTIAL` | Một phần chức năng hoạt động nhưng còn thiếu workflow/validation/test |
| `MOCK_ONLY` | Đã có endpoint/UI nhưng trả dữ liệu hardcode, fake service hoặc fixture, chưa tích hợp thực |
| `MISSING` | Không tìm thấy code/route/service cần thiết |
| `BLOCKED` | Có phần triển khai nhưng bị chặn do contract/module/credentials/env của bên khác |
| `NOT_VERIFIED` | Không đủ bằng chứng hoặc không thể chạy, chưa được suy ra DONE/MISSING |

**Quy định bổ sung:** Phân biệt `Implemented`, `Tested locally`, `Verified in CI`, `Verified integrated`, `Deployed`. Một endpoint trả 200 chưa chứng minh đúng nghiệp vụ hay quyền truy cập.

---

## 2. Trình tự thực hiện audit

### A0 — Thu thập bằng chứng & chạy ứng dụng (ưu tiên ngay)

**Người làm:** Công Anh; Quý review tính tái lập.

- [ ] Xác định repo/branch/commit đang đánh giá; ghi `git rev-parse HEAD`, `git status --short`.
- [ ] Xác định framework, cấu trúc `app/`, `api/`, `services/`, `repositories/`, `tests/`, migrations, Docker và workflows.
- [ ] Đọc README, `requirements*`, `pyproject.toml`, `.env.example`, Docker/Compose; không đọc/in secrets thật vào báo cáo.
- [ ] Liệt kê tất cả routes Flask từ code hoặc CLI; phân biệt documented và thực tế.
- [ ] Chạy app trong môi trường sạch, kết nối DB test, gọi health endpoint; ghi lệnh và lỗi nếu có.
- [ ] Tìm `TODO/FIXME`, `pass`, `NotImplemented`, fallback giả, `mock`, `sample`, `hardcoded` tại các đường xử lý chính (chỉ là chỉ dấu, cần kiểm tra ngữ nghĩa).
- [ ] Chạy các scripts test hiện có mà **không** dùng DB thật/production và không gọi API có chi phí ngoài ý muốn.

**Bằng chứng:** commit SHA, danh sách module/routes, lệnh start, response `/health`, kết quả kiểm thử, lỗi môi trường.  
**Phân loại:** Nếu không thể khởi chạy, chưa kết luận mọi tính năng là `MISSING`; phân loại `NOT_VERIFIED` hoặc `BLOCKED` cùng nguyên nhân.

### A1 — Database & Persistence (B01)

**Người làm:** Công Anh; Hùng kiểm tra enrollment key; Đạt kiểm tra trường brief/chat.

- [ ] Có DB connection và migration có version, chạy `upgrade` trên DB test trống.
- [ ] Bảng hoặc mô hình tương đương: `students`, `enrollments`, `feature_snapshots`, `risk_predictions`, `evidence`, `advisor_briefs`, `advisor_reviews`, `case_decisions`, `chat_sessions/messages`, `audit_events`.
- [ ] Prediction gắn đúng `(id_student, code_module, code_presentation)` và mốc cutoff ngày 27.
- [ ] Unique constraints/foreign keys ngăn duplicate và orphan records.
- [ ] Seed/import lặp lại không tạo duplicate sai; migration an toàn với dữ liệu có sẵn.
- [ ] Có thể truy vấn một prediction và tất cả evidence tương ứng từ DB.
- [ ] Review lưu history/actor/version thay vì ghi đè mất thông tin.
- [ ] Dữ liệu được báo cáo là thực hay giả; DB test/seed tách khỏi DB vận hành.

**Phải chứng minh:** Migration + seed + select một record + idempotency test.  
**Chưa DONE nếu:** chỉ có ORM models nhưng chưa migrate/chưa test persistence.

### A2 — REST API cho Dashboard, Students, Prediction, Evidence (B02)

**Người làm:** Công Anh; Quý đối chiếu UI contracts.

**Danh sách endpoint mục tiêu (đối chiếu actual routes; URL có thể khác nếu contract nhóm đã chốt):**

| Chức năng | Endpoint tham chiếu | Kiểm tra bắt buộc |
|---|---|---|
| Health | `GET /health` | 200 và trạng thái có ý nghĩa |
| Dashboard | `GET /api/v1/dashboard/summary` | Tổng hợp đúng cùng scope/cohort với list |
| Student list | `GET /api/v1/students` | filter/search/sort/pagination, empty result |
| Student detail | `GET /api/v1/students/{id}` | đúng sinh viên *và học phần/kỳ học* |
| Prediction | `GET /api/v1/students/{id}/predictions` | score, cutoff, model version, threshold |
| Evidence | `GET /api/v1/evidence/{id}` | stable ID, provenance, đúng quyền; 404/403 |
| Advisor Brief | `GET /api/v1/students/{id}/advisor-brief` | validated/fallback/pending, version |
| Chat | `POST /api/v1/ai/chat` | student context/session/citations; lỗi rõ |
| Brief Review | `POST /api/v1/advisor-briefs/{id}/reviews` | approve/edit/reject, actor, version |
| Case Decision | `POST /api/v1/cases/{id}/decisions` | intervene/monitor/dismiss riêng với brief |

- [ ] Với mỗi route: có route thực, response sample, request validation, status code 200/201/400/401/403/404/409/422/5xx tương ứng.
- [ ] Không nhầm `id_student` với enrollment; chống trộn học phần/kỳ học.
- [ ] Dữ liệu API lấy từ DB/service thực hay mock/hardcode được nhận diện.
- [ ] Có tài liệu OpenAPI hoặc danh sách endpoint chuẩn, cùng examples cho Frontend.
- [ ] Dashboard counts đúng với tập records mà cùng người dùng được phép xem.
- [ ] Evidence endpoint trả đúng nguồn, thời gian, feature value; không tiết lộ dữ liệu ngoài scope.

**Phải chứng minh:** API smoke requests + assertions schema/status + mẫu response đã xóa dữ liệu nhạy cảm.

### A3 — ML/SHAP Integration & Provenance (B03)

**Người làm:** Công Anh; Hùng kiểm chứng output.

- [ ] Xác định cơ chế chạy: gọi `predict_with_explanation`, batch job, import file hay mock.
- [ ] Contract `MLPredictionOutput` riêng với `StoredPrediction` API; có schema/version.
- [ ] Input feature snapshot dùng đúng cutoff **ngày 0–27**, không tự lấy dữ liệu sau cutoff.
- [ ] Khả năng load model, preprocessing và feature order đúng phiên bản Hùng bàn giao.
- [ ] Score in [0,1], threshold/model version/explained class và SHAP output space được giữ nguyên đúng ngữ nghĩa.
- [ ] Batch/import lặp lại không nhân đôi records; lỗi schema/model được phát hiện, không tạo score giả.
- [ ] Stored evidence ID ổn định, liên kết với prediction + feature snapshot + source provenance.
- [ ] Có ít nhất một record thật có thể truy xuất theo chuỗi `feature snapshot → ML output → stored prediction → evidence endpoint`.
- [ ] Có test adapter với mock và ít nhất một smoke/integration test với artifact thực (nếu đã sẵn sàng).

**Phải chứng minh:** Fixture ML Hùng xác nhận, prediction run ID, DB rows, API response, test logs.  
**Không DONE nếu:** chỉ trả Risk Score hardcode mặc dù UI hiển thị được 93%.

### A4 — AI Advisor, Chat, Citation & Fallback (B04)

**Người làm:** Công Anh; Đạt chịu trách nhiệm AI logic.

- [ ] Backend load stored prediction/evidence có kiểm tra quyền trước khi gửi Đạt.
- [ ] AI interface được gọi thật hay mocked; xác định cách chọn provider và version prompt.
- [ ] Brief lưu dưới trạng thái hợp lệ (`validated`), dự phòng (`fallback`) hoặc thất bại (`failed`), không đánh đồng.
- [ ] Citation ID có nguồn thực từ Evidence Registry, không phải chuỗi do LLM tự bịa.
- [ ] Gọi API nhiều lần không tự tạo lại brief không cần thiết; logic cache/version được mô tả rõ.
- [ ] Timeout, 429, bad JSON/invalid citations kích hoạt status/fallback đúng; ML prediction vẫn truy xuất được.
- [ ] Chat session gắn đúng cố vấn và student enrollment; test đổi student scope.
- [ ] Không gửi thông tin nhận dạng không cần thiết đến provider, không log key/prompt dữ liệu nhạy cảm bừa bãi.

**Phải chứng minh:** Brief hợp lệ và một brief fallback; test fake provider; AI integration nếu có quota thật.  
**Không DONE nếu:** chỉ có route `/chat` trả message mẫu hoặc citation hardcode.

### A5 — Human Review, Case Decision, Audit (B05)

**Người làm:** Công Anh; Quý phối hợp E2E UI; Đạt xác nhận brief semantics.

- [ ] `approve`, `edit`, `reject` áp dụng cho **Advisor Brief**.
- [ ] `intervene`, `monitor`, `dismiss` là quyết định **độc lập** về trường hợp sinh viên.
- [ ] Không coi approve brief là tự động can thiệp.
- [ ] Mỗi thay đổi có actor, timestamp, trạng thái trước/sau, version; edit giữ lịch sử.
- [ ] Reload lại API/DB thấy trạng thái mới, không chỉ thay state trên Frontend.
- [ ] Request đồng thời được xử lý có kiểm soát (version check hoặc tương đương), tránh lost update.
- [ ] Audit log ghi được hành động quan trọng mà không lộ dữ liệu quá mức.

**Phải chứng minh:** POST review → DB records → GET lại → audit row; cùng case có brief-review và case-decision riêng.

### A6 — Authentication, Authorization & Privacy (B06)

**Người làm:** Công Anh; Quý kiểm thử browser.

- [ ] Các endpoint bảo vệ bằng cơ chế xác thực phù hợp, hoặc đánh dấu rõ chưa có auth.
- [ ] Quyền `advisor/admin` hoặc mô hình quyền hiện tại được mô tả.
- [ ] Mỗi student/prediction/evidence/chat/review request đều kiểm tra scope **ở Backend**.
- [ ] Test sửa `student_id`, `evidence_id`, session ID sang đối tượng ngoài quyền → từ chối.
- [ ] Key provider, DB credentials ở env/secrets, không commit lên repo; CORS/session/cookie cấu hình phù hợp.
- [ ] Không chuyển dữ liệu học tập nhạy cảm sang client/API ngoài mức cần thiết.

**Phải chứng minh:** authorization negative tests (401/403), ví dụ quyền/actor/scope.  
**Không DONE nếu:** chỉ ẩn menu/nút trên Next.js hoặc hardcode advisor ID trong browser.

### A7 — Backend Tests / Contracts / Integration (B07)

**Người làm:** Công Anh; Hùng/Đạt bàn giao module fixtures; Quý xác thực contract Frontend.

- [ ] `pytest` test discovery và một lệnh chạy trên máy sạch (không phụ thuộc laptop Công Anh).
- [ ] Unit tests: service, validator, status transitions, errors.
- [ ] DB tests trên DB riêng: migrations, constraints, upsert/idempotency, review persistence.
- [ ] Flask API tests: happy path, 401/403, 404, malformed request/422, 5xx.
- [ ] Contract tests: Backend nhận ML output của Hùng; trả Prediction/Evidence/Chat/Brief đúng schemas của Quý/Đạt.
- [ ] Integration tests: real test database với mocked ML/LLM; kiểm tra data flow và audit.
- [ ] Fault injection: model unavailable, LLM timeout/invalid citation, DB unavailable (nếu môi trường cho phép).
- [ ] Test report có lệnh, số pass/fail/skipped, lý do skip; không ghi PASS khi chưa chạy.

**Phải chứng minh:** pytest logs/JUnit artifacts; tests không phụ thuộc API key thật.

### A8 — Backend CI/CD, Build, Deployment (B08)

**Người làm:** Công Anh; Quý phối hợp Frontend/whole-system CI.

- [ ] Có Dockerfile/Compose hoặc run instructions đáng tin cậy; clean environment start được.
- [ ] Có GitHub Actions workflow thực sự chạy Backend tests, không chỉ file workflow.
- [ ] CI cài đúng dependencies, migrate DB test, lint/typecheck nếu repo có, chạy `pytest`, xuất reports.
- [ ] Công Anh tích hợp command tests của Hùng/Đạt vào workflows tương ứng; fail P0 phải chặn merge nếu branch protection được cấu hình.
- [ ] Có staging/demo env, secrets, smoke test sau deployment.
- [ ] Có rollback procedure cho code/model và lưu ý migration không luôn rollback được an toàn.

**Phải chứng minh:** link workflow run, commit SHA, logs CI, hướng dẫn deploy/rollback đã thử nghiệm.  
**Không DONE nếu:** có YAML CI nhưng chưa có run thành công.

### A9 — Monitoring, Incident & Recovery (B09)

**Người làm:** Công Anh; Hùng/Đạt/Quý hỗ trợ test sự cố.

- [ ] Có `/health` và, nếu cần, `/ready` kiểm tra dependency thực.
- [ ] Structured logs gắn request/job ID và lỗi quan trọng, không ghi secrets/PII quá mức.
- [ ] Có cách xem API latency, error rate, prediction job failures, LLM timeout/fallback counts, DB errors.
- [ ] Tình huống 1: normal operation có output và audit.
- [ ] Tình huống 2: LLM unavailable → fallback, prediction vẫn xem được.
- [ ] Tình huống 3: incident/recovery (ví dụ model schema mismatch) → dừng sử dụng artifact lỗi, phục hồi phiên bản hợp lệ.
- [ ] Có runbook ghi detection, phản ứng, phục hồi, verify sau khôi phục.

**Phải chứng minh:** logs/metrics/incident test reports có timestamp và các bước tái lập.

### A10 — System Integration & Release (B10)

**Người làm:** Công Anh + Quý; Hùng xác nhận ML output; Đạt xác nhận AI grounding.

- [ ] Có một `student–module–presentation` hợp lệ từ OULAD, feature snapshot ngày 27 và prediction thật.
- [ ] Dashboard → Student List → Student Profile truy vấn DB thật.
- [ ] Risk score, SHAP factors và citation trong UI/AI liên kết đúng DB evidence record.
- [ ] Advisor Brief và Review được tạo/lưu; reload còn trạng thái và audit.
- [ ] AI lỗi có fallback; nguồn thật có thể truy xuất.
- [ ] Có smoke test system qua Backend API, browser E2E do Quý sở hữu.
- [ ] Chỉ kết luận `System E2E DONE` nếu dùng môi trường tích hợp thật, **không phải mock-only E2E**.

**Phải chứng minh:** demo recording/screenshot tùy điều kiện, execution logs, E2E report, release/known-issues checklist.

---

## 3. Ma trận audit để điền trạng thái

**Cách dùng:** Mỗi dòng phải có **owner, code refs và test evidence**. Đừng đánh dấu `DONE` dựa trên việc chỉ có tên file, UI screenshot hoặc README tuyên bố đã xong.

| Task | Mức ưu tiên | Trạng thái ban đầu | Bằng chứng cần có | Reviewer |
|---|---|---|---|---|
| B01 — Flask + DB + Migrations | P0 | NOT_VERIFIED | app starts, migrations, DB test | Quý, Hùng |
| B02 — Dashboard/Students/Prediction/Evidence APIs | P0 | NOT_VERIFIED | routes, JSON, API tests | Quý |
| B03 — ML/SHAP Integration | P0 | NOT_VERIFIED | real artifact/records, contract & tests | Hùng |
| B04 — LLM/Brief/Chat Integration | P0/P1 | NOT_VERIFIED | validated brief/fallback, citations | Đạt |
| B05 — Review/Case Decision/Audit | P0 | NOT_VERIFIED | DB state changes, audit tests | Quý, Đạt |
| B06 — Auth/Authorization/Privacy | P0 | NOT_VERIFIED | access-denial tests | Quý |
| B07 — Backend/Contract/Integration Tests | P0 | NOT_VERIFIED | pytest/JUnit logs | Hùng, Đạt |
| B08 — CI/Build/Staging | P1 | NOT_VERIFIED | workflow runs, deploy docs | Quý |
| B09 — Monitoring/Incident/Recovery | P1 | NOT_VERIFIED | logs/metrics/incident report | Quý, Hùng, Đạt |
| B10 — System Integration/Release | P1 | NOT_VERIFIED | real E2E, release checklist | Quý |

### Mẫu ghi kết quả cho từng task

```md
### B03 — ML/SHAP Integration
- Status: PARTIAL
- Đã có: [chỉ mô tả sau khi xem code]
- Chưa có: [đối chiếu yêu cầu]
- Bằng chứng code: `backend/app/...py:L10-L40`
- Kiểm thử: `python -m pytest ...` — 8 passed, 1 failed (chỉ ví dụ định dạng)
- Tình trạng dữ liệu: REAL / MOCK / MIXED
- Phụ thuộc: Hùng cung cấp model artifact + feature schema
- Blocker: ...
- Ưu tiên sửa: P0
- Action tiếp: ...
- Người nhận: Công Anh; Reviewer: Hùng
```

> Các con số trong mẫu trên chỉ là ví dụ cách ghi báo cáo, **không phải kết quả kiểm thử LearnGuard**.

---

## 4. Thử nghiệm tối thiểu có thể chạy ngay

> Lệnh chỉ để định hướng và **phải điều chỉnh theo repository thật**. Không chạy migration trên DB production, không khởi tạo seed có thể ghi đè dữ liệu thật và không gọi API LLM thật nếu chưa được phép.

```bash
# 1. Khảo sát repo, không sửa code
git rev-parse HEAD
git status --short
find backend -maxdepth 3 -type f | sort | head -100

# 2. Xem công cụ test/requirements đã có
find backend -maxdepth 3 \( -name 'pyproject.toml' -o -name 'requirements*.txt' -o -name 'pytest.ini' -o -name 'alembic.ini' \)

# 3. Chạy kiểm thử (ví dụ nếu project đang dùng pytest)
python -m pytest backend/tests -q

# 4. API smoke sau khi có app chạy với DB test
curl -i http://localhost:5000/health
```

**Ma trận test tối thiểu để quyết định demo-ready:**

| ID | Test | Loại | Yêu cầu đạt |
|---|---|---|---|
| BE-01 | App start + health | Smoke | Không crash, response rõ |
| BE-02 | DB migration/seed idempotent | DB integration | Không duplicate, constraints đúng |
| BE-03 | Dashboard counts vs list | API integration | Cùng scope, số liệu khớp |
| BE-04 | Student/prediction/evidence join | API integration | Đúng enrollment + cutoff |
| BE-05 | ML artifact → stored prediction | ML integration | Score/SHAP không bị đổi |
| BE-06 | Citation ID → evidence | Contract/integration | Resolve đúng, khác scope bị từ chối |
| BE-07 | Valid brief + fallback | AI integration mock | Status đúng, score bất biến |
| BE-08 | Approve/Edit/Reject + audit | DB/API integration | Ghi trạng thái/historical audit |
| BE-09 | Intervene/Monitor/Dismiss | DB/API integration | Không đồng nhất với brief review |
| BE-10 | Unauthorized student/evidence | Security | 401/403 đúng |
| BE-11 | ML failure / schema mismatch | Failure | Không tạo score giả, lỗi rõ |
| BE-12 | LLM timeout / invalid citations | Failure | Fallback an toàn |
| SYS-01 | Browser flow với DB/API thật | System E2E | Quý + Công Anh chạy đạt |

---

## 5. Thứ tự audit khuyến nghị (không cần đợi mọi module hoàn thành)

**Vòng 1 — Khoanh vùng nhanh:** A0 → B01 → B02 → B07. Mục tiêu: biết app có chạy, DB có thật, routes nào có và có test hay không.  
**Vòng 2 — Xác minh nghiệp vụ:** B03 → B04 → B05 → B06. Mục tiêu: phân biệt ML/LLM thật với mock, xác minh review/audit/quyền.  
**Vòng 3 — Vận hành:** B08 → B09 → B10. Mục tiêu: CI, lỗi/khôi phục, system E2E và khả năng demo.

**Không chờ audit xong mới sửa blocker rõ ràng nếu có deadline ngắn**, nhưng mọi sửa đổi phải thành task/PR riêng; tránh trộn các thay đổi trong một PR audit. Nếu đang audit chế độ chỉ đọc, không tự ý sửa code.

### Phân công người xác minh

| Người | Kiểm tra cùng Công Anh | Cần ký xác nhận |
|---|---|---|
| Hùng | B03 + ML contract, SHAP, model/cutoff | API không làm thay đổi score/SHAP hoặc provenance |
| Đạt | B04 + AI brief/chat, citation/fallback | Không lưu invalid brief như validated |
| Quý | B02, B05, B06, B08–B10 | API tích hợp UI; browser E2E và deploy |
| Công Anh | B01–B10 | Tổng hợp report, phân loại blocker, owner hành động |

---

## 6. Thứ tự sửa các phần còn thiếu sau audit

Ưu tiên dựa trên **khả năng có một vertical slice chạy thật**, không dựa trên số file đã viết:

1. **P0-1:** Backend khởi chạy + DB migration + API Students/Profile/Prediction/Evidence có dữ liệu chính xác.
2. **P0-2:** Tích hợp một prediction thật của Hùng và SHAP evidence vào DB → API; chạy integration test.
3. **P0-3:** Tích hợp một Advisor Brief validated hoặc fallback minh bạch từ Đạt; citation resolve đúng evidence.
4. **P0-4:** Brief review/case decision lưu độc lập, audit, authorization cơ bản.
5. **P0-5:** Backend pytest suite + CI required checks và một browser E2E với Quý.
6. **P1:** Monitoring/metrics, incident/recovery, chat nhiều lượt, triển khai staging và rollback đầy đủ.

Nếu đang rất sát demo, ưu tiên flow: **Prediction đã lưu → Student Profile → Evidence → Advisor Brief → Human Review → Audit**. Chat nâng cao không được làm chậm core flow.

---

## 7. Hồ sơ báo cáo audit phải bàn giao

Tạo tối thiểu ba file trong `docs/audits/` (hoặc thư mục docs hiện có):

1. **`BACKEND_AUDIT_REPORT.md`**: trạng thái B01–B10, bằng chứng code/commit, commands, pass/fail, mock/real, P0 issues.
2. **`BACKEND_ACTION_PLAN.md`**: task cụ thể còn thiếu, owner/reviewer, dependencies, độ ưu tiên, tiêu chí nghiệm thu, thứ tự sửa.
3. **`BACKEND_TEST_MATRIX.md`**: danh sách unit/API/DB/integration/failure test, lệnh chạy, CI status, các test chưa xác minh.

**Định dạng một issue thiếu sót:**

```md
- Issue: BE-AUDIT-XX
- Hạng mục: B02 / B03 / ...
- Triệu chứng: ...
- Bằng chứng: `path/file.py:Lxx-Lyy`, request/response, test log
- Expected: ...
- Actual: ...
- Severity: P0 / P1 / P2
- Trạng thái: PARTIAL / MOCK_ONLY / MISSING / BLOCKED / NOT_VERIFIED
- Owner: Công Anh
- Reviewer/Dependency: Hùng / Đạt / Quý
- Acceptance: test tự động + chạy thử đạt
```

### Tiêu chí kết thúc audit

- [ ] Đã kiểm tra B01–B10; tất cả đều có status, bằng chứng hoặc lý do NOT_VERIFIED.
- [ ] Có danh sách rõ route thật, route mock, route chưa có.
- [ ] Có sơ đồ phụ thuộc và danh sách module cần Hùng/Đạt/Quý bàn giao.
- [ ] Các lệnh test được chạy hoặc ghi lý do không thể chạy.
- [ ] Có một danh sách ngắn **P0 blockers trước demo** và thứ tự sửa.
- [ ] Có phân biệt `Mock E2E Passed` với `System E2E Passed`.
- [ ] Không đưa API secrets, thông tin sinh viên nhạy cảm hay database production vào báo cáo.

---

## 8. Prompt ngắn để giao Codex thực hiện audit

> Bạn là Senior Flask Backend Engineer & QA Auditor của LearnGuard. Hãy **đọc repository thực tế**, dựa trên `LEARNGUARD_MASTER_PROJECT_PLAN.md` (B01–B10) và `LEARNGUARD_BACKEND_AUDIT_PLAN.md` để kiểm tra toàn bộ Backend: Flask app, Database/migrations, Students/Dashboard/Prediction/Evidence APIs, ML/SHAP integration, LLM Brief/Chat/fallback, Advisor Review/Case Decision/Audit, Auth, automated tests, CI/CD, monitoring và system integration. Lập kế hoạch kiểm tra trước, sau đó thực hiện audit **chỉ đọc**; có thể chạy test an toàn trên DB test nhưng **không chỉnh sửa source, cài packages hay gọi API có phí**. Với từng task, đánh dấu `DONE/PARTIAL/MOCK_ONLY/MISSING/BLOCKED/NOT_VERIFIED`, cung cấp file path và line number, request/response, test command/result, dependencies và P0/P1/P2. Không coi mock API/UI là tích hợp thật. Xuất `BACKEND_AUDIT_REPORT.md`, `BACKEND_ACTION_PLAN.md`, `BACKEND_TEST_MATRIX.md`. Nếu không chạy được, ghi rõ nguyên nhân. Cuối cùng cho biết 5 blocker lớn nhất ngăn demo end-to-end với prediction và evidence thật.

