# LEARNGUARD — KẾ HOẠCH HÀNH ĐỘNG HẬU AUDIT BACKEND (BACKEND ACTION PLAN)

**Dựa trên:** Báo cáo kiểm tra hiện trạng [`BACKEND_AUDIT_REPORT.md`](BACKEND_AUDIT_REPORT.md)  
**Mục tiêu:** Khắc phục triệt để các tồn đọng kỹ thuật, hoàn thiện bảo mật và chuẩn bị dữ liệu thực tế OULAD phục vụ nghiệm thu dự án.  
**Thứ tự ưu tiên:** P0 (Bắt buộc trước demo) → P1 (Hoàn thiện vận hành) → P2 (Tối ưu nâng cao).

---

## 1. Danh sách các vấn đề tồn đọng (Issues Register)

| Issue ID | Hạng mục | Vấn đề phát hiện | Mức độ | Trạng thái hiện tại | Phụ trách (Owner) | Reviewer |
| :--- | :---: | :--- | :---: | :---: | :---: | :---: |
| **BE-ACT-01** | B10 / B03 | Thiếu bộ dữ liệu OULAD thật nạp sẵn trong SQLite production | **P0** | `PARTIAL` | Hùng (ML) / Công Anh | Quý |
| **BE-ACT-02** | B04 | Chưa thiết lập API key OpenAI cho môi trường demo thực tế | **P0** | `PARTIAL` | Đạt (LLM) | Công Anh |
| **BE-ACT-03** | B06 | Thiếu kiểm tra phân quyền Row-Level scoping giữa Cố vấn và Sinh viên | **P1** | `PARTIAL` | Công Anh | Quý |
| **BE-ACT-04** | B01 | Cơ chế schema migration chưa có phiên bản (Versioned Migrations) | **P1** | `PARTIAL` | Công Anh | Hùng |
| **BE-ACT-05** | B09 | Bổ sung readiness probe (`/ready`) kiểm tra model & LLM availability | **P1** | `PARTIAL` | Công Anh | Quý |
| **BE-ACT-06** | B09 | Chuẩn hóa định dạng metric Prometheus cho endpoint `/api/v1/metrics` | **P2** | `MISSING` | Công Anh | Quý |

---

## 2. Kế hoạch triển khai chi tiết từng hành động

### BE-ACT-01: Chạy Pipeline Nạp Dữ Liệu Thực Tế OULAD (Mốc Cutoff 27)
* **Mục tiêu:** Tạo cơ sở dữ liệu SQLite chứa ít nhất 1–2 cohort đầy đủ sinh viên thật từ tập dữ liệu OULAD với 33 đặc trưng và dự báo rủi ro từ model LightGBM.
* **Các bước thực hiện:**
  1. Tải bộ dữ liệu OULAD vào thư mục `data/` (`studentInfo.csv`, `studentRegistration.csv`, `studentVle.csv`, `vle.csv`, `courses.csv`, `studentAssessment.csv`, `assessments.csv`).
  2. Thực thi script tiền xử lý: `python scripts/preprocess_oulad.py --cutoff 27`.
  3. Khởi tạo manifest đặc trưng: `python -m learnguard.cli prepare-data`.
  4. Chạy suy luận batch với model: `python -m learnguard.cli run-predictions --model lgb`.
  5. Nạp vào database: `python -m learnguard.cli import-predictions --path artifacts/predictions_cutoff27.json`.
* **Tiêu chí nghiệm thu (Acceptance Criteria):**
  - Database có tối thiểu 1.000 hồ sơ sinh viên thật thuộc cohort `AAA|2013J` hoặc `BBB|2014J`.
  - Toàn bộ bằng chứng SHAP `risk_factors` liên kết đúng dữ liệu VLE và bài tập thực tế.
  - Không có rò rỉ dữ liệu sau ngày 27 (Data leakage test pass).

---

### BE-ACT-02: Cấu hình Khóa Bí Mật & Quota LLM Cho Trợ Lý AI
* **Mục tiêu:** Đảm bảo Trợ lý AI và tính năng Advisor Brief có thể gọi phản hồi trực tiếp từ mô hình ngôn ngữ lớn (OpenAI GPT-4o-mini / gpt-3.5-turbo) bên cạnh cơ chế fallback an toàn.
* **Các bước thực hiện:**
  1. Bổ sung biến môi trường `OPENAI_API_KEY` và `LEARNGUARD_ASSISTANT_PROVIDER=openai` trong `.env` của máy chủ.
  2. Kiểm tra bộ lọc từ ngữ an toàn và citation validator với các tình huống prompt đa dạng.
  3. Đo lường độ trễ phản hồi SSE streaming trên giao diện Next.js.
