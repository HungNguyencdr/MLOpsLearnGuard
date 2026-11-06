# LearnGuard — Tasks for Công Anh (Backend, Database & DevOps Lead)

**Mục tiêu:** Củng cố kiến trúc Flask Backend, vá các lỗ hổng bảo mật nghiêm trọng (IDOR, Cross-Student Leakage), đồng bộ dữ liệu OULAD thật sang PostgreSQL Docker, hoàn thiện tầng điều phối (Orchestrator) và kích hoạt kiểm thử PostgreSQL trong CI/CD.

**Phạm vi chính:** `src/learnguard/api.py`, `src/learnguard/db.py`, `compose.yaml`, `scripts/bootstrap_postgres.py`, migrations Alembic, cấu hình Docker/CI và Backend test suite.

> [!IMPORTANT]
> **Quy tắc phân định trách nhiệm:** Công Anh sở hữu toàn bộ logic REST API, xác thực/phân quyền, lược đồ cơ sở dữ liệu (PostgreSQL/SQLite), và hạ tầng Docker/CI. Không can thiệp vào logic Prompt Engine, Citation Validator hay AI Guardrails do Đạt phụ trách.

---

## BE-01 — Vá Lỗ hổng Bảo mật IDOR trên Assistant Threads

**Ưu tiên: P0 — Blocker | Phối hợp: Quý**

**Hiện trạng:** Báo cáo audit phát hiện endpoint lấy và gửi tin nhắn hội thoại (`GET /api/v1/assistant/threads/<thread_id>/messages` và `POST .../messages`) chỉ kiểm tra role `@roles("advisor", "admin")` mà **không kiểm tra quyền sở hữu thread**. Bất kỳ cố vấn nào có token hợp lệ đều có thể đọc trộm hoặc gửi tin nhắn vào thread của cố vấn khác (`src/learnguard/api.py:901-925`).

**Việc cần làm:**
1. Trong hàm `get_thread_messages(thread_id)`:
   - Truy vấn `thread = get_assistant_thread(db, thread_id)`.
   - Nếu `not thread`: trả về `404 Not Found`.
   - Thêm kiểm tra quyền sở hữu tài nguyên (Resource-level Authorization):
     ```python
     if g.actor_role != "admin" and thread.get("actor_id") != g.actor_id:
         return jsonify(error="forbidden", request_id=g.request_id), 403
     ```
2. Trong hàm `send_thread_message(thread_id)`:
   - Nếu thread đã tồn tại và `g.actor_role != "admin"` và `thread.get("actor_id") != g.actor_id`:
     $\rightarrow$ từ chối ngay với mã `403 Forbidden`.
   - Đảm bảo khi tạo mới thread ngầm qua context, luôn gán `actor_id = g.actor_id`.
3. Kiểm tra tương tự đối với endpoint gửi feedback tin nhắn `/api/v1/assistant/messages/<message_id>/feedback`.

**Kiểm thử bắt buộc:**
- Cố vấn A truy cập thread do Cố vấn A tạo $\rightarrow$ `200 OK`.
- Cố vấn B truy cập thread của Cố vấn A $\rightarrow$ `403 Forbidden`.
- Tài khoản Admin truy cập thread của bất kỳ cố vấn nào $\rightarrow$ `200 OK`.
- Truy cập không có token $\rightarrow$ `401 Unauthorized`.

**DONE khi:** Lỗ hổng IDOR bị chặn đứng hoàn toàn; có test case kiểm chứng tự động trong `tests/test_assistant_api.py`.

---

## BE-02 — Loại bỏ Lỗ hổng Cross-Student Prediction Leakage

**Ưu tiên: P0 — Blocker | Phối hợp: Đạt**

