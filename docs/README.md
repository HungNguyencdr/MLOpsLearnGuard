# Tài liệu LearnGuard

Đọc [trạng thái hiện tại](operations/progress.md) trước khi dùng các kế hoạch, báo cáo kiểm tra và tài liệu tham chiếu theo mốc thời gian. Các trang đó ghi lại kết quả tại thời điểm viết, không tự động phản ánh mã nguồn mới nhất.

## Kiến trúc

- [Thiết kế hệ thống](architecture/system-design.md): kiến trúc hiện tại, luồng xử lý và đối chiếu với Technical Design cùng sơ đồ gốc.
- [Cấu trúc dự án](architecture/project-architecture.md): ánh xạ module, component và thư mục tại commit được ghi trong tài liệu.
- [Các module](architecture/modules/README.md): trách nhiệm, giao diện và vị trí mã nguồn.
- [ADR](architecture/adr/README.md): các quyết định và giới hạn triển khai.

## Hợp đồng

- [API](contracts/api-contracts.md): endpoint, vai trò và mã lỗi.
- [Assistant/LLM](contracts/assistant-llm-contract.md): context, citation, fallback và hội thoại.

## Dữ liệu và ML

- [Data dictionary](data-ml/data-dictionary.md): dữ liệu, feature và định danh dataset.
- [Rà soát nhập OULAD/PostgreSQL](data-ml/data-ingestion-review.md): checksum, dataset version, truy vết dự báo và câu hỏi cho product owner.
- [Model card](data-ml/model-card.md): benchmark và giới hạn của các model ngày 27.
- [Thông số và benchmark](data-ml/ML_MODELS_BENCHMARK_AND_SPECIFICATIONS.md): tiền xử lý, chỉ số và so sánh model.
- [Kaggle cho nhóm](data-ml/kaggle-team-setup.md): tạo dataset, chạy notebook, chia sẻ và lấy `.pkl` về repo.
- [Model đang phục vụ](data-ml/pretrained-models.md): pipeline `.joblib`, artifact nghiên cứu `.pkl` và giới hạn.

## Assistant và giao diện

- [Đánh giá LLM](assistant/llm-evaluation.md): tiêu chí kiểm tra brief.
- [Frontend](../src/web/README.md): cách chạy Next.js, cấu hình xác thực và vị trí component. Các lệnh kiểm thử nằm trong [`package.json`](../src/web/package.json).

## Vận hành và kế hoạch

- [Runbook](operations/runbook.md): chuẩn bị dữ liệu và chạy dự báo.
- [Progress](operations/progress.md): trạng thái mã hiện tại và nhật ký kết quả kiểm chứng theo mốc.
- [Decisions](operations/decisions.md): quyết định tạm thời và mục cần chốt.
- [Kế hoạch dự án](planning/LEARNGUARD_MASTER_PROJECT_PLAN.md), [kế hoạch 48 giờ](planning/LEARNGUARD_48H_TEAM_EXECUTION_PLAN.md) và [phân công](planning/tasks/): tài liệu kế hoạch theo thời điểm, không thay thế trạng thái mã nguồn hiện tại.
- [Báo cáo assistant Phase 5](reports/backend-phase-5-ai-02.md): bằng chứng về history, idempotency và giới hạn đồng thời tại thời điểm kiểm tra. Các báo cáo trong `reports/` và `tasks/` là hồ sơ rà soát, cần đối chiếu với [trạng thái hiện tại](operations/progress.md).

## Tài liệu nguồn

Thư mục [reference](reference/) giữ [đề bài](reference/CHỦ%20ĐỀ%204.docx), [sơ đồ kiến trúc](reference/architecture.drawio), [thiết kế kỹ thuật](reference/LEARNGUARD_SYSTEM_ARCHITECTURE_TECHNICAL_DESIGN_REVISED.docx) và [kế hoạch triển khai ban đầu](reference/LEARNGUARD_IMPLEMENTATION_PLAN.md). Kế hoạch ban đầu mô tả UI Streamlit và chỉ dùng làm tham chiếu lịch sử; giao diện hiện hành nằm trong [`src/web`](../src/web/README.md) và [kiến trúc Web/BFF](architecture/modules/web-bff.md).
