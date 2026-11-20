# Danh tính, quyền và ranh giới dữ liệu

**Ranh giới:** backend quyết định request được đọc/ghi tài nguyên nào. `src/learnguard/api.py` xử lý auth/role; `oidc.py` kiểm tra access token JWT. Next.js là BFF nhận tương tác từ browser và chuyển request tới backend. Xem [ADR 0006](../adr/0006-identity-boundaries.md).

## Chế độ xác thực

`LEARNGUARD_AUTH_MODE=token` chỉ được backend cho phép trong local/development; token advisor/admin là hai credential khác nhau. `oidc` xác minh issuer, audience, JWKS signature, thời hạn và role claim; `sub` phải active trong `oidc_users`. Backend lấy actor audit từ danh tính đã xác minh, không tin `X-Actor-ID` hay `X-Actor-Role` của client. Route admin như audit, metrics và provision OIDC user yêu cầu role phù hợp.

`src/web/src/auth.ts` có cấu hình NextAuth/OIDC và session cookie, nhưng trong code hiện tại `backendAccessToken()` lấy `LEARNGUARD_API_TOKEN` hoặc token local mặc định; `assertSameOrigin()` trả về ngay. Vì vậy không mô tả browser→BFF→backend như một biên bảo mật production đã hoàn tất chỉ dựa trên sơ đồ. Cần kiểm tra token forwarding, session expiry, origin/CSRF và TLS trong cấu hình triển khai thực tế. Danh sách advisor được phân công cohort và policy retention cũng chưa được xác nhận bằng sơ đồ hay role đơn thuần.

## Dữ liệu nhạy cảm và audit

Theo Technical Design, dùng pseudonymous ID, không gửi nguyên hồ sơ hoặc secret cho LLM, không log token/raw prompt không cần thiết, và không cho free text nguồn điều khiển system prompt. `X-Request-ID`, actor, action, entity, status và model/prompt version hỗ trợ audit. Các đặc tính bảo mật phải được kiểm chứng bằng test/API config và quyền DB, không suy ra từ tên module.

Đọc tiếp: [API contracts](../../contracts/api-contracts.md), `tests/test_oidc.py`, `tests/test_oidc_api.py`, `tests/test_api.py`, `migrations/versions/0003_audit_immutability.py`.
