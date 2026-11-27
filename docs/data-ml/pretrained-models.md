# Model ML đang phục vụ và artifact nghiên cứu

Đường vận hành là `cli.py` → `ml_service.py` → **một** `src/learnguard/model_pipeline.joblib`. Artifact hiện chứa preprocessing và LightGBM, nhận 33 feature. `batch-predict` không nhận `--model` và không chọn LR/RF/XGB. `score-model` chấm CSV độc lập bằng chính artifact này; `inspect-model` cho biết tên, checksum, version và trạng thái hiện diện. Nếu file thiếu, các lệnh suy luận dừng với `FileNotFoundError` và không sinh score. `seed-demo` tạo bản ghi tổng hợp theo đường riêng.

Threshold vận hành hiện đặt cố định là `0.4004` trong adapter. `batch-predict` **bắt buộc** có `data_manifest.json` cùng thư mục và khớp `output_sha256` của CSV; chỉ dùng `--allow-unverified-source` cho tình huống đặc biệt, khi đó run được ghi là không pin dataset. Mỗi run ghi model version/hash/threshold, checksum CSV inference, schema/cutoff, nguồn dữ liệu và thời gian bắt đầu. **Checksum dataset của run là checksum snapshot CSV đầu vào inference, không phải checksum training dataset.** Chi tiết truy vết ở [rà soát nhập liệu](data-ingestion-review.md).

`snapshot_id` phụ thuộc fingerprint nguồn để phân biệt snapshot của cùng sinh viên giữa các phiên bản dữ liệu. Cùng model + cùng CSV + cùng schema là một lần nhập duy nhất: retry với idempotency key khác trả `Already imported` thay vì tạo run trùng. `RiskPrediction` và top 3 feature có SHAP trị tuyệt đối lớn nhất dùng các dự báo đó; SHAP thể hiện đóng góp của model, không chứng minh nguyên nhân. Không chạy `train` trong ứng dụng.

Các `.pkl` cũ (`lgb`, `lr`, `rf`, `xgb`) và `pretrained_models.json` nằm tại `artifacts/models/legacy/` như hồ sơ lưu trữ của notebook; `pretrained.py` và `tests/test_pretrained.py` từng dùng để tái lập kết quả nay đã được gỡ, nên **không còn đường nào trong repo nạp các `.pkl` này** và CLI vận hành cũng không dùng. Đối chiếu trên test split theo dòng notebook (4.133 mẫu) từng cho LightGBM F1 `0.6928`, PR-AUC `0.7515`; LR F1 `0.6633`, PR-AUC `0.6983`. Đây là kết quả nghiên cứu của artifact `.pkl`, không tự chứng minh chất lượng của `.joblib` đang phục vụ hoặc tính phù hợp cho pilot. Cần đánh giá artifact phục vụ trên đúng cohort và threshold trước khi sử dụng thật.

```powershell
python -m learnguard.cli prepare
python -m learnguard.cli batch-predict
python -m learnguard.cli inspect-model
python -m learnguard.cli score-model --features-csv features.csv --output-csv scores.csv
```

`score-model` chỉ xuất xác suất lớp 1, không nhập DB. CSV đầu vào không bắt buộc có `cutoff_day`, `schema_version` hoặc snapshot manifest, nên người gọi phải tự xác minh mốc ngày 27; không dùng output này như dự báo đã kiểm định cutoff.

## Giới hạn

Notebook chỉ lọc bài theo `date_submitted <= 27`, không kiểm tra ngày công bố `score`. Vì pickle đã học với `assess_cma_avg_score`, bỏ cột này lúc inference sẽ phá vỡ feature contract; muốn loại leakage cần huấn luyện và đánh giá model mới trên allowlist không chứa score, rồi đóng gói artifact/threshold/manifest mới. Notebook chia train/validation/test theo dòng, không theo sinh viên hay kỳ học; chỉ số không chứng minh generalization cho cohort mới. Metric hiện có không phải bằng chứng chấp thuận model cho pilot.

## Missingness và abstain hiện tại

Schema thiếu/thừa cột, cutoff/schema sai, duplicate prediction unit hoặc snapshot rỗng làm batch lỗi toàn bộ trước import. Trong mỗi hàng, inference hiện chỉ chuyển numeric infinity thành `INSUFFICIENT_DATA`; numeric NaN và categorical missing được đưa vào preprocessing/model, có thể vẫn trả `READY`. ETL điền 0 cho không có VLE/bài nộp và cả mean score missing sau tổng hợp. `PREDICTION_FAILED` hiện có trong contract nhưng đường `predict_rows()` không tạo trạng thái đó; lỗi model dừng batch. Đây là hành vi triển khai hiện tại, **chưa phải policy missingness được phê duyệt**; phase 2026-11-05 không đổi abstain, cần chốt Q-02 trong [rà soát nhập liệu](data-ingestion-review.md#câu-hỏi-cho-người-phụ-trách-sản-phẩm).

## Leakage decision gate

Chưa chọn policy loại score hoặc chấp nhận score. Đề xuất an toàn mặc định: không dùng dự báo hiện tại làm quyết định pilot thực tế cho tới khi (1) có model mới loại `assess_cma_avg_score` và được đánh giá bằng split theo sinh viên/kỳ học, hoặc (2) nguồn dữ liệu tương lai có timestamp chứng minh score khả dụng đúng cutoff. Trong khi chờ quyết định, artifact hiện tại chỉ nên dùng để tái lập notebook/prototype có cảnh báo leakage rõ. Phase 2026-11-05 giữ nguyên feature/model/threshold; câu hỏi Q-01 trong [rà soát nhập liệu](data-ingestion-review.md#câu-hỏi-cho-người-phụ-trách-sản-phẩm) cần chủ sản phẩm/model owner trả lời trước khi đổi model hoặc policy.
