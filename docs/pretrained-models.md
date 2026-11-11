Các ngưỡng runtime registry là LightGBM `0.4004`, LR `0.3596`; đây là metadata của `.pkl` hiện có, không phải threshold của experiment mới bên dưới. `batch-predict` mặc định dùng LightGBM; `--model lr` chọn LR. `batch-predict` **bắt buộc** có `data_manifest.json` cùng thư mục và khớp `output_sha256` của CSV; chỉ dùng `--allow-unverified-source` cho tình huống đặc biệt, khi đó run được ghi là không pin dataset. Mỗi run ghi: model version/artifact hash/threshold, inference CSV hash, `feature_schema_version`, `cutoff_day`, `dataset_version` + `source_dataset_sha256` + `source_imported_at` (khi có), hash manifest, tên/checksum sáu file nguồn và thời điểm bắt đầu chạy. Các trường này nằm trong `prediction_runs` và `model_versions`, nên truy được từ prediction/evidence về dataset, model và schema (xem `docs/data-ingestion-review.md`).
Kết quả validation lịch sử của runtime `.pkl` được lưu trong registry: LightGBM F1 `0.6928`, PR-AUC `0.7515`, tỷ lệ gắn cờ `56.42%`; LR F1 `0.6633`, PR-AUC `0.6983`, tỷ lệ gắn cờ `70.60%`. Đây là metadata của artifact hiện hành, không phải kết quả tái lập từ notebook experiment mới bên dưới và không phải xác nhận phù hợp pilot. Cần cố vấn chốt năng lực review và mục tiêu recall trước khi chọn threshold vận hành.
Notebook experiment mới lọc bài theo cả ngày assessment và `date_submitted <= 27`, nhưng không có timestamp công bố `score`. Vì runtime pickle đã học với score assessment, bỏ cột này lúc inference sẽ phá vỡ feature contract; muốn loại bỏ rủi ro này cần huấn luyện và đánh giá model mới trên allowlist không chứa score, rồi đóng gói artifact/threshold/manifest mới. Experiment hiện có random row test để đối chiếu, GroupKFold theo sinh viên và temporal split; chỉ số mô tả không chứng minh causal leakage hay phê duyệt model cho pilot.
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

Output được tái chạy trong workspace từ `scripts/ouladdataminer.ipynb` ngày 2026-11-11 trên 27.553 đơn vị duy nhất. Random test có đúng 4.133 mẫu; GroupKFold đánh giá đủ bốn mô hình trên 5 folds; temporal train 11.818 mẫu năm 2013 và test 15.735 mẫu năm 2014. Preprocessor và `scale_pos_weight` được fit/tính trên train con trước validation.

| Temporal model | PR-AUC | ROC-AUC | Recall | Precision | F1 | Alert rate | Threshold |
|---|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.669159 | 0.722432 | 0.813873 | 0.549088 | 0.655761 | 0.651859 | 0.403000 |
| Random Forest | 0.686838 | 0.728316 | 0.835694 | 0.533832 | 0.651496 | 0.688465 | 0.400000 |
| XGBoost | 0.700624 | 0.739438 | 0.824133 | 0.550111 | 0.659802 | 0.658850 | 0.369351 |
| LightGBM | 0.699858 | 0.739025 | 0.802457 | 0.554801 | 0.656034 | 0.636098 | 0.390391 |

Random row benchmark dùng các threshold theo spec trên test 4.133 mẫu:

| Model | PR-AUC | ROC-AUC | Recall | Precision | F1 | Alert rate | Threshold |
|---|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.692414 | 0.739478 | 0.813699 | 0.557851 | 0.661912 | 0.644084 | 0.4030 |
| Random Forest | 0.719934 | 0.762877 | 0.840548 | 0.571109 | 0.680115 | 0.649891 | 0.3650 |
| XGBoost | 0.738737 | 0.772914 | 0.830137 | 0.582468 | 0.684591 | 0.629325 | 0.3715 |
| LightGBM | 0.739693 | 0.776754 | 0.829589 | 0.589105 | 0.688965 | 0.621824 | 0.3811 |

GroupKFold PR-AUC/ROC-AUC/F1: Logistic Regression `0.687749/0.735035/0.647392`; Random Forest `0.718590/0.758176/0.643272`; XGBoost `0.735513/0.766765/0.659728`; LightGBM `0.735812/0.766996/0.659790` (Recall/Precision đầy đủ nằm trong model card). Audit ba chiến lược dùng threshold `0.5` cho metric phân loại. PR-AUC giảm GroupKFold→Temporal lần lượt 2.70%, 4.42%, 4.74% và 4.89%; Logistic Regression giảm ít nhất, còn XGBoost có PR-AUC Temporal cao nhất. Đây là so sánh mô tả, không quy toàn bộ chênh lệch cho leakage.

LightGBM temporal confusion matrix tại threshold `0.390391`: `[[4359, 4456], [1367, 5553]]` (TN, FP, FN, TP). Random test confusion matrices theo nhãn `[0, 1]`: LR `[[1131, 1177], [340, 1485]]`, RF `[[1156, 1152], [291, 1534]]`, XGBoost `[[1222, 1086], [310, 1515]]`, LightGBM `[[1252, 1056], [311, 1514]]`.

Notebook tạo `artifacts/models/learnguard_lgbm_temporal_v1.joblib`, SHA-256 `1759b0263f038a0020e7de1d6e7057fb3d9ae76a6b01cbb7ab3eafce3324c321`. Đây là artifact thí nghiệm, bị ignore bởi Git và không thay thế các `.pkl` runtime ở trên. Kết quả benchmark hiện tại không đạt mọi mục tiêu hiệu năng đặt trước: RF tăng precision nhưng alert rate cũng nhỉnh hơn baseline; RF có recall cao nhất thay vì XGBoost. `assess_cma_avg_score` chỉ được lọc theo ngày assessment/nộp, nhưng chưa xác minh timestamp công bố điểm.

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