* **Tiêu chí nghiệm thu:**
  - AI trả lời có cấu trúc Markdown, trích dẫn chính xác các thẻ `[ev-xxx]`.
  - Khi ngắt kết nối mạng hoặc hết quota, hệ thống tự động fallback về `rule_template` mà không gây treo màn hình (0 crash).

---

### BE-ACT-03: Bổ sung Cơ chế Kiểm Tra Quyền Theo Phạm Vi Cố Vấn (Row-Level Scoping)
* **Mục tiêu:** Đảm bảo Cố vấn A chỉ xem và can thiệp được sinh viên thuộc nhóm do mình phụ trách.
* **Các bước thực hiện:**
  1. Bổ sung bảng liên kết `advisor_assignments (advisor_id, cohort_id, student_id)`.
  2. Bổ sung hàm kiểm tra `assert_advisor_access(db, actor_id, student_id)` trong [`api.py`](../../src/learnguard/api.py).
  3. Thêm test case tiêu cực (Negative tests): Cố vấn thử truy vấn sinh viên ngoài danh sách phân công sẽ nhận mã lỗi `403 Forbidden`.
* **Tiêu chí nghiệm thu:**
  - Viết bổ sung tối thiểu 3 unit test trong `test_api.py` kiểm tra từ chối truy cập 403.

---

### BE-ACT-04: Thiết Lập Bảng Quản Lý Phiên Bản Lược Đồ (`schema_migrations`)
* **Mục tiêu:** Tránh xung đột hoặc mất dữ liệu khi cập nhật cấu trúc database trong tương lai.
* **Các bước thực hiện:**
  1. Bổ sung bảng `schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT)`.
  2. Tách các câu lệnh DDL theo từng tệp di chuyển (`001_initial_schema.sql`, `002_add_assistant_tables.sql`).
  3. Cập nhật hàm `init_db()` để tự động áp dụng các migration chưa chạy theo thứ tự.
* **Tiêu chí nghiệm thu:**
  - Kiểm thử nâng cấp database từ phiên bản cũ lên phiên bản mới không làm mất dữ liệu của các bảng `advisor_reviews` và `case_decisions`.

---

### BE-ACT-05: Bổ sung Endpoint Readiness Probe (`/ready`)
* **Mục tiêu:** Hỗ trợ Docker/Kubernetes kiểm tra toàn diện khả năng phục vụ của dịch vụ trước khi điều hướng traffic.
* **Các bước thực hiện:**
  1. Thêm route `@app.get("/ready")` trong [`api.py`](../../src/learnguard/api.py).
  2. Kiểm tra:
     - Khả năng đọc/ghi SQLite database.
     - Khả năng đọc file mô hình `lgb_model.pkl` và `pretrained_models.json`.
     - Tính hợp lệ của cấu hình provider AI.
  3. Trả về `200 OK` kèm `{"status": "ready", "checks": {...}}` hoặc `503 Service Unavailable`.
* **Tiêu chí nghiệm thu:**
  - Bổ sung test kiểm tra `/ready` trong `test_api.py`.

---

## 3. Lịch trình thực hiện khuyến nghị (Roadmap 48h)

```mermaid
flowchart TD
    A["BE-ACT-01: Chạy Pipeline OULAD Thật"] --> B["BE-ACT-02: Cấu hình LLM Key & Quota"]
    B --> C["System E2E Verification với Dữ Liệu Thật"]
    C --> D["BE-ACT-03: Row-Level Scoping"]
    D --> E["BE-ACT-05: Readiness Probe"]
    E --> F["Nghiệm Thu & Đóng Gói Demo"]
```

| Mốc thời gian | Nội dung công việc | Người phụ trách |
| :--- | :--- | :--- |
| **0h – 12h** | Hoàn thành **BE-ACT-01** (nạp dữ liệu OULAD thật) và **BE-ACT-02** (cấu hình OpenAI API) | Hùng, Đạt, Công Anh |
| **12h – 24h** | Chạy kiểm thử tích hợp E2E giữa Next.js và Flask với dữ liệu OULAD thực | Quý, Công Anh |
| **24h – 36h** | Triển khai **BE-ACT-03** (Row-level scoping) và **BE-ACT-05** (`/ready` probe) | Công Anh |
| **36h – 48h** | Đóng băng mã nguồn, kiểm tra lại toàn bộ test suite CI/CD và chuẩn bị kịch bản demo | Cả nhóm |
