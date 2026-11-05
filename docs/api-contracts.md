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

`RiskPrediction.status` là `READY`, `INSUFFICIENT_DATA` hoặc `PREDICTION_FAILED`. Chỉ `READY` có `risk_score`, `threshold`, `predicted_label`. `AdvisorBrief.status` là `BRIEF_VALIDATED`, `BRIEF_FALLBACK` hoặc `BRIEF_FAILED`. Brief fallback có `generation_method=rule_template` và luôn cần human review. Review brief và quyết định case là hai bản ghi độc lập.

Batch inference chạy qua CLI và được ghi theo idempotency key; HTTP không train/chạy batch model.

## Quy tắc ghi lặp và transaction

- Tạo brief là idempotent theo prediction: lần đầu trả `201`, lần sau trả brief hiện hữu với `200`.
- Review dùng optimistic versioning: `base_version` cũ trả `409 stale_version`; sau `approve` hoặc `reject` không nhận thêm review. `edit` tăng version và giữ nguyên lịch sử.
- Case decision là lịch sử quyết định: mỗi lần POST hợp lệ tạo một bản ghi mới. Đây không phải thao tác idempotent; client cần tránh tự retry POST khi response bị mất.
- Mỗi decision `intervene` có thể có nhiều intervention; mỗi intervention có thể có nhiều follow-up. Gửi lại POST tạo bản ghi và audit event mới, vì vậy đây là thao tác ghi lịch sử, không phải retry an toàn.
- Mỗi thay đổi nghiệp vụ và audit event của nó được ghi trong cùng transaction. Nếu một phần thất bại, cả thao tác rollback.
- Audit list có phân trang offset/limit; audit không cho sửa/xóa qua DB trigger.

## Lưu trữ và migration

Backend tiếp tục hỗ trợ SQLite cho local/dev. Với PostgreSQL, schema được tạo/nâng cấp bằng Alembic trước khi chạy backend; backend chỉ kiểm tra schema đã có và không tự tạo hoặc sửa schema. `LEARNGUARD_DATABASE_URL` chọn PostgreSQL, còn `LEARNGUARD_DB` tiếp tục chọn file SQLite. PostgreSQL dùng schema `public` cho system data và schema `oulad` cho dữ liệu nguồn; các manifest và dòng OULAD được lưu dạng JSONB. Payload JSON của system tables hiện giữ dạng text để tương thích với contract Python/SQLite.

Role migration sở hữu đối tượng schema và chạy Alembic. Role runtime không sở hữu schema, không có quyền DDL hoặc quyền sửa/xóa audit events; audit được bảo vệ thêm bằng trigger append-only. `schema_migrations` giữ metadata lịch sử SQLite khi import, còn version schema PostgreSQL được theo dõi riêng trong `alembic_version`. Việc cấp quyền role phải hoàn tất trước khi khởi động backend. Trạng thái kết nối PostgreSQL cần được nghiệm thu trên DB đích; việc có adapter/migration trong repository chưa tự chứng minh backup/restore hoặc cutover đã được diễn tập.
