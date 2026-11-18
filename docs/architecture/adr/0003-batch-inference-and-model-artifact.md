# ADR 0003 Tách training khỏi batch inference qua artifact

- **Trạng thái:** Đang áp dụng; chưa có tự động lấy và promote artifact Kaggle.
- **Nguồn thiết kế:** Technical Design Revised mục 5 và 11; draw.io có Risk Model → SHAP → Orchestrator.

## Bối cảnh

Model cần được huấn luyện/đánh giá riêng với đường phục vụ kết quả. Chạy train hoặc suy luận toàn cohort trong request mở hồ sơ sẽ làm thay đổi độ trễ, khả năng tái lập và ranh giới lỗi. Thiết kế gốc cần model version, threshold và evidence gắn với đúng snapshot.

## Quyết định hiện tại

CLI `prepare` tạo feature snapshot; CLI `batch-predict` gọi `ml_service.py` để tải `model_pipeline.joblib`, suy luận và lưu prediction/evidence. Flask chỉ đọc DB cho request hồ sơ. Adapter là module Python trong process CLI, không phải socket server. Artifact được đóng gói bởi `pyproject.toml`/Dockerfile; version suy ra từ SHA-256. Threshold hiện là hằng `0.4004`. Mọi alias model CLI hiện cùng dùng một pipeline.

## Hệ quả và việc còn thiếu

Đường model mới cần artifact đúng tên, 33 feature/schema/thứ tự, runtime tương thích, threshold và báo cáo đánh giá. Notebook Kaggle hiện xuất `.pkl` tên khác; repo chưa tự tải/kiểm tra/phê duyệt/promote model từ Kaggle. Artifact thiếu hiện kích hoạt mock score có `is_demo=True`; thiết kế gốc yêu cầu abstain/failed cho dữ liệu thật. Không được xem mock là kết quả model được duyệt. Prediction cũ không tự tính lại khi đổi artifact. Xem [module ML](../modules/ml-serving.md).