**Hiện trạng:** Trong hàm điều phối `_generate_assistant_reply()` tại `src/learnguard/api.py:743-755`, khi không tìm thấy prediction của sinh viên theo `student_id`, Backend thực hiện lệnh SQL:
```python
if not row:
    row = db.execute(
        "SELECT payload_json FROM risk_predictions WHERE status = 'READY' ORDER BY prediction_id DESC LIMIT 1"
    ).fetchone()
```
Sau đó gán đè `pred_data["student_key"]["id_student"] = student_id`. Hành vi mượn dự báo của sinh viên khác này vi phạm nghiêm trọng tính toàn vẹn dữ liệu.

**Việc cần làm:**
1. Xóa bỏ hoàn toàn câu lệnh fallback truy vấn prediction ngẫu nhiên của sinh viên khác.
2. Nếu truy vấn theo `student_id` không có kết quả (`if not row:`):
   - Đặt `pred_data = None`.
   - Không gọi `assistant_context.build_student_assistant_context(pred_data)`.
   - Trả về thông báo chuẩn xác:
     ```python
     content = (
         f"Hiện chưa tìm thấy hồ sơ dự báo rủi ro cho sinh viên {student_id} tại mốc Ngày 27.\n\n"
         "Cố vấn nên liên hệ trực tiếp với sinh viên để nắm bắt tình hình học tập thực tế."
     )
     ```
3. Đảm bảo dữ liệu prediction chỉ được nạp khi khớp chính xác cả 3 trường khóa: `id_student`, `code_module`, `code_presentation`.

**Kiểm thử bắt buộc:**
- Hỏi về một `student_id` không tồn tại trong hệ thống $\rightarrow$ Trả về thông báo chưa có dữ liệu; **tuyệt đối không xuất hiện giá trị SHAP hay điểm rủi ro của sinh viên khác**.
- Hỏi về sinh viên có trong database $\rightarrow$ Trả về đúng prediction và SHAP của chính sinh viên đó.

**DONE khi:** Không có bất kỳ trường hợp nào dữ liệu của sinh viên A bị rò rỉ sang sinh viên B.

---

## BE-03 — Đồng bộ Dữ liệu OULAD thật sang PostgreSQL Docker

**Ưu tiên: P0 — Blocker | Phối hợp: Hùng**

**Hiện trạng:** Dữ liệu thật OULAD (54,989 snapshots, 54,989 predictions, 164,965 risk factors) hiện chỉ nằm trong file SQLite cục bộ `learnguard.db`. Khi teammate kéo mã nguồn về và chạy bằng Docker Compose, container PostgreSQL (port 5433) chưa có dữ liệu, khiến giao diện web không hiển thị được danh sách sinh viên.

**Việc cần làm:**
1. Kiểm tra cấu hình service `postgres` trong `compose.yaml`:
   - Xác nhận cổng ánh xạ ra ngoài host là `5433:5432` hoặc `5432:5432`.
   - Đảm bảo database name `learnguard` và các user `learnguard_migrator`, `learnguard_runtime` được tạo đúng password trong `.env`.
2. Đảm bảo service `migrate` chạy lệnh Alembic `command.upgrade(Config("alembic.ini"), "head")` thành công trên PostgreSQL.
3. Thực thi đồng bộ toàn bộ dữ liệu từ SQLite sang PostgreSQL bằng CLI có sẵn:
   ```bash
   python -m learnguard.cli migrate-sqlite-to-postgres --sqlite-db learnguard.db
   ```
4. Kiểm tra số lượng dòng (Row count verification) trên PostgreSQL:
   - `SELECT count(*) FROM public.risk_predictions;` $\rightarrow$ Đạt **54,989 rows**.
   - `SELECT count(*) FROM public.feature_snapshots;` $\rightarrow$ Đạt **54,989 rows**.
   - `SELECT count(*) FROM public.risk_factors;` $\rightarrow$ Đạt **164,965 rows**.
5. Cập nhật tài liệu hướng dẫn nhanh trong `README.md` để teammate nạp dữ liệu thành công chỉ bằng một lệnh duy nhất.

**DONE khi:** Khởi chạy `docker compose up -d` trên máy sạch, truy cập `http://localhost:5000/api/v1/cohorts` hiển thị đầy đủ danh sách các Cohort OULAD thật.

---

