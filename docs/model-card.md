# Model Card — OULAD Day-27 Risk Models

## Tóm tắt

Logistic Regression được chọn làm baseline tuyến tính: pipeline có chuẩn hóa số, one-hot categorical, cân bằng lớp và dễ diễn giải qua hệ số. Kết quả dưới đây gồm benchmark bốn mô hình trên temporal split và leakage audit LightGBM theo ba chiến lược. Đây là số liệu output được lưu trong `scripts/ouladdataminer_latest.ipynb`; chưa tái chạy độc lập trong workspace.

Nguồn dữ liệu: [UCI Open University Learning Analytics dataset](https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset), Kuzilek, Hlosta & Zdrahal (2015), DOI 10.24432/C5KK69, CC BY 4.0. Dự báo dùng feature đến ngày 27. `assess_cma_avg_score` được tạo từ điểm bài nộp trong khoảng ngày 0–27, nhưng thời điểm điểm được công bố không có trong OULAD; do đó nguy cơ temporal leakage vẫn chưa được loại trừ.

## Tiền xử lý và cấu hình

Numeric: median imputation và `StandardScaler`. Categorical: most-frequent imputation và `OneHotEncoder(handle_unknown='ignore')`.

| Model | Cấu hình trong notebook |
|---|---|
| Logistic Regression (Baseline) | `class_weight='balanced'`, `max_iter=1000`, `random_state=42` |
| Random Forest | `n_estimators=200`, `class_weight='balanced'`, `random_state=42`, `n_jobs=-1` |
| XGBoost | `n_estimators=200`, `learning_rate=0.05`, `scale_pos_weight=N_neg/N_pos`, `eval_metric='logloss'`, `random_state=42`, `n_jobs=-1` |
| LightGBM | `n_estimators=200`, `learning_rate=0.05`, `class_weight='balanced'`, `random_state=42` |

## Benchmark temporal 2013 → 2014

Huấn luyện trên 11.818 mẫu năm 2013; test trên 15.735 mẫu năm 2014. Threshold được chọn theo F1 trên validation tách từ train năm 2013. Lưu ý: notebook fit imputer/scaler/encoder trên toàn bộ train 2013 trước khi tách validation, và tính `scale_pos_weight` trên toàn bộ train; do đó validation chưa hoàn toàn độc lập với bước preprocessing/weighting.

| Model | PR-AUC | ROC-AUC | Recall | Precision | F1 | Alert rate | Threshold |
|---|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression (Baseline) | 0.661982 | 0.715818 | 0.767197 | 0.564667 | 0.650533 | 0.597521 | 0.436630 |
| Random Forest | 0.691697 | 0.734474 | 0.890751 | 0.514224 | 0.652034 | 0.761805 | 0.330000 |
| XGBoost | 0.704109 | 0.743609 | 0.883526 | 0.527387 | 0.660509 | 0.736765 | 0.325694 |
| LightGBM | 0.704899 | 0.745590 | 0.872977 | 0.533610 | 0.662354 | 0.719479 | 0.339710 |

LightGBM có PR-AUC cao nhất; XGBoost có recall cao nhất. So với baseline, các mô hình cây tăng PR-AUC nhưng ở các threshold đã chọn cũng gắn cờ nhiều hơn hoặc có precision thấp hơn. Đây là trade-off giữa khả năng phân tách, bỏ sót nguy cơ và workload cố vấn, không phải kết luận một mô hình thắng trên mọi tiêu chí.

Confusion matrix LightGBM trên test 2014, tại threshold `0.339710`, thứ tự nhãn `[0, 1]` (hàng: nhãn thật, cột: dự đoán):

```text
[[3535, 5280],
 [ 879, 6041]]
```

TN=3.535, FP=5.280, FN=879, TP=6.041; tổng 15.735 mẫu.

## Leakage audit

Leakage audit dùng LightGBM; metric phân loại dùng threshold cố định `0.5`. GroupKFold chạy đủ 5 fold và báo trung bình metric trên fold, nhưng notebook chỉ thực hiện audit này cho LightGBM, không phải cả bốn mô hình.

| Chiến lược | PR-AUC | ROC-AUC | Recall | Precision | F1 |
|---|---:|---:|---:|---:|---:|
| Random row split | 0.742223 | 0.779904 | 0.674199 | 0.670891 | 0.672541 |
| GroupKFold `id_student` (5-fold mean) | 0.734885 | 0.766713 | 0.660031 | 0.658035 | 0.658998 |
| Temporal split 2013→2014 | 0.704899 | 0.745590 | 0.672977 | 0.626868 | 0.649104 |

Kết quả cho thấy chỉ số giảm khi chuyển từ random row split sang split theo sinh viên và theo thời gian. Đây là bằng chứng định lượng về độ nhạy với chiến lược chia, nhưng không chứng minh nguyên nhân duy nhất là leakage; khác biệt cohort/thời gian cũng có thể ảnh hưởng.

## Artifact và giới hạn

Notebook ghi artifact `learnguard_lgbm_temporal_v1.joblib`, SHA-256 `14b80a0d67017dac324816bb0835d5ddaa5415ca6a83a0af014bc2a3aeb6dba2`. File không có trong workspace nên hash chưa được xác minh. Đây không phải artifact `.pkl` mà ứng dụng hiện đang nạp. SHA-256 của bốn artifact runtime được ghi trong `src/learnguard/pretrained_models.json`.

SHAP giải thích mức đóng góp của feature vào dự đoán, không suy ra quan hệ nhân quả. Cố vấn học tập là người quyết định can thiệp cuối cùng (Human-in-the-Loop). Các metric chưa phê duyệt mô hình cho pilot; cần đánh giá thêm fairness, workload, cohort mới và tính sẵn có của assessment score tại cutoff.