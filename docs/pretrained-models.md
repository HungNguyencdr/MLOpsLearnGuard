# Engine ML từ notebook

`src/learnguard/lgb_model.pkl` là engine mặc định hiện tại; `lr_model.pkl` là lựa chọn thay thế. Cả hai là pipeline gồm `ColumnTransformer` và classifier, nhận đúng 33 feature theo `scripts/ouladdataminer.ipynb`. Dùng scikit-learn 1.6.1. Loader kiểm tra phiên bản, SHA-256, schema/thứ tự 33 feature, threshold hợp lệ và lớp `[0, 1]`. SHA-256 pickle được lưu trong `src/learnguard/pretrained_models.json`; registry cũng lưu SHA-256 notebook nguồn. **Checksum dataset dùng để ghi run là checksum snapshot CSV đầu vào inference, không phải checksum training dataset.** Training dataset checksum không được lưu cùng pickle hiện tại.

Notebook chọn threshold theo F1 trên validation: LightGBM `0.4004`, LR `0.3596`. `batch-predict` mặc định dùng LightGBM; `--model lr` chọn LR. `batch-predict` **bắt buộc** có `data_manifest.json` cùng thư mục và khớp `output_sha256` của CSV; chỉ dùng `--allow-unverified-source` cho tình huống đặc biệt, khi đó run được ghi là không pin dataset. Mỗi run ghi: model version/artifact hash/threshold, inference CSV hash, `feature_schema_version`, `cutoff_day`, `dataset_version` + `source_dataset_sha256` + `source_imported_at` (khi có), hash manifest, tên/checksum sáu file nguồn và thời điểm bắt đầu chạy. Các trường này nằm trong `prediction_runs` và `model_versions`, nên truy được từ prediction/evidence về dataset, model và schema (xem `docs/data-ingestion-review.md`).

`snapshot_id` phụ thuộc fingerprint nguồn để phân biệt snapshot của cùng sinh viên giữa các phiên bản dữ liệu. Cùng model + cùng CSV + cùng schema là một lần nhập duy nhất: retry với idempotency key khác trả `Already imported` thay vì tạo run trùng. `RiskPrediction` và top 3 feature có SHAP trị tuyệt đối lớn nhất dùng các dự báo đó; SHAP thể hiện đóng góp của model, không chứng minh nguyên nhân. Không chạy `train` trong ứng dụng.

Đối chiếu trên test split theo dòng của notebook (4.133 mẫu) cho kết quả trùng notebook: LightGBM F1 `0.6928`, PR-AUC `0.7515`, tỷ lệ gắn cờ `56.42%`; LR F1 `0.6633`, PR-AUC `0.6983`, tỷ lệ gắn cờ `70.60%`. Đây là kết quả tái lập trên split của notebook, không phải xác nhận phù hợp pilot. Tỷ lệ gắn cờ tương ứng hơn một nửa cohort với LGB và khoảng 7/10 với LR; cần cố vấn chốt năng lực review và mục tiêu recall trước khi chọn threshold vận hành.

SHA-256 các artifact `.pkl` runtime trong registry:

| Model | File | SHA-256 |
|---|---|---|
| LightGBM | `lgb_model.pkl` | `a28d5c11ccc610e552ac19be8904b77ee3c3f4676701d074528740ffb05f5fd5` |
| Logistic Regression | `lr_model.pkl` | `cb581fbede9ecd9d55818b11d1414b3bddda32060bf6f9fdd3aceda1d92f572c` |
| Random Forest | `rf_model.pkl` | `6a6f5892e97b174380e9c455a13afc8e65e1600de990f22f71b449063770cb2a` |
| XGBoost | `xgb_model.pkl` | `fa3ba07e17702584dc65c1532410bf363e07206dd2fbc91c4f62c476bce4af3d` |

## Temporal notebook experiment (separate, not runtime)

Output được lưu trong `scripts/ouladdataminer_latest.ipynb`: train 11.818 mẫu năm 2013, test 15.735 mẫu năm 2014. Threshold được chọn trên validation thuộc train; metric benchmark được tính trên test 2014. Preprocessor hiện được fit trước khi tách validation, nên validation còn ảnh hưởng imputer/scaler/encoder và cần sửa trước khi xem đây là đánh giá độc lập.

| Model | PR-AUC | ROC-AUC | Recall | Precision | F1 | Alert rate | Threshold |
|---|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.661982 | 0.715818 | 0.767197 | 0.564667 | 0.650533 | 0.597521 | 0.436630 |
| Random Forest | 0.691697 | 0.734474 | 0.890751 | 0.514224 | 0.652034 | 0.761805 | 0.330000 |
| XGBoost | 0.704109 | 0.743609 | 0.883526 | 0.527387 | 0.660509 | 0.736765 | 0.325694 |
| LightGBM | 0.704899 | 0.745590 | 0.872977 | 0.533610 | 0.662354 | 0.719479 | 0.339710 |

Leakage audit dùng LightGBM tại threshold cố định `0.5`; GroupKFold là trung bình 5 fold. Notebook chưa chạy GroupKFold cho LR, RF và XGBoost.

| Strategy | PR-AUC | ROC-AUC | Recall | Precision | F1 |
|---|---:|---:|---:|---:|---:|
| Random row split | 0.742223 | 0.779904 | 0.674199 | 0.670891 | 0.672541 |
| GroupKFold `id_student` (5-fold mean) | 0.734885 | 0.766713 | 0.660031 | 0.658035 | 0.658998 |
| Temporal 2013→2014 | 0.704899 | 0.745590 | 0.672977 | 0.626868 | 0.649104 |

LightGBM confusion matrix tại threshold `0.339710` trên test temporal: `[[3535, 5280], [879, 6041]]` (TN, FP, FN, TP). Notebook ghi artifact `learnguard_lgbm_temporal_v1.joblib` với SHA-256 `14b80a0d67017dac324816bb0835d5ddaa5415ca6a83a0af014bc2a3aeb6dba2`; file hiện chưa có trong workspace và không thay thế các `.pkl` runtime ở trên. Đây là output notebook, chưa được tái chạy độc lập trong workspace.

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
