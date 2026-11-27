# Model artifacts

`artifacts/models/legacy/` giữ bốn pipeline `.pkl` và manifest checksum từ notebook làm hồ sơ lưu trữ; loader `pretrained.py` và `tests/test_pretrained.py` đã được gỡ nên không còn test nào đọc các file này (xem [mô tả model](../docs/data-ml/pretrained-models.md)). `batch-predict` không nạp chúng: artifact đang phục vụ là `src/learnguard/model_pipeline.joblib` được đóng gói trong backend.
