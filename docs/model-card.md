XGBoost có PR-AUC và F1 Temporal cao nhất (lần lượt 0.700624 và 0.659802); Random Forest có Recall cao nhất (0.835694), còn LightGBM có Precision cao nhất (0.554801) và alert rate thấp nhất (0.636098). Các kết quả không xác nhận LightGBM là champion trên mọi tiêu chí.
# Model Card — OULAD Day-27 Risk Models

## Tóm tắt

Logistic Regression là baseline tuyến tính với chuẩn hóa số, one-hot categorical, cân bằng lớp và hệ số có thể diễn giải. Bản ghi dưới đây là lần chạy đã xác minh của `scripts/ouladdataminer.ipynb` ngày 2026-11-11: 27.553 đơn vị student-module-presentation, khóa duy nhất được kiểm tra trước merge, random test 4.133 mẫu, GroupKFold 5-fold và temporal train 2013/test 2014. Đây là kết quả thực nghiệm notebook, không thay thế các artifact runtime.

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

Huấn luyện trên 11.818 mẫu năm 2013; test trên 15.735 mẫu năm 2014. Imputer/scaler/encoder và `scale_pos_weight` được fit/tính trên phần train con trước khi validation; mô hình cuối được fit lại trên toàn bộ train 2013. Threshold baseline cố định theo đặc tả; threshold các mô hình cây được tối ưu F1 trên validation.

| Model | PR-AUC | ROC-AUC | Recall | Precision | F1 | Alert rate | Threshold |
|---|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression (Baseline) | 0.669159 | 0.722432 | 0.813873 | 0.549088 | 0.655761 | 0.651859 | 0.403000 |
| Random Forest | 0.686838 | 0.728316 | 0.835694 | 0.533832 | 0.651496 | 0.688465 | 0.400000 |
| XGBoost | 0.700624 | 0.739438 | 0.824133 | 0.550111 | 0.659802 | 0.658850 | 0.369351 |
| LightGBM | 0.699858 | 0.739025 | 0.802457 | 0.554801 | 0.656034 | 0.636098 | 0.390391 |

XGBoost có PR-AUC Temporal cao nhất (0.700624), còn Logistic Regression có F1 cao nhất tại threshold đang dùng (0.655761). Các kết quả không xác nhận LightGBM là champion trên split này.
XGBoost có PR-AUC và F1 Temporal cao nhất (lần lượt 0.700624 và 0.659802); Random Forest có Recall cao nhất (0.835694), còn Logistic Regression có Recall cao hơn hai mô hình XGBoost/LightGBM. Các kết quả không xác nhận LightGBM là champion trên split này.

Confusion matrix LightGBM trên test 2014, tại threshold `0.390391`, thứ tự nhãn `[0, 1]` (hàng: nhãn thật, cột: dự đoán):

```text
[[4359, 4456],
 [1367, 5553]]
```

TN=4.359, FP=4.456, FN=1.367, TP=5.553; tổng 15.735 mẫu.

## Benchmark random row split

Test gồm 4.133 mẫu; dùng threshold chuẩn được giao để so sánh với baseline. Kết quả này là quan sát của lần chạy mới, không ép khớp các giá trị mục tiêu trước đó.

| Model | PR-AUC | ROC-AUC | Recall | Precision | F1 | Alert rate | Threshold |
|---|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression (Baseline) | 0.692414 | 0.739478 | 0.813699 | 0.557851 | 0.661912 | 0.644084 | 0.4030 |
| Random Forest | 0.719934 | 0.762877 | 0.840548 | 0.571109 | 0.680115 | 0.649891 | 0.3650 |
| XGBoost | 0.738737 | 0.772914 | 0.830137 | 0.582468 | 0.684591 | 0.629325 | 0.3715 |
| LightGBM | 0.739693 | 0.776754 | 0.829589 | 0.589105 | 0.688965 | 0.621824 | 0.3811 |

