# API contract v1 — LearnGuard Backend

Tài liệu bàn giao Backend → Frontend (Quý). Mọi mô tả dưới đây được đối chiếu với
implementation hiện tại trong `src/learnguard/api.py`, `src/learnguard/db.py` và
`tests/test_api.py`, `tests/test_assistant_api.py`, `tests/test_assistant_streaming.py`.

Base URL local: `http://127.0.0.1:5000`. Mọi response có header `X-Request-ID`
(giá trị này cũng nằm trong body lỗi dưới khóa `request_id`).

---

## 1. Authentication và actor roles

| Chế độ | Cách hoạt động |
|---|---|
| `LEARNGUARD_AUTH_MODE=oidc` (mặc định cho mọi môi trường chia sẻ) | Bearer JWT được xác minh theo issuer, audience, JWKS signature, `exp`/`iat`/`sub` và role claim (mặc định `roles`). Subject phải tồn tại và `active` trong bảng `oidc_users`. |
| `LEARNGUARD_AUTH_MODE=token` | Chỉ dùng local/development. Hai bearer token tĩnh (`LEARNGUARD_ADMIN_TOKEN`, `LEARNGUARD_ADVISOR_TOKEN`), mỗi token ≥ 32 ký tự và phải khác nhau. |

Quy tắc bắt buộc:

- API **không** tin `X-Actor-ID` / `X-Actor-Role`. Actor dùng cho audit luôn là `sub` đã xác minh.
- Vai trò hợp lệ: `advisor`, `admin`. `admin` làm được mọi thứ `advisor` làm, cộng thêm
  `/api/v1/audit-events`, `/api/v1/metrics`, `PUT /api/v1/admin/oidc-users/{subject}`.
- Subject bị thu hồi (`active=false`) → `403 account_disabled` cho mọi request.
- Token thiếu/sai/hết hạn → `401 authentication_required`.
- Vai trò không đủ → `403 forbidden`.
- Admin đầu tiên được cấp bằng CLI trên host tin cậy:
  `python -m learnguard.cli set-oidc-user-active --subject '<OIDC_SUB>' --active true`.

Header chuẩn:

```http
Authorization: Bearer <access token>
Content-Type: application/json
```

## 2. Resource ownership và authorization

| Tài nguyên | Quy tắc |
|---|---|
| Prediction / cohort / brief / case decision / intervention / follow-up | Dùng chung cho mọi advisor và admin (không scope theo người tạo). |
| `assistant_threads`, `assistant_messages`, `assistant_feedback` | **Theo tài nguyên**: advisor chỉ đọc/ghi thread do mình tạo (`assistant_threads.actor_id`); admin đọc/ghi mọi thread. |
| Audit events | Chỉ admin. |

Assistant:

- Thread không tồn tại → `404 not_found`.
- Thread tồn tại nhưng không thuộc caller (và caller không phải admin) → `403 forbidden`.
- Kiểm tra quyền xảy ra **trước** mọi side effect (message, audit, LLM call).

## 3. Endpoint inventory

| Method | Path | Auth | Mục đích |
|---|---|---|---|
| GET | `/live` | none | Liveness của process |
| GET | `/health`, `/ready` | none | Readiness (kiểm tra DB + schema) |
| GET | `/api/v1/auth/whoami` | advisor/admin | `{subject, role}` của caller |
| GET | `/api/v1/cohorts` | advisor/admin | Danh sách cohort |
| GET | `/api/v1/cohorts/{cohort_id}/predictions` | advisor/admin | Toàn bộ prediction của cohort |
| GET | `/api/v1/cohorts/{cohort_id}/predictions/summary` | advisor/admin | Danh sách có phân trang/lọc/sort |
| GET | `/api/v1/risk-predictions/{id}` | advisor/admin | Chi tiết một prediction |
| GET | `/api/v1/risk-predictions/{id}/evidence` | advisor/admin | Giải thích SHAP theo feature |
| POST | `/api/v1/risk-predictions/{id}/advisor-briefs` | advisor/admin | Tạo brief (idempotent) |
| GET | `/api/v1/risk-predictions/{id}/advisor-briefs` | advisor/admin | Đọc brief |
| POST | `/api/v1/advisor-briefs/{id}/reviews` | advisor/admin | Approve / edit / reject |
| POST | `/api/v1/risk-predictions/{id}/case-decisions` | advisor/admin | Ghi quyết định xử lý |
| GET | `/api/v1/risk-predictions/{id}/case-decisions` | advisor/admin | Lịch sử quyết định |
| POST | `/api/v1/case-decisions/{id}/interventions` | advisor/admin | Tạo hỗ trợ sau `intervene` |
| GET | `/api/v1/risk-predictions/{id}/interventions` | advisor/admin | Danh sách hỗ trợ + follow-up |
| POST | `/api/v1/interventions/{id}/follow-ups` | advisor/admin | Ghi follow-up |
| GET | `/api/v1/audit-events` | admin | Audit log (offset/limit) |
| GET | `/api/v1/metrics` | admin | Số liệu tổng hợp |
| PUT | `/api/v1/admin/oidc-users/{subject}` | admin | Provision / revoke subject |
| GET | `/api/v1/assistant/threads` | advisor/admin | Danh sách thread |
| POST | `/api/v1/assistant/threads` | advisor/admin | Tạo thread |
| GET | `/api/v1/assistant/threads/{id}/messages` | advisor/admin | Toàn bộ message của thread |
| POST | `/api/v1/assistant/threads/{id}/messages` | advisor/admin | Gửi message (JSON hoặc SSE) |
| POST | `/api/v1/assistant/messages/{id}/feedback` | advisor/admin | Thumbs up/down |

