# LearnGuard — Kế hoạch Triển khai Subagent: Backend & Database
> **Nhánh Git (Target Branch):** `feature/assistant-backend`  
> **Nhánh cơ sở (Base Branch):** `frontend`  
> **Phụ trách (Lead):** Công Anh — Backend Engineer  
> **Tài liệu tham chiếu:** [docs/AI_ASSISTANT_PLAN.md](file:///d:/KieuQuy/Documents/LearnGuard/docs/AI_ASSISTANT_PLAN.md), [docs/api-contracts.md](file:///d:/KieuQuy/Documents/LearnGuard/docs/api-contracts.md)

---

## 1. Mục tiêu và Phạm vi (Scope & Objectives)
Phát triển hạ tầng lưu trữ và các API endpoints phục vụ Trợ lý AI (LearnGuard Copilot):
1. **Mở rộng Cơ sở Dữ liệu (SQLite DDL & Data Access):**
   - Thiết kế các bảng: `assistant_threads`, `assistant_messages`, `assistant_feedback`.
   - Viết các hàm DAO (Data Access Object) trong `src/learnguard/db.py` với tính năng cascade delete và indexed lookup.
2. **REST Endpoints & Server-Sent Events (SSE):**
   - Triển khai endpoints quản lý thread: Tạo mới, lấy danh sách, lấy lịch sử tin nhắn.
   - Triển khai endpoint gửi tin nhắn hỗ trợ **Streaming SSE (`text/event-stream`)** để truyền token thời gian thực.
   - Endpoint ghi nhận phản hồi đánh giá (`feedback`) từ Cố vấn.
3. **Audit Logging & Security Middleware:**
   - Kiểm tra Token Advisor / Admin (`Bearer <token>`).
   - Ghi vết mọi truy vấn AI vào bảng `audit_events` (`component="assistant"`).
4. **Viết Kiểm thử Tự động (Backend Unittests):**
   - Viết trọn vẹn bộ test trong `tests/test_assistant_api.py`.

---

## 2. Quy tắc Ranh giới Tệp tin (Strict File Boundaries)

### Tệp tin ĐƯỢC PHÉP tạo mới hoặc chỉnh sửa (Whitelisted Files):
- `src/learnguard/db.py`: Bổ sung DDL tạo bảng và các hàm CRUD cho threads/messages/feedback.
- `src/learnguard/api.py`: Đăng ký các endpoints `/api/v1/assistant/*` và generator SSE.
- `tests/test_assistant_api.py` *(Tạo mới)*: Bộ unit test cho các endpoints và streaming.

### Tệp tin TUYỆT ĐỐI KHÔNG CHẠM (Forbidden Files):
- `src/learnguard/assistant_context.py` *(Thuộc quyền Subagent LLM & AI)*.
- Tất cả các tệp trong `src/web/**` *(Thuộc quyền Subagent Frontend)*.

---

## 3. Thiết kế Cơ sở Dữ liệu (`src/learnguard/db.py`)

### 3.1. DDL Schema Cần Thêm vào `init_db()`
```sql
CREATE TABLE IF NOT EXISTS assistant_threads (
    thread_id TEXT PRIMARY KEY,
    actor_id TEXT NOT NULL,
    actor_role TEXT NOT NULL DEFAULT 'advisor',
    student_id TEXT,
    module_code TEXT,
    presentation_code TEXT,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'ACTIVE'
);

CREATE TABLE IF NOT EXISTS assistant_messages (
    message_id TEXT PRIMARY KEY,
    thread_id TEXT NOT NULL,
    sender_role TEXT NOT NULL, -- 'user', 'assistant', 'system'
    content TEXT NOT NULL,
    citations_json TEXT,       -- JSON Array string, ví dụ: '["ev-vle-01"]'
    generation_method TEXT,    -- 'llm', 'rule_template'
    provider_model TEXT,
    latency_ms INTEGER,
    validation_status TEXT,    -- 'passed', 'fallback', 'error'
    created_at TEXT NOT NULL,
    FOREIGN KEY (thread_id) REFERENCES assistant_threads(thread_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS assistant_feedback (
    feedback_id TEXT PRIMARY KEY,
    message_id TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    rating TEXT NOT NULL,      -- 'THUMBS_UP', 'THUMBS_DOWN'
    category TEXT,
    comment TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (message_id) REFERENCES assistant_messages(message_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_assistant_msg_thread ON assistant_messages(thread_id, created_at);
CREATE INDEX IF NOT EXISTS idx_assistant_thr_actor ON assistant_threads(actor_id, updated_at DESC);
```

### 3.2. Danh mục Hàm CRUD Cần Bổ sung trong `db.py`
- `create_assistant_thread(db_path, thread_id, actor_id, actor_role, student_id, module_code, presentation_code, title)`
- `list_assistant_threads(db_path, actor_id)`
- `get_assistant_thread(db_path, thread_id)`
- `insert_assistant_message(db_path, message_id, thread_id, sender_role, content, citations, generation_method, provider_model, latency_ms, validation_status)`
- `list_assistant_messages(db_path, thread_id)`
- `insert_assistant_feedback(db_path, feedback_id, message_id, actor_id, rating, category, comment)`

---

## 4. Thiết kế API Endpoints (`src/learnguard/api.py`)

### 4.1. `POST /api/v1/assistant/threads`
- **Quyền hạn:** `@roles("advisor", "admin")`
- **Request:**
  ```json
  {
    "student_id": "2065691",
    "module_code": "AAA",
    "presentation_code": "2013J",
    "title": "Tra cứu rủi ro SV 2065691"
  }
  ```
- **Response `201`:** `{"thread_id": "...", "title": "...", "created_at": "..."}`

---

### 4.2. `GET /api/v1/assistant/threads`
- **Quyền hạn:** `@roles("advisor", "admin")`
- **Response `200`:** `{"items": [...], "count": N}`

---

### 4.3. `GET /api/v1/assistant/threads/<thread_id>/messages`
- **Quyền hạn:** `@roles("advisor", "admin")`
- **Response `200`:** `{"thread_id": "...", "items": [...]}`

---

### 4.4. `POST /api/v1/assistant/threads/<thread_id>/messages` (Hỗ trợ SSE Streaming)
- **Quyền hạn:** `@roles("advisor", "admin")`
- **Headers:** Nếu `Accept: text/event-stream` hoặc query param `stream=true`, trả về `Response(stream_with_context(event_stream()), mimetype="text/event-stream")`.
- **Cấu trúc Sự kiện SSE:**
  ```
  event: metadata\ndata: {"message_id": "...", "model": "..."}\n\n
  event: token\ndata: {"delta": "Từ "}\n\n
  event: token\ndata: {"delta": "ngữ cảnh..."}\n\n
  event: citations\ndata: {"citations": ["ev-vle-01"]}\n\n
  event: done\ndata: {"latency_ms": 350, "status": "completed"}\n\n
  ```
- **Xử lý Tách rời (Decoupling):**
  - Nếu module `src.learnguard.assistant_context` đã có sẵn từ Subagent AI, gọi trực tiếp.
  - Nếu chưa có (đang chạy song song), API gọi mock response generator đã định nghĩa để pass tests cục bộ.

---

### 4.5. `POST /api/v1/assistant/messages/<message_id>/feedback`
- **Quyền hạn:** `@roles("advisor", "admin")`
- **Request:** `{"rating": "THUMBS_UP", "comment": "..."}`
- **Response `200`:** `{"status": "recorded", "feedback_id": "..."}`

---

## 5. Kế hoạch Kiểm thử & Bộ Unittests (`tests/test_assistant_api.py`)

Cần viết ít nhất 6 test cases:
1. `test_unauthenticated_assistant_endpoints`: Kiểm tra trả về `401 Unauthorized` nếu thiếu token.
2. `test_create_and_list_threads`: Tạo thread và lấy danh sách thread của advisor.
3. `test_post_message_json`: Gửi câu hỏi nhận JSON thông thường (non-stream).
4. `test_post_message_sse_streaming`: Gửi câu hỏi với `Accept: text/event-stream`, kiểm tra chunks nhận được đầy đủ events `metadata`, `token`, `done`.
5. `test_post_feedback`: Gửi feedback thumbs up/down và đối chiếu trong database.
6. `test_audit_event_logged_on_query`: Xác nhận bản ghi được ghi vào `audit_events`.

---

## 6. Checklist Nghiệm thu trước khi Tạo Pull Request
- [ ] Code tuân thủ quy chuẩn `python -m ruff check src/learnguard/api.py src/learnguard/db.py tests/test_assistant_api.py`.
- [ ] Chạy `python -m unittest tests/test_assistant_api.py` đạt 100% PASS.
- [ ] Đảm bảo tương thích ngược với toàn bộ các endpoints cũ (`python -m unittest discover -s tests -q` đạt PASS).
- [ ] Commit với message chuẩn: `feat(backend): implement assistant threads, sse streaming api and feedback db`.

