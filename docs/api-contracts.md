# API contract v1

`LEARNGUARD_AUTH_MODE=oidc` xác minh access token JWT theo issuer, audience, JWKS signature, `exp`/`iat`/`sub` và role claim `roles` (mặc định cho phép `advisor`/`admin`). Subject phải được provision và active trong `oidc_users`; user inactive nhận `403 account_disabled`, token thiếu/sai/hết hạn nhận `401`, role không đủ nhận `403`. API không tin `X-Actor-ID`/`X-Actor-Role`; audit actor là `sub` đã xác minh. `LEARNGUARD_AUTH_MODE=token` chỉ được dùng local/development, với bearer tokens riêng theo role.

`GET /live` là liveness của process; `GET /ready` kiểm tra DB/schema; `GET /health` giữ tương thích và cùng hành vi readiness. Cả ba không cần token. `401` khi thiếu/sai token, `403` nếu không đúng vai trò, `404` nếu không tìm thấy, `409` khi version stale/trạng thái đã kết thúc, `422` khi vi phạm schema/luật nghiệp vụ. JSON lỗi có `error`, thường có `detail`, và `request_id`; mọi response có `X-Request-ID`. Admin có thể provision/thu hồi subject qua `PUT /api/v1/admin/oidc-users/{subject}` với body `{"active": true|false}`; thao tác được audit. Cấp admin đầu tiên bằng CLI trên host tin cậy: `python -m learnguard.cli set-oidc-user-active --subject '<OIDC_SUB>' --active true`.

| Method | Endpoint | Role | Kết quả |
|---|---|---|---|
| GET | `/api/v1/cohorts/{module%7Cpresentation}/predictions` | advisor/admin | `{items,count}` |
| GET | `/api/v1/cohorts/{cohort_id}/predictions/summary` | advisor/admin | Kết quả phân trang; hỗ trợ `page`, `page_size` (1–100), `risk_only`, `search`, `status`, `sort_by` (`risk_score` hoặc `id_student`) và `sort_dir` (`asc`/`desc`) |
| GET | `/api/v1/risk-predictions/{id}` | advisor/admin | `RiskPrediction` |
| GET | `/api/v1/risk-predictions/{id}/evidence` | advisor/admin | `{prediction_id,items}` |
| POST | `/api/v1/risk-predictions/{id}/advisor-briefs` | advisor/admin | `AdvisorBrief`, idempotent |
| GET | `/api/v1/risk-predictions/{id}/advisor-briefs` | advisor/admin | `AdvisorBrief` |
| POST | `/api/v1/advisor-briefs/{id}/reviews` | advisor/admin | `base_version`, `decision`, `reason`, `edited_text` khi edit |
| POST | `/api/v1/risk-predictions/{id}/case-decisions` | advisor/admin | `disposition`, `reason`, `action_owner` khi intervene |
| GET | `/api/v1/risk-predictions/{id}/case-decisions` | advisor/admin | Lịch sử quyết định |
| POST | `/api/v1/case-decisions/{id}/interventions` | advisor/admin | Tạo hỗ trợ thủ công sau quyết định `intervene` |
| GET | `/api/v1/risk-predictions/{id}/interventions` | advisor/admin | Danh sách hỗ trợ |
| POST | `/api/v1/interventions/{id}/follow-ups` | advisor/admin | Ghi follow-up thủ công |
| GET | `/api/v1/audit-events` | admin | Audit events; `limit` (1–200, mặc định 100), `offset` (mặc định 0) |
| GET | `/api/v1/metrics` | admin | Tổng số theo trạng thái |
| GET | `/api/v1/auth/whoami` | advisor/admin | Subject đã xác minh và role |
| PUT | `/api/v1/admin/oidc-users/{subject}` | admin | Provision, activate hoặc revoke subject OIDC |
| GET | `/api/v1/assistant/threads` | advisor/admin | Thread của actor hiện tại (admin lọc được `?actor_id=`); item có `message_count` |
| POST | `/api/v1/assistant/threads` | advisor/admin | `201` + `{thread_id, title, student_id, created_at}` |
| GET | `/api/v1/assistant/threads/{id}/messages` | advisor/admin | `{thread_id, items, count}`, `created_at` ASC |
| POST | `/api/v1/assistant/threads/{id}/messages` | advisor/admin | Message assistant đã lưu (JSON) hoặc SSE khi `stream=true` |
| POST | `/api/v1/assistant/messages/{id}/feedback` | advisor/admin | `200` + `{status, feedback_id}` |

`RiskPrediction.status` là `READY`, `INSUFFICIENT_DATA` hoặc `PREDICTION_FAILED`. Chỉ `READY` có `risk_score`, `threshold`, `predicted_label`. `AdvisorBrief.status` là `BRIEF_VALIDATED`, `BRIEF_FALLBACK` hoặc `BRIEF_FAILED`. Brief fallback có `generation_method=rule_template` và luôn cần human review. Review brief và quyết định case là hai bản ghi độc lập.