---

## 4. Health và identity

### GET /live, /health, /ready

Không cần token. `/live` → `{"status":"ok"}`. `/health` và `/ready` kiểm tra
`SELECT 1 FROM risk_predictions LIMIT 1`; DB lỗi → `503 {"status":"unavailable"}`.

### GET /api/v1/auth/whoami

```json
200 {"subject": "auth0|68f...", "role": "advisor"}
```

---

## 5. Cohorts và predictions

### GET /api/v1/cohorts

```json
200 {
  "items": [
    {"cohort_id": "AAA|2014J", "code_module": "AAA", "code_presentation": "2014J",
     "total_count": 348, "ready_count": 348, "high_risk_count": 152,
     "is_demo": false, "model_version": "notebook-lgb-a28d5c11ccc6"}
  ],
  "count": 22
}
```

`cohort_id` có dạng `MODULE|PRESENTATION`; trong URL phải encode `|` thành `%7C`.

### GET /api/v1/cohorts/{cohort_id}/predictions

Trả `{items, count}` với item đầy đủ (payload prediction + `risk_factors`).

### GET /api/v1/cohorts/{cohort_id}/predictions/summary

Query params:

| Param | Giá trị | Mặc định |
|---|---|---|
| `page` | ≥ 1 | `1` |
| `page_size` | 1–100 | `20` |
| `risk_only` | `true/false/1/0/yes/no` | `false` |
| `search` | chuỗi, tìm theo `id_student` | — |
| `status` | `READY`, `INSUFFICIENT_DATA`, `PREDICTION_FAILED` | — |
| `sort_by` | `risk_score`, `id_student` | `risk_score` |
| `sort_dir` | `asc`, `desc` | `desc` |

```json
200 {
  "items": [
    {"prediction_id": "…", "student_key": {"id_student": "555001", "code_module": "AAA",
      "code_presentation": "2014J"}, "risk_score": 0.77, "threshold": 0.4004,
     "predicted_label": 1, "status": "READY", "model_version": "notebook-lgb-…",
     "is_demo": false, "cutoff_day": 27, "has_brief": true,
     "brief_status": "BRIEF_VALIDATED", "latest_case_disposition": "monitor"}
  ],
  "total": 348, "page": 1, "page_size": 20, "total_pages": 18,
  "stats": {"total": 348, "ready_count": 348, "high_risk_count": 152,
            "insufficient_data_count": 0, "failed_count": 0, "is_demo": false}
}
```

Tham số sai → `422 invalid_parameter` kèm `detail`.

### GET /api/v1/risk-predictions/{id}

Trả payload `RiskPrediction` (gồm `student_key`, `risk_score`, `threshold`,
`predicted_label`, `status`, `model_version`, `cutoff_day`, `risk_factors`,
`limitations`, `is_demo`) hoặc `404 not_found`.

`status`: `READY` | `INSUFFICIENT_DATA` | `PREDICTION_FAILED`. Chỉ `READY` có
`risk_score`/`threshold`/`predicted_label`.

### GET /api/v1/risk-predictions/{id}/evidence

