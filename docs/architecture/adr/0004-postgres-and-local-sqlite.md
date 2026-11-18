# ADR 0004 Dùng PostgreSQL trong Compose và SQLite cho local

- **Trạng thái:** Đang áp dụng trên `main`.
- **Nguồn thiết kế:** Technical Design Revised mục 9 đề xuất System DB; draw.io vẽ System DB dùng chung.

## Bối cảnh

Core cần lưu prediction, model/run, brief, case, assistant và audit nhất quán. Dữ liệu OULAD nguồn lớn và cần checksum/truy vết. Local development vẫn cần đường khởi chạy đơn giản; môi trường Compose cần migration và quyền DB tách khỏi runtime.

## Quyết định hiện tại

`LEARNGUARD_DATABASE_URL` chọn PostgreSQL; `LEARNGUARD_DB` chọn file SQLite local. Compose chạy `postgres` và `migrate` trước `backend`; Alembic giữ schema PostgreSQL. Schema `oulad` chứa import/source rows, còn bảng hệ thống trong `public`. `db.py` giữ adapter/truy vấn chung. Audit event ghi cùng transaction nghiệp vụ; PostgreSQL có role runtime giới hạn và trigger chống sửa/xóa audit.

## Hệ quả

Thay schema phải có migration và kiểm thử cả hai adapter khi chức năng hỗ trợ local. Test PostgreSQL/SQLite xác nhận một số contract, còn backup/restore trên DB đích cần diễn tập riêng. Không tự suy ra từ “System DB” trong sơ đồ rằng mọi môi trường có cùng quyền, tính năng SQL hoặc quy trình recovery. Xem [module persistence](../modules/persistence-audit.md).
