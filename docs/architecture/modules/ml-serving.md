# ML batch serving và giải thích

**Ranh giới:** training/thử nghiệm được thực hiện ngoài request API; `src/learnguard/ml_service.py` là adapter suy luận trong process Python, không phải network socket. CLI gọi adapter khi chạy `batch-predict`; Flask chỉ đọc kết quả đã lưu. Xem [ADR 0003](../adr/0003-batch-inference-and-model-artifact.md).

## Input, artifact và output

`cli.py` đọc `data/processed/features_day27.csv`, xác minh `data_manifest.json`, rồi gọi `predict_rows(frame, model_name)`. `validate_snapshots()` kiểm tra khóa định danh, `cutoff_day`, schema version, 33 feature được phép và duplicate prediction unit. Adapter tải `src/learnguard/model_pipeline.joblib`, một pipeline có `preprocessor` và `classifier`, gọi `predict_proba` và áp ngưỡng `0.4004` hiện đặt trong code. Với artifact hiện có, classifier là LightGBM.

Output là `RiskPrediction`: status, score/label/threshold khi sẵn sàng, model version gắn SHA-256 của artifact, snapshot ID và tối đa ba risk factors. SHAP tạo đóng góp theo feature nếu explainer/mapping khả dụng; SHAP mô tả model, không chứng minh nguyên nhân học tập. `db.py` lưu prediction, snapshot, run, model metadata và evidence. Batch dùng idempotency key để tránh chèn trùng cùng model/dataset/schema.

## Ranh giới thay model

Notebook Kaggle trong repo export các `.pkl` riêng, còn adapter mong `model_pipeline.joblib`. Artifact mới phải có 33 feature đúng schema/thứ tự, `predict_proba`, các bước tiền xử lý và classifier tương thích, thư viện runtime phù hợp; threshold cần được chọn/đánh giá cùng model. Chỉ đổi tên file không chứng minh các điều kiện này. Repo chưa có job tự tải, đánh giá, phê duyệt và promote artifact mới từ Kaggle. `model_name` CLI nhận nhiều alias nhưng hiện cùng trỏ tới một pipeline; alias không chọn model LR/RF/XGB độc lập.

Nếu file artifact thiếu, `predict_rows()` hiện tạo score mock có `is_demo=True` để kiểm thử giao diện. Thiết kế gốc yêu cầu abstain/failed thay vì score giả khi phục vụ dữ liệu thật. Đây là khoảng cách cần kiểm soát trước khi dùng môi trường production. `ml.py`, `pretrained.py` và các `.pkl` cũ vẫn nằm trong source để tham chiếu/kiểm thử, nhưng đường CLI chính dùng `ml_service.py`.

`tests/test_ml.py` kiểm tra schema, alias, artifact và response API; `tests/test_pretrained.py` kiểm tra đường legacy. Các test này không thay thế báo cáo Precision/Recall/PR-AUC, calibration, threshold workload và đánh giá theo cohort như Technical Design yêu cầu.