```json
200 {
  "prediction_id": "…", "cutoff_day": 27, "count": 3,
  "items": [{
    "evidence_id": "ev-…", "feature": "vle_active_days", "observed_value": 5,
    "shap_value": 0.21, "risk_direction": "increases_risk",
    "source_table": "studentVle + vle", "observation_window": "Ngày 0 đến ngày 27",
    "aggregation": "Tổng hợp tương tác VLE trong 28 ngày đầu",
    "unit": "ngày", "temporal_leakage_warning": null, "source_refs": ["snap-…"]
  }]
}
```

`risk_direction` là `increases_risk` / `decreases_risk`. Với feature `assess_*`,
`temporal_leakage_warning` có thể khác `null`.

Assistant và Advisor Brief chỉ dùng prediction có snapshot đã xác minh: đúng student/module/
presentation, cutoff 27, feature schema hiện hành với đủ 33 feature khác null, evidence có
`source_refs=[snapshot_id]` và `observed_value` khớp snapshot. Snapshot/evidence không hợp lệ
thì Brief trả `422 insufficient_data`; Chat không gọi provider và trả `no_prediction` với
citations rỗng. Kiểm tra này xác minh metadata snapshot, không chứng minh timestamp của từng
bản ghi nguồn TMA/VLE; hiện backend không có timestamp/window cấp nguồn để xác minh độc lập.

---

## 6. Advisor brief và review

### POST /api/v1/risk-predictions/{id}/advisor-briefs

Không có body. Idempotent theo `prediction_id`.

- `201` khi tạo mới, `200` khi brief đã tồn tại.
- `404 not_found` nếu prediction không tồn tại.
- `422 invalid_request` nếu prediction không `READY`.
- Không giữ transaction trong lúc gọi provider; race tạo đồng thời được xử lý bằng
  unique constraint (request thua nhận `200` brief hiện hữu).

Response (rút gọn):

```json
201 {
  "brief_id": "brief-…", "prediction_id": "…", "status": "BRIEF_VALIDATED",
  "summary": "…", "observations": [{"feature": "vle_active_days", "…": "…"}],
  "uncertainties": ["…"], "suggested_support_options": ["…"],
  "requires_human_review": true, "prompt_version": "…", "guidelines_version": "…",
  "generation_method": "llm", "version": 1, "provider_model": "gemini-…",
  "latency_ms": 812, "validation_status": "passed"
}
```

`status`: `BRIEF_VALIDATED` | `BRIEF_FALLBACK` | `BRIEF_FAILED`.
`generation_method`: `llm` | `rule_template`. `requires_human_review` luôn `true`.

### GET /api/v1/risk-predictions/{id}/advisor-briefs

Brief kèm `version` hiện tại, hoặc `404 not_found`.

### POST /api/v1/advisor-briefs/{id}/reviews

```json
{"base_version": 1, "decision": "edit", "reason": "Cần nêu rõ hơn giới hạn dự báo",
 "edited_text": "Bản đã chỉnh"}
```

- `decision`: `approve` | `edit` | `reject`.
- `reason` bắt buộc, không được rỗng.
- `edited_text` bắt buộc khi `decision="edit"`.

```json
201 {"review_id": "review-…", "decision": "edit", "version": 2}
```

| Mã | Trường hợp |
|---|---|
| `404 not_found` | brief không tồn tại |
| `409 stale_version` (+ `current_version`) | `base_version` không khớp version hiện tại |
| `409 review_already_final` | brief đã có review `approve`/`reject` trước đó |
| `422 invalid_request` | sai `decision`, thiếu `reason`, `edit` thiếu `edited_text` |

Review và audit `brief.reviewed` được ghi trong **cùng một transaction**; audit lỗi →
`503 database_unavailable` và review không được tạo, version không tăng.

---

## 7. Case decision, intervention, follow-up

### POST /api/v1/risk-predictions/{id}/case-decisions

```json
{"disposition": "intervene", "reason": "Cần hỗ trợ sớm",
 "action_owner": "advisor-01", "follow_up_day": "day-35"}
```

- `disposition`: `intervene` | `monitor` | `dismiss`.
- `reason` bắt buộc. `action_owner` bắt buộc khi `intervene`. `follow_up_day` là chuỗi tự do.
- Mỗi POST hợp lệ tạo **một bản ghi lịch sử mới** (không idempotent).

