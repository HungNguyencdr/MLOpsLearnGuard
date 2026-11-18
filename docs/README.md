# Tài liệu LearnGuard

## Kiến trúc hệ thống

- [Thiết kế hệ thống](architecture/system-design.md): kiến trúc hiện tại, luồng xử lý và đối chiếu với Technical Design cùng sơ đồ gốc.
- [Các module](architecture/modules/README.md): trách nhiệm, giao diện và vị trí mã nguồn.
- [ADR](architecture/adr/README.md): các quyết định và giới hạn triển khai.

## Kiến trúc và mã nguồn

- [Cấu trúc dự án và kiến trúc](project-architecture.md): ánh xạ module, component và thư mục trên nhánh `main`; sơ đồ cùng các luồng dữ liệu, API và nghiệp vụ.

## Vận hành và hợp đồng

- [API contracts](api-contracts.md): endpoint, vai trò và mã lỗi.
- [Runbook](runbook.md): chuẩn bị dữ liệu và chạy dự báo với model đã cung cấp.
- [Data dictionary](data-dictionary.md): dữ liệu, feature và định danh dataset.
- [Rà soát nhập OULAD/PostgreSQL](data-ingestion-review.md): checksum, dataset version, truy vết dự báo và câu hỏi cho product owner.
- [Model card cũ](model-card.md): kết quả prototype 6 feature.
- [Kaggle cho nhóm](kaggle-team-setup.md): tạo dataset, chạy notebook, chia sẻ và lấy `.pkl` về repo.
- [Engine ML hiện tại](pretrained-models.md): model `.pkl`, threshold và giới hạn.
- [LLM evaluation](llm-evaluation.md): tiêu chí kiểm tra brief.

## Trạng thái và kế hoạch hiện hành

- [Progress](progress.md): kết quả đã kiểm chứng.
- [Decisions](decisions.md): quyết định tạm thời và mục cần chốt.
- [Frontend](frontend/README.md): cách chạy Next.js, kiến trúc giao diện, kế hoạch kiểm thử, trạng thái và kế hoạch triển khai.

## Tài liệu gốc

Thư mục [reference](reference/) giữ [đề bài](reference/CHỦ%20ĐỀ%204.docx), [sơ đồ kiến trúc](reference/architecture.drawio), [thiết kế kỹ thuật](reference/LEARNGUARD_SYSTEM_ARCHITECTURE_TECHNICAL_DESIGN_REVISED.docx) và [kế hoạch triển khai ban đầu](reference/LEARNGUARD_IMPLEMENTATION_PLAN.md). Kế hoạch ban đầu mô tả UI Streamlit và chỉ dùng làm tham chiếu lịch sử; giao diện hiện hành được mô tả trong [tài liệu Frontend](frontend/ui-migration.md).