## BE-04 — Cung cấp API Lịch sử Hội thoại & Hỗ trợ Multi-turn

**Ưu tiên: P0/P1 | ACT-05 & ACT-06 | Phối hợp: Đạt + Quý**

**Hiện trạng:** Backend đã có bảng `assistant_threads` và `assistant_messages`, nhưng chưa truyền lịch sử tin nhắn vào hàm sinh câu trả lời, và Frontend chưa gọi API để tải lại tin nhắn khi đổi thread.

**Việc cần làm:**
1. **Phối hợp với Đạt (Truyền Multi-turn Context):**
   - Trong hàm `_generate_assistant_reply(db, thread, user_prompt)`:
   - Đọc tối đa 6 tin nhắn gần nhất thuộc thread này từ database:
     ```python
     messages = list_assistant_messages(db, thread["thread_id"])
     recent_history = [
         {"role": msg["sender_role"], "content": msg["content"]}
         for msg in messages[-6:]
     ]
     ```
   - Truyền `chat_history=recent_history` vào hàm `assistant_context.execute_assistant_turn(ctx, user_prompt, provider, chat_history=recent_history)`.
2. **Phối hợp với Quý (API Contracts cho Frontend):**
   - Đảm bảo `GET /api/v1/assistant/threads/<thread_id>/messages` trả về mảng tin nhắn sắp xếp theo thời gian tăng dần (`created_at ASC`):
     ```json
     {
       "thread_id": "th-abc12345",
       "count": 4,
       "items": [
         {
           "message_id": "msg-001",
           "sender_role": "user",
           "content": "Vì sao SV nguy cơ?",
           "created_at": "2026-11-06T12:00:00Z"
         },
         {
           "message_id": "msg-002",
           "sender_role": "assistant",
           "content": "SV có tương tác VLE thấp...",
           "citations": ["ev-01"],
           "generation_method": "llm",
           "created_at": "2026-11-06T12:00:02Z"
         }
       ]
     }
     ```
   - Hỗ trợ endpoint tạo thread trả về `201 Created` với đầy đủ `thread_id`, `title`, `student_id`, `created_at`.

**DONE khi:** Người dùng gửi câu hỏi Turn 1 $\rightarrow$ Backend lưu message $\rightarrow$ Gửi câu hỏi Turn 2 $\rightarrow$ Backend chuyển Turn 1 cho Đạt xử lý $\rightarrow$ Frontend reload lại thread hiển thị đủ cả 2 lượt hỏi đáp.

---

## BE-05 — Quản lý Giao dịch (Transactions) & Tính Bất biến của Audit

**Ưu tiên: P1 | Phối hợp: Đạt**

**Việc cần làm:**
1. **Transaction Integrity:** Đảm bảo các luồng ghi dữ liệu quan trọng được bọc trong khối transaction an toàn:
   - Khi lưu Advisor Brief Review (Duyệt / Sửa / Từ chối) và cập nhật Case Decision.
   - Khi lưu tin nhắn người dùng và phản hồi của trợ lý ảo.
   - Nếu có lỗi trong quá trình sinh response hoặc ghi audit, transaction phải được `ROLLBACK`, không để lại dữ liệu mồ côi (orphaned records).
2. **Audit Immutability:**
   - Kiểm tra các trigger hoặc ràng buộc trên PostgreSQL đảm bảo bảng `audit_events` là **Append-Only** (nghiêm cấm mọi thao tác `UPDATE` hoặc `DELETE`).
   - Đảm bảo mọi sự kiện AI Generation, User Feedback, và Advisor Review đều ghi nhận đủ: `actor_id`, `actor_role`, `action`, `entity_type`, `entity_id`, `request_id`, `timestamp`.

**DONE khi:** Lệnh `DELETE FROM audit_events` hoặc `UPDATE audit_events` bị cơ sở dữ liệu chặn và báo lỗi; không xảy ra lỗi dữ liệu không nhất quán khi client ngắt kết nối đột ngột.

---

## BE-06 — Kích hoạt PostgreSQL Test Suite trong CI/CD Pipeline