```json
201 {"decision_id": "case-…", "disposition": "intervene"}
```

`404 not_found` nếu prediction không tồn tại. Audit `case.decided` ghi cùng transaction,
kèm `previous_status` (`unreviewed` nếu chưa có) và `new_status=disposition`.

### GET /api/v1/risk-predictions/{id}/case-decisions

`200 {"items": [...]}` sắp `created_at DESC`; `404` nếu prediction không tồn tại.

### POST /api/v1/case-decisions/{id}/interventions

```json
{"action": "Offer office hours", "owner": "advisor-01"}
```

```json
201 {"intervention_id": "int-…", "status": "planned"}
```

`404 not_found` nếu decision không tồn tại; `422 invalid_request` nếu disposition
không phải `intervene`.

### GET /api/v1/risk-predictions/{id}/interventions

`200 {"items": [{"intervention_id": "…", "decision_id": "…", "action": "…",
"status": "planned", "owner": "…", "created_at": "…", "follow_ups": [...]}]}`.
`404` nếu prediction không tồn tại.

### POST /api/v1/interventions/{id}/follow-ups

```json
{"note": "Đã liên hệ, hẹn gặp tuần sau"}
```

```json
201 {"follow_up_id": "follow-…"}
```

`404 not_found` nếu intervention không tồn tại; `422` nếu `note` thiếu/rỗng.

---

## 8. Audit và metrics (admin)

### GET /api/v1/audit-events

| Param | Giá trị | Mặc định |
|---|---|---|
| `limit` | 1–200 | 100 |
| `offset` | ≥ 0 | 0 |

```json
200 {"items": [{"event_id": "…", "timestamp": "…", "actor_id": "…",
  "actor_role": "advisor", "action": "case.decided", "entity_type": "risk_prediction",
  "entity_id": "…", "previous_status": "unreviewed", "new_status": "intervene",
  "model_version": "…", "prompt_version": null, "request_id": "…",
  "guidelines_version": null}],
  "limit": 100, "offset": 0}
```

Sắp `timestamp DESC, event_id DESC`. Tham số sai → `422 invalid_parameter`.

`audit_events` là append-only: PostgreSQL chặn `UPDATE`/`DELETE`/`TRUNCATE` bằng trigger;
SQLite chặn `UPDATE`/`DELETE`. Không có endpoint sửa/xoá audit.

### GET /api/v1/metrics

```json
200 {"predictions": {"READY": 27553},
     "briefs": {"BRIEF_VALIDATED": 12, "BRIEF_FALLBACK": 3},
     "reviews": {"approve": 8, "edit": 2, "reject": 1},
     "brief_fallback_rate": 0.2,
     "brief_latency_ms_p50": 780,
     "brief_latency_ms_p95": 1450}
```

### PUT /api/v1/admin/oidc-users/{subject}

```json
{"active": false}
```

```json
200 {"subject": "auth0|68f...", "active": false}
```

`active` phải là boolean; subject rỗng hoặc > 255 ký tự → `422`. Thao tác được audit
(`oidc_user_status.updated`) trong cùng transaction.

---

## 9. Assistant — thread và message

Mọi endpoint dưới đây yêu cầu token `advisor`/`admin` và tuân quy tắc ownership ở mục 2.

### POST /api/v1/assistant/threads

Body (mọi field tùy chọn):

```json
{"student_id": "555001", "module_code": "AAA", "presentation_code": "2014J",
 "title": "Tra cứu rủi ro"}
```

```json
201 {"thread_id": "th-1a2b3c4d5e6f", "title": "Tra cứu rủi ro",
     "student_id": "555001", "created_at": "2026-11-12T07:30:00+00:00"}
```

Nếu không có `title`, backend tự sinh từ `student_id`/module/presentation.
`student_id` + `module_code` + `presentation_code` được lưu vào thread và dùng cho mọi
lượt sau (không đổi giữa các lượt).

### GET /api/v1/assistant/threads

`200 {"items": [...], "count": N}`. Advisor chỉ thấy thread của mình; admin thấy tất cả
hoặc lọc `?actor_id=`. Item gồm `thread_id`, `actor_id`, `actor_role`, `student_id`,
`module_code`, `presentation_code`, `title`, `created_at`, `updated_at`, `status`,
`message_count`.

### GET /api/v1/assistant/threads/{thread_id}/messages

Trả **toàn bộ** message của thread, `created_at ASC` (không phân trang):

