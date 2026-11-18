# Nhật ký quyết định kiến trúc

ADR ghi một quyết định có thể kiểm tra trong code hoặc một khác biệt giữa thiết kế gốc và bản triển khai. Trạng thái “Đang áp dụng” mô tả lựa chọn hiện tại trên `main` tại commit `8d5d0fd`; không có nghĩa mọi rủi ro hay điều kiện vận hành đã được nghiệm thu. Nguồn gốc là [Technical Design Revised](../../reference/LEARNGUARD_SYSTEM_ARCHITECTURE_TECHNICAL_DESIGN_REVISED.docx) và [architecture.drawio](../../reference/architecture.drawio).

| ADR | Quyết định | Trạng thái |
|---|---|---|
| [0001](0001-nextjs-web-bff.md) | Next.js thay Streamlit trong bản triển khai | Đang áp dụng |
| [0002](0002-day27-prediction-contract.md) | Đơn vị dự báo và snapshot ngày 27 | Đang áp dụng, còn rủi ro availability |
| [0003](0003-batch-inference-and-model-artifact.md) | Train tách khỏi batch serving qua artifact | Đang áp dụng, chưa tự động promote |
| [0004](0004-postgres-and-local-sqlite.md) | PostgreSQL cho Compose, SQLite cho local | Đang áp dụng |
| [0005](0005-human-review-and-llm-fallback.md) | Brief, case decision và fallback tách biệt | Đang áp dụng |
| [0006](0006-identity-boundaries.md) | Backend xác minh quyền; BFF chuyển request | Đang áp dụng với giới hạn frontend |

Khi sửa một quyết định, tạo ADR mới để thay thế và liên kết ADR cũ; không sửa lịch sử cho giống code mới.
