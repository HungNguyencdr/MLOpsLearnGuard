# ADR 0001 Dùng Next.js làm giao diện và BFF

- **Trạng thái:** Đang áp dụng trên `main` tại `8d5d0fd`.
- **Nguồn thiết kế:** `architecture.drawio` và Technical Design Revised mô tả Streamlit Dashboard, review do con người thực hiện.

## Bối cảnh

Thiết kế gốc cần màn hình tổng quan cohort, hồ sơ rủi ro, evidence, review brief và case follow-up. Sơ đồ chọn Streamlit để diễn đạt lớp UI. Bản triển khai hiện có giao diện Next.js với component tách theo chức năng và API routes làm BFF.

## Quyết định hiện tại

`src/web/src/app/` đặt trang và route; `src/web/src/components/` giữ UI nghiệp vụ. Browser gọi Next.js cùng origin; server Next.js gọi Flask `/api/v1`. Flask vẫn là nơi xác thực role, xử lý nghiệp vụ và ghi DB. Các mục tiêu Human-in-the-Loop của sơ đồ được giữ, còn công nghệ UI đã đổi từ Streamlit sang Next.js.

## Hệ quả và kiểm chứng

Thay đổi payload phải đồng bộ kiểu TypeScript, Next.js route và Python API. Các màn hình được kiểm bằng component/E2E mock tests. Quyết định UI không chứng minh BFF đã có đầy đủ enforcement production: `src/web/src/auth.ts` còn token local mặc định và `assertSameOrigin()` trả ngay. Xem [module Web](../modules/web-bff.md) và [ADR 0006](0006-identity-boundaries.md).