```json
200 {
  "thread_id": "th-1a2b3c4d5e6f",
  "count": 2,
  "items": [
    {"message_id": "msg-u1", "thread_id": "th-1a2b3c4d5e6f", "sender_role": "user",
     "content": "Vì sao sinh viên này rủi ro cao?", "citations": [],
     "citations_json": null, "generation_method": null, "provider_model": null,
     "latency_ms": null, "validation_status": null,
     "created_at": "2026-11-12T07:30:00+00:00"},
    {"message_id": "msg-a1", "thread_id": "th-1a2b3c4d5e6f", "sender_role": "assistant",
     "content": "…", "citations": ["ev-…"], "citations_json": "[\"ev-…\"]",
     "generation_method": "llm", "provider_model": "gemini-…", "latency_ms": 812,
     "validation_status": "passed", "created_at": "2026-11-12T07:30:02+00:00"}
  ]
}
```

- `citations` luôn là mảng (rỗng với message user).
- `generation_method`: `llm` | `rule_template` | `null` (message user).
- `validation_status`: `passed`, `passed_fallback`, `no_prediction`,
  `generation_failed`, `failed_validation` (streaming), `interrupted` (client ngắt),
  `pending` (reply đang tạo hoặc phase B thất bại).
- `citations_json` giữ để tương thích client cũ; **không** cần đọc.
- Thread mới: `{"thread_id": "...", "items": [], "count": 0}`.

### POST /api/v1/assistant/threads/{thread_id}/messages

```json
{"content": "Vì sao sinh viên này rủi ro cao?",
 "context": {"student_id": "555001", "module_code": "AAA", "presentation_code": "2014J"},
 "stream": false,
 "idempotency_key": "client-generated-key-..."}
```

- `content` bắt buộc, không rỗng → nếu vi phạm `422 invalid_request`, **không** ghi gì.
- `context` chỉ dùng khi thread chưa có identity (tạo ngầm thread hoặc điền identity).
- `idempotency_key` tùy chọn, chuỗi 8–200 ký tự. Giữ nguyên khóa khi retry cùng một lượt;
  khóa cùng nội dung trả lại cùng assistant message (JSON hoặc SSE), khóa đang chạy trả `409
  request_in_progress`, khóa dùng lại với nội dung khác trả `409 idempotency_key_reused`.
- Thread gắn cố định với một sinh viên. Lượt hỏi nhắm tới sinh viên khác trả `409
  student_scope_mismatch` trước khi ghi message/audit hoặc gọi provider; hãy tạo thread mới.
- Nếu thread chưa tồn tại, POST sẽ tự tạo thread với `actor_id` của caller.
- `stream: true` hoặc `Accept: text/event-stream` → SSE (mục 10).

Response JSON (`200`) là message assistant vừa lưu, cùng schema item ở trên.

### POST /api/v1/assistant/messages/{message_id}/feedback

```json
{"rating": "THUMBS_UP", "category": "grounding", "comment": "Bằng chứng rõ"}
```

```json
200 {"status": "recorded", "feedback_id": "fb-…"}
```

`rating`: `THUMBS_UP` | `THUMBS_DOWN` (bắt buộc, giá trị khác → `422 invalid_request`).
`category`, `comment` tùy chọn. Message không tồn tại → `404 not_found`;
message thuộc thread của advisor khác → `403 forbidden`; audit `assistant_feedback`
ghi cùng transaction.

---

## 10. SSE event contract (assistant streaming)

Kích hoạt bằng `"stream": true` hoặc `Accept: text/event-stream`. Response
`Content-Type: text/event-stream`, `Cache-Control: no-cache`,
`X-Accel-Buffering: no`.

| Event | Data | Khi nào |
|---|---|---|
| `metadata` | `{"message_id", "status": "generating"}` | Ngay khi mở stream; không tiết lộ model metadata |
| `token` | `{"delta": "..."}` | Một event chứa nội dung đã validate; không gửi chunk thô từ provider |
| `error` | `{"code": "validation_failed"\|"generation_failed", "message": "..."}` | Guardrail phát hiện sau khi buffer xong, hoặc provider/orchestration lỗi |
| `citations` | `{"citations": ["ev-..."]}` | Sau nội dung đã validate, trước `done` (không gửi trong nhánh lỗi generation) |
| `done` | `{"message_id", "latency_ms", "generation_method", "status": "completed"\|"failed", "validation_status"?}` | Kết thúc stream; `validation_status` chỉ có khi `status="completed"` |