Batch inference chạy qua CLI và được ghi theo idempotency key; HTTP không train/chạy batch model.

## Assistant — hội thoại cố vấn

Mọi endpoint assistant yêu cầu bearer token đã xác thực (`advisor`/`admin`). Quyền truy cập là **theo tài nguyên**: advisor chỉ đọc/ghi thread do chính mình tạo (`assistant_threads.actor_id`), admin đọc/ghi được mọi thread. Thread/message không tồn tại trả `404 not_found`; tồn tại nhưng không thuộc sở hữu trả `403 forbidden` (luôn kèm `request_id`).

### Thread

`POST /api/v1/assistant/threads` — body (mọi field đều tùy chọn):

```json
{"student_id": "555001", "module_code": "AAA", "presentation_code": "2014J", "title": "Tra cứu rủi ro"}
```

`201 Created`:

```json
{"thread_id": "th-1a2b3c4d5e6f", "title": "Tra cứu rủi ro", "student_id": "555001", "created_at": "2026-11-11T12:00:00+00:00"}
```

`GET /api/v1/assistant/threads` trả `{items, count}`. Advisor chỉ thấy thread của mình; admin thấy tất cả (hoặc lọc `?actor_id=`). Item gồm `thread_id`, `actor_id`, `actor_role`, `student_id`, `module_code`, `presentation_code`, `title`, `created_at`, `updated_at`, `status`, `message_count`.

### Message

`GET /api/v1/assistant/threads/{thread_id}/messages` trả **toàn bộ** message của thread, sắp xếp `created_at` ASC:

```json
{
  "thread_id": "th-1a2b3c4d5e6f",
  "count": 2,
  "items": [
    {"message_id": "msg-001", "thread_id": "th-1a2b3c4d5e6f", "sender_role": "user", "content": "Vì sao sinh viên có rủi ro?", "citations": [], "citations_json": "[]", "generation_method": null, "provider_model": null, "latency_ms": null, "validation_status": null, "created_at": "2026-11-11T12:00:00+00:00"},
    {"message_id": "msg-002", "thread_id": "th-1a2b3c4d5e6f", "sender_role": "assistant", "content": "...", "citations": ["ev-..."], "citations_json": "[\"ev-...\"]", "generation_method": "llm", "provider_model": "gemini-...", "latency_ms": 812, "validation_status": "passed", "created_at": "2026-11-11T12:00:02+00:00"}
  ]
}
```

`citations` luôn là mảng (rỗng với message người dùng). `generation_method` là `llm` hoặc `rule_template`. `validation_status` là `passed`, `passed_fallback`, `no_prediction`, `pending` (reply đang được tạo) hoặc `generation_failed` (lỗi ngoài dự kiến trong orchestration); sau khi request kết thúc, `pending` chỉ còn khi phase ghi thứ hai thất bại. `citations_json` được giữ để tương thích client cũ.

`POST /api/v1/assistant/threads/{thread_id}/messages`:

```json
{"content": "Vì sao sinh viên có rủi ro cao?", "context": {"student_id": "555001", "module_code": "AAA", "presentation_code": "2014J"}, "stream": false}
```

- `content` bắt buộc và không được rỗng → nếu vi phạm: `422 invalid_request`, **không** ghi message nào.
- `context` chỉ dùng khi thread chưa có định danh sinh viên (tạo ngầm hoặc điền identity); identity được lưu lại cho các lượt sau.
- `stream: true` hoặc `Accept: text/event-stream` → SSE **true streaming**: từng chunk của provider được chuyển ngay khi provider sinh ra, không đợi toàn bộ câu trả lời.

Event contract (đúng thứ tự frontend đang đọc trong `useAssistantChat.ts`):

| Event | Data | Ý nghĩa |
|---|---|---|
| `metadata` | `{message_id, model, status: "generating"}` | Bắt đầu stream (`message_start`) |
| `token` | `{delta: "..."}` | Một chunk nội dung từ provider |
| `citations` | `{citations: [...]}` | Danh sách evidence id (gửi trước `done`) |
| `done` | `{message_id, latency_ms, generation_method, status, validation_status}` | Stream hoàn tất (`message_complete`) |
| `error` | `{code, message}` | `generation_failed` hoặc `validation_failed`; frontend hiển thị lỗi |

Persistence: message assistant được reserve ở phase A (`pending`), và chỉ được ghi một lần khi stream kết thúc — `passed`, `failed_validation` (guardrails chỉ kiểm tra được sau khi stream xong), `generation_failed` hoặc `interrupted` (client ngắt kết nối). Nếu adapter không hỗ trợ stream thật, backend gửi **một** event `token` chứa toàn bộ câu trả lời đã validate (không giả lập bằng cách cắt nhỏ).
- Response JSON (`200`) là message assistant vừa lưu, cùng schema item ở trên.

