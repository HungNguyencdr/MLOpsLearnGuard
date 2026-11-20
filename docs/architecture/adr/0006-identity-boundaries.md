# ADR 0006 Đặt phân quyền nghiệp vụ tại backend

- **Trạng thái:** Backend có hai auth mode; BFF production boundary còn cần hoàn thiện/kiểm chứng.
- **Nguồn thiết kế:** Technical Design Revised mục 10 và 12 đề xuất REST, RBAC, privacy và audit; sơ đồ không quy định protocol auth.

## Bối cảnh

UI và LLM không được tự quyết định quyền xem dữ liệu sinh viên. Request có thể đến qua Next.js hoặc trực tiếp tới Flask; header actor do client tự đặt không phải bằng chứng danh tính. Cần một nơi kiểm tra role trước khi đọc/ghi DB và lưu actor audit đáng tin.

## Quyết định hiện tại

Flask có `token` mode chỉ cho local/development và `oidc` mode xác minh JWT issuer/audience/JWKS/expiry/role. `sub` phải active trong `oidc_users`; API lấy actor từ kết quả xác minh. Next.js làm BFF/proxy, không trực tiếp truy cập DB. Route admin cần role admin; các thao tác cố vấn cần role phù hợp.

## Hệ quả và khoảng cách

`src/web/src/auth.ts` hiện có token local mặc định trong `backendAccessToken()` và `assertSameOrigin()` không kiểm tra. Vì vậy không mô tả access token forwarding/session/origin production như đã bảo đảm. Cũng cần xác nhận policy advisor→cohort cụ thể, TLS ingress, retention và secret handling trên môi trường đích. Xem [module identity](../modules/identity-security.md) và [API contracts](../../contracts/api-contracts.md).