Thứ tự:

- Thành công: `metadata` → `token` → `citations` → `done`.
- Validation thất bại: `metadata` → `error` → `token` (safe fallback) → `citations` → `done` với
  `validation_status="failed_validation"`. Nội dung LLM bị từ chối không được gửi hoặc lưu.
- Lỗi generation: `metadata` → `error` → `done` với `status="failed"`, `generation_method="rule_template"`.
  Backend lưu câu trả lời an toàn; không gửi phần output provider sinh dở.
- Backend buffer, validate và persist nội dung trước khi phát `token`. Client ngắt kết nối sau
  đó có thể không nhận `done`, nhưng message đã lưu với trạng thái kiểm định thực tế.
- Adapter không hỗ trợ stream thật (`configured_assistant_stream_provider()` trả `None`):
  gửi đúng **một** event `token` chứa toàn bộ câu trả lời đã validate/fallback.

Frontend hiện đọc các event này trong `src/web/src/hooks/useAssistantChat.ts` (nhánh
`event:` → `token`/`citations`/`done`/`metadata`/`error`) và chấp nhận `citations` là mảng
string (backend) hoặc mảng object có `evidence_id` (mock). Giữ nguyên tên event khi refactor.

Compatibility note: `metadata.model` đã bị bỏ vì là thông tin cấu hình nội bộ; repository
frontend hiện không đọc trường này. Client ngoài repository nếu phụ thuộc vào `metadata.model`
cần bỏ dependency. `token.delta` vẫn giữ schema cũ, nhưng chỉ đến sau khi generation hoàn tất,
được validate và persist; client không còn nhận token tăng dần.

---

## 11. Multi-turn và transaction boundary

- Backend tự lấy **tối đa 6 message gần nhất đã lưu** của đúng thread, ASC, loại message
  hiện tại và loại reply `pending`; dạng `[{"role": "user"|"assistant", "content": "..."}]`.
- Không có history từ thread khác hoặc actor khác.
- History được đánh dấu là dữ liệu không đáng tin trong user prompt; không thể thay thế
  prediction/evidence của lượt hiện tại. Output citations luôn được kiểm lại với evidence hiện tại.
- Prompt window dùng estimator dự phòng `UTF-8 bytes / 3`, không phải tokenizer provider chính xác:
  tổng input tối đa 10,000 token ước lượng, dành tối đa 2,000 cho system, 5,000 cho lượt hiện
  tại, 1,500 cho history, 1,000 cho output và 500 safety margin. History ưu tiên message gần nhất;
  chỉ giữ nguyên message đầy đủ, bỏ message cũ nếu vượt ngân sách. Lượt hiện tại quá ngân sách
  thì provider không được gọi và backend trả safe fallback.
- Conversation được khóa theo advisor và student. Đổi sang student khác trong thread bị từ chối;
  tạo thread mới để bắt đầu scope khác.
- Mỗi lượt dùng hai transaction ngắn:
  1. **Phase A** — ghi user message + audit `assistant_query` + reserve reply `pending`.
  2. **Generation** — gọi provider khi không còn transaction/connection/row lock.
  3. **Phase B** — điền reply + audit `assistant_response`.
- `assistant_response` ghi phiên bản Chat Prompt trong `audit_events.prompt_version`;
  message/HTTP response giữ nguyên schema hiện tại. Advisor Brief trả và audit phiên bản
  `advisor-v1` qua `prompt_version` hiện hữu.
- Phase B lỗi → `503 database_unavailable`; phase A vẫn commit (thread giữ cặp hỏi–đáp với
  reply `pending`, không có nội dung dở dang). Hiện **chưa có** cơ chế tự retry reply `pending`.
- Request bị từ chối (`401/403/404/422`) không ghi message hay audit.

## 12. HTTP status codes và error format

Mọi lỗi trả JSON:

```json
{"error": "invalid_request", "detail": "unknown fields: foo", "request_id": "…"}
```