So với baseline, RF precision tăng 1.33 điểm phần trăm nhưng alert rate cũng tăng 0.58 điểm; RF chưa chứng minh giảm workload theo tiêu chí đặt ra. RF có recall cao nhất (0.840548), không phải XGBoost. Các mô hình cây đều vượt baseline về PR-AUC trong lần chạy này.

Confusion matrices random test, thứ tự nhãn `[0, 1]`:

| Model | TN | FP | FN | TP |
|---|---:|---:|---:|---:|
| Logistic Regression | 1.131 | 1.177 | 340 | 1.485 |
| Random Forest | 1.156 | 1.152 | 291 | 1.534 |
| XGBoost | 1.222 | 1.086 | 310 | 1.515 |
| LightGBM | 1.252 | 1.056 | 311 | 1.514 |

## Leakage audit

Audit chạy đủ bốn mô hình; metric phân loại dùng threshold cố định `0.5`. GroupKFold là trung bình macro theo 5 folds.

| Model | Chiến lược | PR-AUC | ROC-AUC | Recall | Precision | F1 |
|---|---|---:|---:|---:|---:|---:|
| Logistic Regression | Random row split | 0.692414 | 0.739478 | 0.689863 | 0.620197 | 0.653178 |
| Logistic Regression | GroupKFold `id_student` (5-fold mean) | 0.687749 | 0.735035 | 0.687520 | 0.611762 | 0.647392 |
| Logistic Regression | Temporal 2013→2014 | 0.669159 | 0.722432 | 0.677457 | 0.604513 | 0.638910 |
| Random Forest | Random row split | 0.719934 | 0.762877 | 0.632877 | 0.675044 | 0.653281 |
| Random Forest | GroupKFold `id_student` (5-fold mean) | 0.718590 | 0.758176 | 0.621072 | 0.667349 | 0.643272 |
| Random Forest | Temporal 2013→2014 | 0.686838 | 0.728316 | 0.641185 | 0.619693 | 0.630256 |
| XGBoost | Random row split | 0.738737 | 0.772914 | 0.669041 | 0.669041 | 0.669041 |
| XGBoost | GroupKFold `id_student` (5-fold mean) | 0.735513 | 0.766765 | 0.657343 | 0.662243 | 0.659728 |
| XGBoost | Temporal 2013→2014 | 0.700624 | 0.739438 | 0.655491 | 0.631052 | 0.643039 |
| LightGBM | Random row split | 0.739693 | 0.776754 | 0.673425 | 0.666848 | 0.670120 |
| LightGBM | GroupKFold `id_student` (5-fold mean) | 0.735812 | 0.766996 | 0.660610 | 0.659166 | 0.659790 |
| LightGBM | Temporal 2013→2014 | 0.699858 | 0.739025 | 0.660694 | 0.623823 | 0.641729 |

Mức giảm PR-AUC GroupKFold→Temporal của Logistic Regression, Random Forest, XGBoost và LightGBM lần lượt là 2.70%, 4.42%, 4.74% và 4.89%. Logistic Regression giảm ít nhất; XGBoost có PR-AUC Temporal cao nhất. Chênh lệch split không tự chứng minh nguyên nhân duy nhất là leakage vì cohort và phân phối thời gian cũng khác nhau.

## Artifact và giới hạn

Notebook tạo `artifacts/models/learnguard_lgbm_temporal_v1.joblib`, SHA-256 `1759b0263f038a0020e7de1d6e7057fb3d9ae76a6b01cbb7ab3eafce3324c321`. Artifact notebook bị ignore bởi Git và không thay thế các `.pkl` runtime. SHA-256 runtime được ghi trong `src/learnguard/pretrained_models.json`.

SHAP giải thích mức đóng góp của feature vào dự đoán, không suy ra quan hệ nhân quả. Cố vấn học tập là người quyết định can thiệp cuối cùng (Human-in-the-Loop). Các metric chưa phê duyệt mô hình cho pilot; cần đánh giá thêm fairness, workload, cohort mới và tính sẵn có của assessment score tại cutoff.