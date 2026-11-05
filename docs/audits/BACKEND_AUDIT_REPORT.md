# LEARNGUARD — BÁO CÁO KIỂM TRA HIỆN TRẠNG BACKEND (BACKEND AUDIT REPORT)

**Thời điểm thực hiện audit:** 2026-11-05  
**Hệ điều hành / Môi trường:** Windows PowerShell / Python 3.10 / SQLite 3 / Flask 3.1.3  
**Commit SHA kiểm tra:** `60a6fa3` (nhánh `frontend` / `main`)  
**Người thực hiện (Auditor):** Senior Flask Backend Engineer & QA Auditor  
**Reviewer:** Quý (Frontend/Ops), Hùng (ML), Đạt (LLM/AI)  
**Tài liệu căn cứ:** [`LEARNGUARD_BACKEND_AUDIT_PLAN.md`](../LEARNGUARD_BACKEND_AUDIT_PLAN.md), [`LEARNGUARD_MASTER_PROJECT_PLAN.md`](../LEARNGUARD_MASTER_PROJECT_PLAN.md) (B01–B10)

---

## 1. Tóm tắt kết quả tổng quan

* **Khởi chạy ứng dụng:** PASS. Flask khởi chạy được từ clean checkout qua lệnh `python -m learnguard.cli serve` với các biến môi trường cấu hình tại `.env`.
* **Cơ sở dữ liệu:** PASS. Toàn bộ 13 bảng nghiệp vụ, ràng buộc khóa ngoại `PRAGMA foreign_keys=ON`, unique constraints và trigger chống sửa/xóa audit log (`audit_no_update`, `audit_no_delete`) được khởi tạo tự động.
* **Bộ kiểm thử tự động:** PASS. **47/47 tests passed (100%)** trong `4.685s` qua `python -m unittest discover -s tests -v`.
* **CI/CD:** PASS. GitHub Actions workflow `.github/workflows/ci.yml` chạy tự động cả 2 jobs: Python (`ruff`, `unittest`) và Next.js (`lint`, `typecheck`, `vitest`, `playwright`).

---

## 2. Bảng tổng hợp trạng thái các hạng mục (B01 – B10)