### Multi-turn

Backend tự lấy **tối đa 6 message gần nhất đã lưu** của chính thread đó, sắp xếp cũ → mới, loại trừ message hiện tại (không gửi lặp), rồi chuyển cho lớp orchestration dưới dạng `[{"role": "user"|"assistant", "content": "..."}]`. History không bao giờ vượt thread: message của thread khác hoặc của advisor khác không thể lọt vào prompt.

### Transaction boundary

Mỗi lượt hỏi dùng **hai transaction ngắn**; không transaction nào mở trong lúc gọi LLM:

1. **Phase A** — một transaction ghi user message, audit `assistant_query`, đọc prediction + history của thread và **giữ chỗ** message assistant với `validation_status="pending"`.
2. **Generation** — gọi provider khi không còn transaction, connection hay row lock nào. Lỗi ngoài dự kiến của orchestration được thay bằng câu trả lời an toàn (`generation_failed`), không ném 500.
3. **Phase B** — một transaction điền nội dung reply và audit `assistant_response`. Nếu một trong hai write thất bại, cả phase rollback; phase A đã commit vẫn được giữ và thread còn một cặp hỏi–đáp với reply `pending`.

SSE chỉ mở sau khi phase B commit, nên client ngắt kết nối giữa stream không làm mất câu trả lời đã lưu. Request bị từ chối (`401/403/404/422`) không ghi message hay audit nào.

### Lỗi

| Mã | Khi nào |
|---|---|
| `401 authentication_required` | thiếu/sai token |
| `403 forbidden` | thread/message không thuộc advisor đang đăng nhập |
| `404 not_found` | thread/message không tồn tại |
| `422 invalid_request` | `content` thiếu/rỗng hoặc JSON sai schema |
| `503 database_unavailable` | lỗi DB (không lộ chi tiết SQL) |

## Quy tắc ghi lặp và transaction

- Tạo brief là idempotent theo prediction: lần đầu trả `201`, lần sau trả brief hiện hữu với `200`.
- Review dùng optimistic versioning: `base_version` cũ trả `409 stale_version`; sau `approve` hoặc `reject` không nhận thêm review. `edit` tăng version và giữ nguyên lịch sử.
- Case decision là lịch sử quyết định: mỗi lần POST hợp lệ tạo một bản ghi mới. Đây không phải thao tác idempotent; client cần tránh tự retry POST khi response bị mất.
- Mỗi decision `intervene` có thể có nhiều intervention; mỗi intervention có thể có nhiều follow-up. Gửi lại POST tạo bản ghi và audit event mới, vì vậy đây là thao tác ghi lịch sử, không phải retry an toàn.
- Mỗi thay đổi nghiệp vụ và audit event của nó được ghi trong cùng transaction. Nếu một phần thất bại, cả thao tác rollback; transaction đã commit trước đó không bị rollback.
- Audit list có phân trang offset/limit. `audit_events` chỉ được append: trigger PostgreSQL chặn `UPDATE`, `DELETE` và cả `TRUNCATE` (migration `0003_audit_immutability`), còn role runtime chỉ có `SELECT`/`INSERT` trên bảng này. SQLite có trigger chặn `UPDATE`/`DELETE`.

## Lưu trữ và migration

Backend tiếp tục hỗ trợ SQLite cho local/dev. Với PostgreSQL, schema được tạo/nâng cấp bằng Alembic trước khi chạy backend; backend chỉ kiểm tra schema đã có và không tự tạo hoặc sửa schema. `LEARNGUARD_DATABASE_URL` chọn PostgreSQL, còn `LEARNGUARD_DB` tiếp tục chọn file SQLite. PostgreSQL dùng schema `public` cho system data và schema `oulad` cho dữ liệu nguồn; các manifest và dòng OULAD được lưu dạng JSONB. Payload JSON của system tables hiện giữ dạng text để tương thích với contract Python/SQLite.

Role migration sở hữu đối tượng schema và chạy Alembic. Role runtime không sở hữu schema, không có quyền DDL hoặc quyền sửa/xóa audit events; audit được bảo vệ thêm bằng trigger append-only. `schema_migrations` giữ metadata lịch sử SQLite khi import, còn version schema PostgreSQL được theo dõi riêng trong `alembic_version`. Việc cấp quyền role phải hoàn tất trước khi khởi động backend. Trạng thái kết nối PostgreSQL cần được nghiệm thu trên DB đích; việc có adapter/migration trong repository chưa tự chứng minh backup/restore hoặc cutover đã được diễn tập.
