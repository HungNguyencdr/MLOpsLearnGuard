# Core API và điều phối nghiệp vụ

**Ranh giới:** `src/learnguard/api.py` tạo Flask app, xác thực request, kiểm tra role và thực thi workflow HTTP. Đây là phần gần nhất với “Orchestrator Service” trong [sơ đồ gốc](../../reference/architecture.drawio), nhưng batch ML do CLI chạy riêng. `contracts.py` định nghĩa payload và trạng thái nghiệp vụ; `db.py` đảm nhiệm persistence.

## Nhóm endpoint

| Nhóm | Đường `/api/v1` | Thành phần gọi tiếp |
|---|---|---|
| Cohort và prediction | `/cohorts`, `/cohorts/{id}/predictions`, `/risk-predictions/{id}` | `db.py` liệt kê/đọc prediction. |
| Evidence | `/risk-predictions/{id}/evidence` | `db.py`, snapshot/source mapping. |
| Brief | `/risk-predictions/{id}/advisor-briefs`, `/advisor-briefs/{id}/reviews` | `advisor.py`, `db.py`, contract review. |
| Case | `/risk-predictions/{id}/case-decisions`, `/case-decisions/{id}/interventions`, `/interventions/{id}/follow-ups` | Transaction và audit trong DB. |
| Assistant | `/assistant/threads`, `/assistant/threads/{id}/messages`, `/assistant/messages/{id}/feedback` | `assistant_context.py`, `advisor.py`, `db.py`. |
| Quản trị/quan sát | `/audit-events`, `/metrics`, `/auth/whoami`, `/admin/oidc-users/{subject}` | Role admin/advisor theo route. |

`/live` kiểm tra process, còn `/ready` và `/health` kiểm tra DB/schema. Hợp đồng method, response và mã lỗi chi tiết nằm ở [API contracts](../../contracts/api-contracts.md); bảng trên chỉ dùng để tìm module. API ghi `X-Request-ID` và audit actor từ danh tính backend xác minh. Các thao tác ghi nghiệp vụ và audit đi cùng transaction; lỗi ghi giữa chừng phải rollback.

## Quy tắc điều phối

API đọc prediction và evidence đã được batch lưu, không chạy `predict_rows()` mỗi khi mở hồ sơ. Tạo brief yêu cầu prediction phù hợp, gọi provider hoặc fallback rồi lưu bản có trạng thái rõ ràng. Review brief dùng `base_version` để phát hiện bản stale; một case decision là quyết định riêng và có thể có intervention/follow-up sau đó. `approve` brief không tự tạo `intervene`, còn score cao không tự tạo case decision.

Assistant là workflow khác brief: thread/message/feedback được lưu riêng, context lấy từ prediction và lịch sử hội thoại hợp lệ; phản hồi có đường stream/fallback. Nội dung model/LLM không được dùng để tự thực hiện quyết định học vụ. Xem [module Advisor LLM](advisor-llm.md).

## Giới hạn và kiểm chứng

Thiết kế DOCX đề xuất API scope theo cohort được giao, nhưng việc có role `advisor` không tự chứng minh đã có bảng phân công cohort và enforcement cho từng advisor. Khi dùng dữ liệu thật cần kiểm tra access policy ở route/truy vấn, không suy ra từ sơ đồ. `tests/test_api.py`, `tests/test_assistant_api.py`, `tests/test_assistant_streaming.py`, `tests/test_assistant_transactions.py` kiểm tra các hành vi tương ứng.
