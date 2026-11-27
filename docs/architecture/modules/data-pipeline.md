# Nhập OULAD và tạo snapshot

**Ranh giới:** module dữ liệu chuyển OULAD thành feature snapshot tại ngày 27; nó không quyết định risk score. Các điểm bất biến từ Technical Design là prediction unit `(id_student, code_module, code_presentation)`, cửa sổ ngày `0–27` và không dùng `final_result` làm input suy luận. Xem [ADR 0002](../adr/0002-day27-prediction-contract.md).

## Thành phần

| Tệp | Nhiệm vụ |
|---|---|
| `scripts/download_oulad.py` | Tải và giải nén CSV nguồn vào `data/raw/`. |
| `src/learnguard/postgres_data.py` | `import-oulad`: kiểm tra header/checksum, nhập vào `oulad.imports` và `oulad.source_rows`, chống nhập trùng. |
| `src/learnguard/data.py` | Đọc raw CSV hoặc bản đã nhập PostgreSQL; xác định cohort; xây `features_day27.csv` và `data_manifest.json`. |
| `src/learnguard/contracts.py` | Tên feature, cutoff, `StudentKey`, `FeatureSnapshot`. |
| `src/learnguard/cli.py` | Điều phối `import-oulad` và `prepare`, tùy chọn pin dataset version/checksum. |

`data_manifest.json` nối snapshot CSV với fingerprint nguồn, checksum đầu ra và thông tin lưu trữ. Khi `batch-predict`, CLI bắt buộc manifest khớp checksum snapshot, trừ khi dùng `--allow-unverified-source`. Dùng cờ đó làm yếu truy vết và được ghi lại trong model/run manifest; không nên dùng để tuyên bố một bản dự báo đã được xác minh nguồn.

## Luật thời gian và rủi ro

Sinh viên rút vào/trước ngày 27 bị loại khỏi cohort; VLE event và assessment submission sau ngày 27 không được đi vào snapshot. `final_result` tạo nhãn hậu nghiệm cho huấn luyện/đánh giá. Thiết kế gốc phân biệt `event_time` với `available_at`: một sự kiện xảy ra trước cutoff chưa chắc dữ liệu đã có sẵn lúc đó.

Hiện OULAD không có timestamp công bố `assess_cma_avg_score`. Feature này vẫn được dùng, kèm limitation `assessment_score_availability_verified=false`; vì vậy temporal leakage chưa được loại trừ hoàn toàn. Quyết định dùng timestamp khác hoặc huấn luyện lại không có feature đó cần đánh giá model mới. Chi tiết kiểm chứng và giới hạn dữ liệu nằm trong [Data ingestion review](../../data-ml/data-ingestion-review.md).

## Đầu ra và kiểm thử

Đầu ra là snapshot theo `FEATURE_SCHEMA_VERSION`, manifest và rejected/validation errors, không phải prediction. `tests/test_data.py`, `tests/test_dataset_traceability.py`, `tests/test_postgres_oulad.py` kiểm tra join, cutoff, checksum, import lại và truy vết. Các test trên fixture không thay thế đánh giá lại toàn bộ OULAD hoặc kiểm tra availability ngoài dataset.
