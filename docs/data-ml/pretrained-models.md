# Engine ML từ notebook

`src/learnguard/lgb_model.pkl` là engine mặc định hiện tại; `lr_model.pkl` là lựa chọn thay thế. Cả hai là pipeline gồm `ColumnTransformer` và classifier, nhận đúng 33 feature theo `scripts/ouladdataminer.ipynb`. Dùng scikit-learn 1.6.1. Loader kiểm tra phiên bản, SHA-256, schema/thứ tự 33 feature, threshold hợp lệ và lớp `[0, 1]`. SHA-256 pickle được lưu trong `src/learnguard/pretrained_models.json`; registry cũng lưu SHA-256 notebook nguồn. **Checksum dataset dùng để ghi run là checksum snapshot CSV đầu vào inference, không phải checksum training dataset.** Training dataset checksum không được lưu cùng pickle hiện tại.

Notebook chọn threshold theo F1 trên validation: LightGBM `0.4004`, LR `0.3596`. `batch-predict` mặc định dùng LightGBM; `--model lr` chọn LR. `batch-predict` **bắt buộc** có `data_manifest.json` cùng thư mục và khớp `output_sha256` của CSV; chỉ dùng `--allow-unverified-source` cho tình huống đặc biệt, khi đó run được ghi là không pin dataset. Mỗi run ghi: model version/artifact hash/threshold, inference CSV hash, `feature_schema_version`, `cutoff_day`, `dataset_version` + `source_dataset_sha256` + `source_imported_at` (khi có), hash manifest, tên/checksum sáu file nguồn và thời điểm bắt đầu chạy. Các trường này nằm trong `prediction_runs` và `model_versions`, nên truy được từ prediction/evidence về dataset, model và schema (xem `docs/data-ml/data-ingestion-review.md`).

`snapshot_id` phụ thuộc fingerprint nguồn để phân biệt snapshot của cùng sinh viên giữa các phiên bản dữ liệu. Cùng model + cùng CSV + cùng schema là một lần nhập duy nhất: retry với idempotency key khác trả `Already imported` thay vì tạo run trùng. `RiskPrediction` và top 3 feature có SHAP trị tuyệt đối lớn nhất dùng các dự báo đó; SHAP thể hiện đóng góp của model, không chứng minh nguyên nhân. Không chạy `train` trong ứng dụng.

Đối chiếu trên test split theo dòng của notebook (4.133 mẫu) cho kết quả trùng notebook: LightGBM F1 `0.6928`, PR-AUC `0.7515`, tỷ lệ gắn cờ `56.42%`; LR F1 `0.6633`, PR-AUC `0.6983`, tỷ lệ gắn cờ `70.60%`. Đây là kết quả tái lập trên split của notebook, không phải xác nhận phù hợp pilot. Tỷ lệ gắn cờ tương ứng hơn một nửa cohort với LGB và khoảng 7/10 với LR; cần cố vấn chốt năng lực review và mục tiêu recall trước khi chọn threshold vận hành.

```powershell
python -m learnguard.cli prepare
python -m learnguard.cli batch-predict
python -m learnguard.cli batch-predict --model lr
```

`score-pretrained` vẫn dùng để chấm một CSV 33 feature độc lập mà không nhập DB. Output chỉ là xác suất lớp 1. Vì format này không yêu cầu `cutoff_day`, `schema_version` hay snapshot manifest, người gọi phải tự xác minh dữ liệu là đúng snapshot ngày 27; không dùng standalone score như dự báo cutoff-validated.

## Giới hạn

Notebook chỉ lọc bài theo `date_submitted <= 27`, không kiểm tra ngày công bố `score`. Vì pickle đã học với `assess_avg_score`, bỏ cột này lúc inference sẽ phá vỡ feature contract; muốn loại leakage cần huấn luyện và đánh giá model mới trên allowlist không chứa score, rồi đóng gói artifact/threshold/manifest mới. Notebook chia train/validation/test theo dòng, không theo sinh viên hay kỳ học; chỉ số không chứng minh generalization cho cohort mới. Metric hiện có không phải bằng chứng chấp thuận model cho pilot.

## Missingness và abstain hiện tại

Schema thiếu/thừa cột, cutoff/schema sai, duplicate prediction unit hoặc snapshot rỗng làm batch lỗi toàn bộ trước import. Trong mỗi hàng, inference hiện chỉ chuyển numeric infinity thành `INSUFFICIENT_DATA`; numeric NaN và categorical missing được đưa vào preprocessing/model, có thể vẫn trả `READY`. ETL điền 0 cho không có VLE/bài nộp và cả mean score missing sau tổng hợp. `PREDICTION_FAILED` hiện có trong contract nhưng đường `predict_rows()` không tạo trạng thái đó; lỗi model dừng batch. Đây là hành vi triển khai hiện tại, **chưa phải policy missingness được phê duyệt**; phase 2026-11-05 không đổi abstain, cần chốt Q-02 trong [rà soát nhập liệu](data-ingestion-review.md#câu-hỏi-cho-người-phụ-trách-sản-phẩm).

## Leakage decision gate

Chưa chọn policy loại score hoặc chấp nhận score. Đề xuất an toàn mặc định: không dùng dự báo hiện tại làm quyết định pilot thực tế cho tới khi (1) có model mới loại `assess_avg_score` và được đánh giá bằng split theo sinh viên/kỳ học, hoặc (2) nguồn dữ liệu tương lai có timestamp chứng minh score khả dụng đúng cutoff. Trong khi chờ quyết định, artifact hiện tại chỉ nên dùng để tái lập notebook/prototype có cảnh báo leakage rõ. Phase 2026-11-05 giữ nguyên feature/model/threshold; câu hỏi Q-01 trong [rà soát nhập liệu](data-ingestion-review.md#câu-hỏi-cho-người-phụ-trách-sản-phẩm) cần chủ sản phẩm/model owner trả lời trước khi đổi model hoặc policy.