| Mã | `error` | Khi nào |
|---|---|---|
| `400` | `malformed_json` | Body không phải JSON hợp lệ |
| `401` | `authentication_required` | Thiếu/sai/hết hạn token |
| `403` | `forbidden` | Không đủ quyền hoặc không sở hữu tài nguyên |
| `403` | `account_disabled` | Subject OIDC đã bị thu hồi |
| `404` | `not_found` | Tài nguyên không tồn tại |
| `405` | `method_not_allowed` | Sai method |
| `409` | `stale_version` / `review_already_final` | Xung đột version hoặc review đã chốt |
| `409` | `request_in_progress` | Request trùng đang chạy hoặc thread đang xử lý lượt khác trong API process |
| `409` | `idempotency_key_reused` | Cùng khóa idempotency nhưng payload message khác |
| `409` | `student_scope_mismatch` | Lượt hỏi đổi student trong conversation đã gắn identity |
| `413` | `payload_too_large` | Body JSON vượt `LEARNGUARD_MAX_BODY_BYTES` (mặc định 1 MiB) |
| `422` | `invalid_request` / `invalid_parameter` | Vi phạm schema, luật nghiệp vụ, hoặc query param sai |
| `503` | `database_unavailable` | Lỗi DB (không lộ chi tiết SQL) |

`detail` chỉ có ở một số lỗi (`invalid_request`, `invalid_parameter`). `request_id`
luôn có và trùng header `X-Request-ID`.

Ngoài trần body, từng trường văn bản có giới hạn riêng (`FIELD_LIMITS` trong `api.py`, tính theo
ký tự): `title` 200, `content` 8000, `reason` 2000, `note` 2000, `edited_text` 20000,
`comment` 1000, `action` 500, `owner`/`action_owner` 200, `student_id` 32 (kể cả trong
`context` của message), `module_code`/`presentation_code` 16, `follow_up_day` 32, `category` 64.
Vượt giới hạn → `422 invalid_request` với `detail` nêu tên trường và giới hạn.

## 13. Pagination và ordering

| Endpoint | Cách phân trang | Ordering |
|---|---|---|
| `/cohorts/{id}/predictions/summary` | `page` + `page_size`, trả `total`, `total_pages`, `stats` | `sort_by` + `sort_dir`, tie-break `prediction_id ASC` |
| `/audit-events` | `limit` + `offset`, trả `limit`, `offset` | `timestamp DESC, event_id DESC` |
| `/assistant/threads/{id}/messages` | Không phân trang (toàn bộ thread) | `created_at ASC` |
| `/risk-predictions/{id}/case-decisions` | Không phân trang | `created_at DESC` |
| `/risk-predictions/{id}/interventions` | Không phân trang | `created_at DESC` |

---

## 14. Checklist review — Quý (Frontend)

- [ ] Dùng `Authorization: Bearer` cho mọi endpoint trừ `/live`, `/health`, `/ready`.
- [ ] Xử lý `401` (đăng nhập lại) và `403 account_disabled` (thu hồi quyền) riêng biệt.
- [ ] Encode `|` trong `cohort_id` thành `%7C`.
- [ ] Dùng `page/page_size/sort_by/sort_dir/risk_only/search/status` thay vì tự lọc client.
- [ ] Hiển thị `stats` từ response summary, không tự tính.
- [ ] Với message user: `generation_method=null`, `citations=[]` → không render badge/citation.
- [ ] `validation_status="pending"` → trạng thái đang tạo/lỗi tạm, không phải lỗi vĩnh viễn.
- [ ] `validation_status="generation_failed"` → câu trả lời an toàn, không phải lỗi mạng.
- [ ] SSE: đọc `metadata`, `token`, `citations`, `done`; xử lý `error`; không giả định luôn có `done`.
- [ ] Không tự retry POST case-decision / intervention / follow-up (tạo bản ghi lịch sử mới).
- [ ] Gửi `base_version` khi review brief và xử lý `409 stale_version` bằng cách reload.
- [ ] Không đọc `citations_json` (legacy).

## 15. Checklist review — Backend (implementation khớp docs)

- [ ] Chạy `python -m unittest discover -s tests` và xác nhận toàn bộ pass.
- [ ] Chạy với PostgreSQL tạm (`LEARNGUARD_TEST_POSTGRES_URL`) để bao gồm integration tests.
- [ ] Xác nhận mọi thay đổi endpoint đều cập nhật bảng inventory (mục 3).
- [ ] Xác nhận error code mới được thêm vào bảng mục 12.
- [ ] Xác nhận SSE event mới được thêm vào bảng mục 10 **và** frontend đã đọc.
- [ ] Xác nhận thay đổi audit action được ghi trong tài liệu LLM/audit nếu liên quan.