**Ưu tiên: P1 | ACT-13**

**Hiện trạng:** Test case `test_import_is_idempotent_and_readback_matches_the_dataset` trong file `tests/test_postgres_oulad.py` hiện đang bị `skipped` do test suite không tìm thấy biến môi trường `LEARNGUARD_TEST_POSTGRES_URL`.

**Việc cần làm:**
1. Cập nhật file cấu hình GitHub Actions workflow (`.github/workflows/ci.yml`):
   - Thêm service container `postgres:17-alpine` trong job kiểm thử backend.
   - Thiết lập biến môi trường:
     ```yaml
     env:
       LEARNGUARD_TEST_POSTGRES_URL: postgresql://postgres:postgres@localhost:5432/learnguard_test
     ```
2. Viết fixture khởi tạo schema và quyền tạm thời trong `test_postgres_oulad.py` để test chạy tự động mỗi khi có Pull Request hoặc push code lên `main`.
3. Đảm bảo toàn bộ 78 backend tests chạy pass 100% (không có bài test nào bị `skipped`).

**DONE khi:** Pipeline CI trên GitHub Actions chạy xanh 100% cả trên SQLite và PostgreSQL thực tế.

---

## BE-07 — True SSE Streaming Optimization (Có thể hoãn sau Demo)

**Ưu tiên: P2 | ACT-11 | Phối hợp: Đạt + Quý**

**Hiện trạng:** Endpoint SSE hiện tại là **Pseudo-Streaming** (chờ LLM tạo xong 100% câu chữ rồi mới cắt chuỗi bằng khoảng trắng để gửi token mô phỏng).

**Việc cần làm (Sau khi hoàn tất Demo P0/P1):**
1. Nhận generator stream thực tế từ adapter của Đạt (khi Đạt triển khai endpoint streaming của Gemini SDK).
2. Chuyển tiếp trực tiếp từng chunk qua `Response(stream_with_context(generator), mimetype="text/event-stream")`.
3. Bổ sung cơ chế xử lý client ngắt kết nối (`GeneratorExit`), đảm bảo đóng transaction database an toàn.

---

## Thứ tự Triển khai cho Công Anh (Execution Roadmap)

```text
[BƯỚC 1 - LÀM NGAY TRONG 12 GIỜ ĐẦU]
├── 1. Vá lỗ hổng IDOR trong api.py (BE-01).
├── 2. Xóa bỏ Cross-Student Prediction Fallback trong api.py (BE-02).
└── 3. Chạy lệnh nạp dữ liệu SQLite sang PostgreSQL Docker (BE-03).

[BƯỚC 2 - 24 GIỜ TIẾP THEO]
├── 4. Truyền 6 tin nhắn gần nhất vào _generate_assistant_reply cho Đạt (BE-04).
├── 5. Bàn giao API threads/messages chuẩn hóa cho Quý tích hợp giao diện (BE-04).
└── 6. Kiểm tra tính toàn vẹn Transaction & Trigger Audit Immutability (BE-05).

[BƯỚC 3 - TRƯỚC BUỔI NGHIỆM THU]
├── 7. Cấu hình Postgres service trong GitHub Actions CI/CD (BE-06).
└── 8. Phối hợp với toàn đội chạy diễn tập (Dry-Run) kịch bản Demo.
```

---

## Đầu ra Bàn giao Bắt buộc (Deliverables)

- [ ] File `src/learnguard/api.py` đã vá triệt để lỗ hổng IDOR và Cross-student leakage.
- [ ] Cơ sở dữ liệu PostgreSQL Docker chứa đủ **54,989 bản ghi** dự báo OULAD thật.
- [ ] Bộ test case bảo mật tự động trong `tests/test_assistant_api.py` (chứng minh chặn được IDOR và rò rỉ dữ liệu).
- [ ] API contract hoàn chỉnh cho Quý (Frontend) và Đạt (LLM).
- [ ] Pipeline CI chạy pass 100% không còn bài test nào bị `skipped`.

