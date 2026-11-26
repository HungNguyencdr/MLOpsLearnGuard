# Model artifacts

`artifacts/models/legacy/` giữ bốn pipeline `.pkl` và manifest checksum từ notebook để đối chiếu nghiên cứu bằng `tests/test_pretrained.py`; xem [mô tả model](../docs/data-ml/pretrained-models.md). `batch-predict` không nạp các file này: artifact đang phục vụ là `src/learnguard/model_pipeline.joblib` được đóng gói trong backend.