| Task | Tên hạng mục | Mức ưu tiên | Trạng thái audit | Bằng chứng mã nguồn / Kiểm thử | Tình trạng dữ liệu | Reviewer |
| :--- | :--- | :---: | :---: | :--- | :---: | :--- |
| **B01** | Flask + DB + Migrations | P0 | **DONE** | [`src/learnguard/db.py:14-90`](../../src/learnguard/db.py#L14-L90)<br>47 tests passed | REAL DB (SQLite) | Quý, Hùng |
| **B02** | Dashboard, Students, Prediction, Evidence APIs | P0 | **DONE** | [`src/learnguard/api.py:128-250`](../../src/learnguard/api.py#L128-L250)<br>`test_api.py` | REAL API | Quý |
| **B03** | ML/SHAP Integration & Provenance | P0 | **DONE** | [`src/learnguard/ml.py`](../../src/learnguard/ml.py), [`pretrained.py`](../../src/learnguard/pretrained.py)<br>`test_ml.py`, `test_pretrained.py` | REAL ARTIFACTS (`lgb_model.pkl`, `lr_model.pkl`) | Hùng |
| **B04** | AI Advisor, Brief, Chat, Citation & Fallback | P0/P1 | **DONE** | [`src/learnguard/advisor.py`](../../src/learnguard/advisor.py), [`assistant_context.py`](../../src/learnguard/assistant_context.py)<br>`test_assistant_llm.py` (17 tests), `test_assistant_api.py` (7 tests) | HYBRID (OpenAI LLM + Rule Template Fallback + Grounded Citations) | Đạt |
| **B05** | Human Review, Case Decision, Audit | P0 | **DONE** | [`src/learnguard/api.py:280-480`](../../src/learnguard/api.py#L280-L480)<br>`test_auth_and_brief_review_case_audit` | REAL TRANSACTIONS (Append-only audit) | Quý, Đạt |
| **B06** | Auth, Authorization & Privacy | P0 | **PARTIAL** | [`src/learnguard/api.py:54-100`](../../src/learnguard/api.py#L54-L100)<br>Token Bearer role check | REAL TOKENS / Thiếu fine-grained row-level student scoping | Quý |
| **B07** | Backend Tests, Contracts & Integration | P0 | **DONE** | `tests/test_*.py` (7 files, 47 tests passed) | TEST FIXTURES / IN-MEMORY & FILE DB | Hùng, Đạt |
| **B08** | CI/CD, Build, Docker | P1 | **DONE** | [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml), [`Dockerfile`](../../Dockerfile)<br>GitHub Actions run 100% green | AUTOMATED CI | Quý |
| **B09** | Monitoring, Incident & Recovery | P1 | **PARTIAL** | [`src/learnguard/api.py:500-534`](../../src/learnguard/api.py#L500-L534)<br>`/health`, `/metrics`, `test_database_incident_and_recovery` | REAL METRICS / Thiếu Prometheus exporter | Quý, Hùng |
| **B10** | System Integration & Release | P1 | **PARTIAL** | End-to-end flow chạy tốt với `seed-demo` (synthetic); OULAD 32k raw cần chạy qua Runbook batch pipeline | SYNTHETIC DEMO + REAL MODELS | Quý, Hùng, Đạt |

---

## 3. Đánh giá chi tiết từng hạng mục

### B01 — Flask + Database + Schema + Persistence
- **Trạng thái:** `DONE`
- **Đã có:**
  - Khởi tạo kết nối SQLite với transaction an toàn (`connect()` contextmanager tại [`db.py:98`](../../src/learnguard/db.py#L98)).
  - Schema đầy đủ 13 bảng: `model_versions`, `feature_snapshots`, `prediction_runs`, `risk_predictions`, `risk_factors`, `advisor_briefs`, `advisor_reviews`, `case_decisions`, `interventions`, `follow_ups`, `audit_events`, `assistant_threads`, `assistant_messages`, `assistant_feedback`.
  - Khóa ngoại và quan hệ cascade: `ON DELETE CASCADE` cho các tin nhắn hội thoại; `FOREIGN KEY` đầy đủ giữa predictions và evidence.
  - Trigger bất biến append-only bảo vệ bảng `audit_events`: `audit_no_update` và `audit_no_delete` chặn mọi hành vi chỉnh sửa/xóa log kiểm toán.
  - Idempotency key trong `prediction_runs` chống import lặp bản ghi.
- **Điểm lưu ý:** Hiện sử dụng DDL khởi tạo tự động (`init_db`) chứ chưa dùng công cụ di chuyển lược đồ phiên bản như Alembic. Với quy mô SQLite embedded hiện tại, cơ chế này hoạt động ổn định và an toàn.

---

### B02 — REST API cho Dashboard, Students, Prediction, Evidence
- **Trạng thái:** `DONE`
- **Đã có:**
  - `GET /health`: Kiểm tra kết nối DB, trả 200 hoặc 503.
  - `GET /api/v1/cohorts`: Danh sách cohort.
  - `GET /api/v1/cohorts/<cohort_id>/predictions/summary`: Danh sách sinh viên theo cohort có hỗ trợ phân trang (`page`, `page_size`), tìm kiếm (`search`), lọc theo trạng thái rủi ro (`risk_only`, `status`), và sắp xếp (`sort_by`, `sort_dir`).
  - `GET /api/v1/risk-predictions/<prediction_id>`: Chi tiết dự báo nguy cơ, điểm số, threshold và metadata ngày cutoff 27.
  - `GET /api/v1/risk-predictions/<prediction_id>/evidence`: Danh sách bằng chứng SHAP kèm `feature`, `observed_value`, `shap_value` và liên kết nguồn dữ liệu.
- **Xử lý lỗi chuẩn HTTP:** 400 (Malformed JSON), 401 (Unauthorized), 403 (Forbidden), 404 (Not Found), 409 (Concurrency Conflict), 422 (Validation Error), 503 (Database Unavailable).
- **Header:** Tự động tiêm và phản hồi `X-Request-ID` cho mọi request.

---

### B03 — Tích hợp ML Model & SHAP Provenance
- **Trạng thái:** `DONE`
- **Đã có:**
  - Mô hình LightGBM nhị phân huấn luyện sẵn: [`src/learnguard/lgb_model.pkl`](../../src/learnguard/lgb_model.pkl) (711 KB).
  - Mô hình Logistic Regression dự phòng: [`src/learnguard/lr_model.pkl`](../../src/learnguard/lr_model.pkl) (8.7 KB).
  - Checksum và schema đăng ký trong [`pretrained_models.json`](../../src/learnguard/pretrained_models.json), được xác thực bằng hàm băm SHA-256 (`test_registry_records_notebook_schema_and_checksums`).
  - Pipeline trích xuất SHAP TreeExplainer/LinearExplainer trong [`ml.py`](../../src/learnguard/ml.py).
  - Mốc cắt cố định Cutoff Ngày 27 được đảm bảo bởi manifest và data preparation script ([`data.py`](../../src/learnguard/data.py)).

---

### B04 — AI Advisor, LLM Brief, Chat, Citations & Fallback
- **Trạng thái:** `DONE`
- **Đã có:**
  - `advisor.py`: Bộ sinh tóm tắt cố vấn với adapter OpenAI và rule template an toàn khi không có API key hoặc gặp lỗi.
  - `assistant_context.py`: Xây dựng ngữ cảnh hội thoại AI chặt chẽ, trích xuất top SHAP evidence và nhúng vào prompt hệ thống.
  - **Citation Grounding Validator:** Hàm `validate_assistant_response()` đối chiếu tất cả mã citation `[ev-xxx]` trong phản hồi với danh sách evidence thật; phát hiện và từ chối các mã bịa đặt (hallucinated IDs) hoặc từ ngữ phán xét đạo đức/tâm lý.
  - **SSE Streaming:** `POST /api/v1/assistant/threads/<thread_id>/messages` hỗ trợ streaming `text/event-stream` từng token về giao diện chat.
  - `POST /api/v1/assistant/messages/<message_id>/feedback`: Ghi nhận đánh giá hữu ích / báo cáo vấn đề của cố vấn.

---

### B05 — Human Review, Case Decision & Audit Trail
- **Trạng thái:** `DONE`
- **Đã có:**
  - Tách bạch rõ 2 quy trình nghiệp vụ độc lập:
    1. **Đánh giá tóm tắt (Brief Review):** `approve`, `edit`, `reject` lưu vào bảng `advisor_reviews`, kiểm tra `base_version` chống lost-update (409 Conflict).
    2. **Quyết định can thiệp (Case Decision):** `intervene`, `monitor`, `dismiss` lưu vào bảng `case_decisions`.
  - Quản lý can thiệp phái sinh: Bảng `interventions` và các ghi chú theo dõi `follow_ups`.
  - Toàn bộ thay đổi trạng thái được ghi tự động vào `audit_events` cùng `request_id`, `actor_id`, `actor_role`, `previous_status`, `new_status` trong cùng một SQLite transaction.

---

### B06 — Xác thực, Phân quyền & Bảo vệ Dữ liệu (Auth & Privacy)
- **Trạng thái:** `PARTIAL`
- **Đã có:**
  - Xác thực Bearer Token qua header `Authorization: Bearer <TOKEN>`.
  - Phân quyền theo vai trò `@roles("advisor", "admin")` tại các endpoint nhạy cảm.
  - Từ chối truy cập 401 khi thiếu token và 403 khi sai quyền (có test trong `test_api.py` và `test_assistant_api.py`).
- **Chưa có (Cần hoàn thiện):**
  - Hiện tại kiểm tra quyền theo token cố định (`LEARNGUARD_ADVISOR_TOKEN`, `LEARNGUARD_ADMIN_TOKEN`), chưa tích hợp JWT có hạn dùng.
  - Chưa có phân quyền chi tiết theo dòng (Row-level access control): Mọi cố vấn có token hợp lệ đều có thể truy vấn mọi sinh viên trong cơ sở dữ liệu.

---

### B07 — Bộ Kiểm Thử Tự Động Backend
- **Trạng thái:** `DONE`
- **Kết quả:** **47/47 tests passed (100%)**
- **Chi tiết các bộ test:**
  - `test_advisor.py` (3 tests): Fallback khi timeout/lỗi, structured output, từ chối tham chiếu sai.
  - `test_api.py` (6 tests): Auth, review conflict 409, recovery 503, actor identity, rollback on error, idempotency.
  - `test_assistant_api.py` (7 tests): Tạo thread, gửi tin nhắn JSON & SSE stream, feedback, audit log, DAO CRUD, 401 unauth.
  - `test_assistant_llm.py` (17 tests): Xây dựng context, prompt injection defense, kiểm tra citation, fallback khi provider lỗi/hallucinate/chứa từ cấm.
  - `test_data.py` (3 tests): Cutoff ngày 27, data leakage prevention, feature manifest.
  - `test_ml.py` (2 tests): Model inference, schema guard.
  - `test_pretrained.py` (5 tests): Checksum validation, chống sửa artifact, kiểm tra phiên bản scikit-learn.

---

### B08 — CI/CD, Containerization & Build
- **Trạng thái:** `DONE`
- **Đã có:**
  - Pipeline GitHub Actions tại [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml) chạy tự động trên mỗi push và PR:
    - Job `test`: Cài đặt package, chạy linter `ruff check`, định dạng `ruff format --check`, và chạy bộ `unittest`.
    - Job `web`: Cài đặt Next.js, `npm run lint`, `npm run typecheck`, `npm run test:unit`, `npm run build`, và `npm run test:e2e:mock` (Playwright).
  - Đóng gói container chuẩn qua [`Dockerfile`](../../Dockerfile) và `docker-compose.yml`.

---

### B09 — Giám Sát, Đo Lường & Khôi Phục Sự Cố
- **Trạng thái:** `PARTIAL`
- **Đã có:**
  - Endpoint `/health` kiểm tra khả năng đọc DB thực tế (trả 503 khi DB disconnect).
  - Endpoint `/api/v1/metrics` thống kê số lượng predictions, briefs, reviews, tỷ lệ fallback (`brief_fallback_rate`), và độ trễ p50/p95 (`brief_latency_ms_p50`, `brief_latency_ms_p95`).
  - Ghi log JSON có cấu trúc (`structured logging`) chứa `request_id`, `endpoint`, `status`, `actor_role`, `latency_ms`.
  - Test phục hồi sự cố: `test_database_incident_and_recovery` chứng minh hệ thống phục hồi mượt mà sau khi DB gặp lỗi.
- **Chưa có:** Exporter ra định dạng Prometheus chuẩn hoặc OpenTelemetry tracing.

---

### B10 — Tích Hợp Hệ Thống & Sẵn Sàng Bàn Giao
- **Trạng thái:** `PARTIAL`
- **Đã có:**
  - Luồng E2E hoàn chỉnh từ Dashboard → Profile sinh viên → Bằng chứng SHAP → Tạo & Duyệt Brief → Ra quyết định can thiệp → Trợ lý AI hoạt động trơn tru với dữ liệu mẫu do `seed-demo` tạo ra.
  - Next.js kết nối trực tiếp với Flask backend qua BFF routes (`/api/predictions/[id]`, `/api/cohorts`, `/api/assistant/chat`).
- **Chưa có:** Để nghiệm thu với tập dữ liệu OULAD thực tế quy mô lớn (32.593 sinh viên), cần thực hiện chạy batch script theo `runbook.md` để sinh ra toàn bộ 33 features và import vào SQLite.

---

## 4. Top 5 Blockers Lớn Nhất Ngăn Demo End-to-End Với Dữ Liệu Thật OULAD

1. **Chưa nạp toàn bộ dữ liệu OULAD thật vào SQLite runtime:** Cơ sở dữ liệu mặc định chỉ có dữ liệu mẫu từ `seed-demo`. Cần chạy script xử lý dữ liệu theo [`docs/runbook.md`](../runbook.md) để xuất bảng dự báo thật từ file `studentInfo.csv`, `studentVle.csv` và `assessments.csv`.
2. **Cấu hình Quota / API Key LLM thật trên môi trường máy chủ:** Hiện tại nếu không có `OPENAI_API_KEY`, hệ thống tự động kích hoạt `rule_template` fallback. Để demo phản hồi AI sinh động bằng LLM thật, cần bổ sung biến môi trường `OPENAI_API_KEY` hợp lệ vào file `.env`.
3. **Phân quyền truy cập Row-Level (Student Scoping):** Backend hiện chỉ phân quyền mức Role (`advisor` vs `admin`). Cần bổ sung kiểm tra xem cố vấn hiện tại có được phân công phụ trách sinh viên `student_id` cụ thể hay không trước khi trả về dữ liệu.
4. **Cơ chế Migration có đánh số phiên bản:** Cần bổ sung script quản lý schema version (như Alembic hoặc bảng `schema_migrations`) để đảm bảo việc cập nhật cấu trúc bảng trong tương lai không làm mất dữ liệu lịch sử can thiệp.
5. **Cổng kiểm tra sức khỏe phụ thuộc (Readiness Probe):** Hiện tại `/health` chỉ kiểm tra kết nối DB; cần bổ sung kiểm tra sự sẵn sàng của file model `.pkl` và LLM provider service.
