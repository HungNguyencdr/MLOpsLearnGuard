# ADR 0002 Dùng prediction unit và snapshot ngày 27

- **Trạng thái:** Đang áp dụng; availability của điểm assessment chưa được chứng minh.
- **Nguồn thiết kế:** Technical Design Revised mục 4, bảng OULAD/cutoff; draw.io có Data Cutoff → Feature Engineering.

## Bối cảnh

Cảnh báo sớm chỉ hữu ích nếu dữ liệu đầu vào có thể quan sát trước khi cố vấn hành động. Đơn vị một sinh viên có thể xuất hiện trong nhiều học phần/kỳ mở lớp, nên chỉ `id_student` không đủ định danh prediction. Outcome `Fail/Withdrawn` hình thành sau cutoff và chỉ được dùng làm nhãn đánh giá/huấn luyện.

## Quyết định hiện tại

Khóa dự báo là `(id_student, code_module, code_presentation)`. `CUTOFF_DAY=27`, VLE và submission được lọc trong ngày 0–27; sinh viên rút vào/trước ngày 27 không thuộc cohort. `data.py` tạo snapshot/manifest có schema và checksum; `ml_service.validate_snapshots()` từ chối sai cutoff, schema, duplicate và feature ngoài allowlist. `batch-predict` yêu cầu manifest khớp CSV trừ khi dùng cờ bypass tường minh.

## Hệ quả và giới hạn

Prediction phải truy được về snapshot, model/run và dataset; dữ liệu sau cutoff không được đi vào inference. Tuy nhiên `assess_cma_avg_score` chưa có timestamp công bố trong OULAD, nên `date_submitted≤27` không bảo đảm giá trị score đã khả dụng ở cutoff. Manifest/response ghi limitation; quyết định huấn luyện lại hoặc tìm nguồn availability cần được chốt trước khi tuyên bố không leakage. Xem [module dữ liệu](../modules/data-pipeline.md) và [rà soát nhập OULAD](../../data-ml/data-ingestion-review.md).
