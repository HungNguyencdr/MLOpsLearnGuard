# API contract v1

Bearer token từ `.env` cho advisor/admin. `GET /health` không cần token. `401` khi thiếu token, `403` nếu không đúng vai trò, `404` nếu không tìm thấy, `409` khi version stale, `422` khi vi phạm schema/luật nghiệp vụ. Mỗi response có `X-Request-ID`.

| Method | Endpoint | Role | Kết quả |
|---|---|---|---|
| GET | `/api/v1/cohorts/{module%7Cpresentation}/predictions` | advisor/admin | `{items,count}` |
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
| GET | `/api/v1/audit-events` | admin | Audit events |
| GET | `/api/v1/metrics` | admin | Tổng số theo trạng thái |

`RiskPrediction.status` là `READY`, `INSUFFICIENT_DATA` hoặc `PREDICTION_FAILED`. Chỉ `READY` có `risk_score`, `threshold`, `predicted_label`. `AdvisorBrief.status` là `BRIEF_VALIDATED`, `BRIEF_FALLBACK` hoặc `BRIEF_FAILED`. Brief fallback có `generation_method=rule_template` và luôn cần human review. Review brief và quyết định case là hai bản ghi độc lập.

Batch inference chạy qua CLI và được ghi theo idempotency key; HTTP không train/chạy batch model.
