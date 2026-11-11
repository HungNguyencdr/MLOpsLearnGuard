# TÀI LIỆU THÔNG SỐ MÔ HÌNH HỌC MÁY & ĐO LƯỜNG CHỈ SỐ (ML BENCHMARK & SPECIFICATIONS)

**Dự án:** LearnGuard — Student Success Early-Warning Assistant  
**Mục tiêu:** Cung cấp thông số kỹ thuật (Hyperparameters), quy trình tiền xử lý, kết quả đánh giá thực nghiệm (Evaluation Metrics) và phân tích rủi ro phương pháp luận giữa mô hình Baseline (Logistic Regression), Random Forest, XGBoost và Champion (LightGBM).

---

## 1. QUY TRÌNH TIỀN XỬ LÝ DỮ LIỆU (PREPROCESSING PIPELINE)

Toàn bộ mô hình học máy trong LearnGuard được huấn luyện tại **Mốc cắt Ngày 27 (Cutoff Day 27)** với 33 đặc trưng đầu vào, đi qua một bộ biến đổi thống nhất (`ColumnTransformer`) để đảm bảo không rò rỉ thông tin từ tập Validation/Test vào Train:

```text
33 Raw Features (Day 27)
├── 27 Đặc trưng Số (Numerical) ─────> SimpleImputer(median) ──────> StandardScaler()
└── 6 Đặc trưng Phân loại (Categorical) ──> SimpleImputer(most_frequent) ─> OneHotEncoder(ignore, dense)
```

- **Đặc trưng Số (Numerical - 27 đặc trưng):** `date_registration`, `studied_credits`, `num_of_prev_attempts`, 3 đặc trưng tổng hợp VLE (`total_clicks`, `active_days`, `distinct_resources`), 18 đặc trưng lượt click theo từng tài nguyên VLE (`homepage`, `oucontent`, `forumng`, v.v.), và 3 đặc trưng đánh giá bài tập: `assess_submitted_count`, `assess_avg_days_late`, `assess_cma_avg_score`.
- **Đặc trưng Phân loại (Categorical - 6 đặc trưng):** `gender`, `region`, `highest_education`, `imd_band`, `age_band`, `disability`.
- **Trạng thái validation:** Trong notebook mới, `ColumnTransformer` được fit trên toàn bộ train 2013 trước khi tách validation từ train đó. Test 2014 không tham gia fit, nhưng validation đã ảnh hưởng imputer/scaler/encoder; cần fit preprocessing riêng trên sub-train để validation độc lập.

---

## 2. BẢNG THÔNG SỐ KỸ THUẬT CỦA CÁC MÔ HÌNH (HYPERPARAMETERS)

| Thành phần | Logistic Regression (Baseline 1) | Random Forest | XGBoost | LightGBM (Champion) |
|---|---|---|---|---|
| **Vai trò** | **Baseline Tuyến tính** để so sánh | **Tree Ensemble Không phụ thuộc thứ tự** | **Gradient Boosting Nâng cao** | **Mô hình Mặc định Vận hành (Champion)** |
| **Thư viện** | `scikit-learn==1.6.1` | `scikit-learn==1.6.1` | `xgboost>=2.0.0` | `lightgbm==4.7.0` |
| **Số lượng cây (`n_estimators`)** | N/A | `200` | `200` | `200` |
| **Tốc độ học (`learning_rate`)** | N/A | N/A | `0.05` | `0.05` |
| **Độ sâu tối đa (`max_depth`)** | N/A | `None` (mở rộng tối đa) | Mặc định (`6`) | Mặc định (`-1`, max leaves = 31) |
| **Xử lý mất cân bằng lớp** | `class_weight='balanced'` | `class_weight='balanced'` | `scale_pos_weight = N_neg / N_pos` (≈ 1.34) | `class_weight='balanced'` |
| **Tiêu chí tối ưu** | `max_iter=1000` | Gini impurity | `eval_metric='logloss'` | Objective binary logistic |
| **Ngẫu nhiên (`random_state`)** | `42` | `42` | `42` | `42` |
| **Độ phức tạp artifact (`.pkl`)** | ~8 KB | **32.8 MB** (đã nén `compress=3`) | **793 KB** | **684 KB** |
| **Khả năng giải thích SHAP** | `LinearExplainer` | `TreeExplainer` (`estimators_`) | `TreeExplainer` (vá lỗi UBJSON `[5E-1]`) | `TreeExplainer` (`booster_`) |

---

## 3. KẾT QUẢ NOTEBOOK MỚI: TEMPORAL SPLIT 2013 → 2014

*Nguồn: output lưu trong `scripts/ouladdataminer_latest.ipynb`; train 11.818 mẫu năm 2013, test 15.735 mẫu năm 2014. Chưa tái chạy độc lập trong workspace. Threshold được chọn theo F1 trên validation tách từ train năm 2013; preprocessing hiện fit trước khi tách validation, xem giới hạn ở mục 1.*

| Metrics | Logistic Regression (Baseline) | Random Forest | XGBoost | LightGBM (Champion) |
|---|:---:|:---:|:---:|:---:|
| **Threshold** | `0.436630` | `0.330000` | `0.325694` | `0.339710` |
| **PR-AUC** | `0.661982` | `0.691697` | `0.704109` | **`0.704899`** |
| **ROC-AUC** | `0.715818` | `0.734474` | `0.743609` | **`0.745590`** |
| **F1-Score** | `0.650533` | `0.652034` | `0.660509` | **`0.662354`** |
| **Recall** | `0.767197` | **`0.890751`** | `0.883526` | `0.872977` |
| **Precision** | **`0.564667`** | `0.514224` | `0.527387` | `0.533610` |
| **Alert Rate** | `0.597521` | `0.761805` | `0.736765` | `0.719479` |

LightGBM đạt PR-AUC/ROC-AUC/F1 cao nhất trong benchmark; XGBoost có recall cao nhất. Các mô hình cây tăng khả năng phân tách so với Logistic Regression nhưng precision thấp hơn và alert rate cao hơn ở các threshold đã chọn. Không có mô hình thắng trên mọi tiêu chí.

LightGBM confusion matrix tại threshold `0.339710`, thứ tự nhãn `[0, 1]`:
```text
[[3535, 5280],
 [ 879, 6041]]
```
TN=3.535, FP=5.280, FN=879, TP=6.041.

### Leakage audit (LightGBM, threshold cố định 0.5)

| Splitting Strategy | PR-AUC | ROC-AUC | Recall | Precision | F1-Score |
|---|---:|---:|---:|---:|---:|
| Random Row Split | 0.742223 | 0.779904 | 0.674199 | 0.670891 | 0.672541 |
| GroupKFold `id_student` (mean 5 folds) | 0.734885 | 0.766713 | 0.660031 | 0.658035 | 0.658998 |
| Temporal Split 2013→2014 | 0.704899 | 0.745590 | 0.672977 | 0.626868 | 0.649104 |

Audit hiện chỉ chạy LightGBM, chưa đáp ứng yêu cầu đo GroupKFold cho cả bốn mô hình. So sánh cũng chịu ảnh hưởng của khác biệt cohort/thời gian, không chỉ riêng leakage.

---

## 4. PHÂN TÍCH RỦI RO PHƯƠNG PHÁP LUẬN: HẠN CHẾ CỦA ROW-WISE SPLIT

### Vấn đề Phát hiện trong Notebook Hiện tại
Trong `scripts/ouladdataminer.ipynb` (Cell 8), việc phân chia dữ liệu đang được thực hiện như sau:
```python
drop_cols = ['code_module', 'code_presentation', 'id_student', 'target']
X = df_final.drop(columns=drop_cols)
y = df_final['target']

X_train, X_temp, y_train, y_temp = train_test_split(
    X, y, test_size=0.30, random_state=42, stratify=y
)
```

### Rủi ro Kỹ thuật:
1. **Rò rỉ Danh tính Sinh viên (Student Identity Leakage):**
   - Trong dữ liệu OULAD, một sinh viên có thể đăng ký nhiều học phần trong cùng một kỳ hoặc học lại ở các kỳ tiếp theo.
   - Khi chia ngẫu nhiên từng dòng (`row-wise split`), một sinh viên có thể có môn A nằm trong tập `Train` và môn B nằm trong tập `Test`.
   - Các đặc trưng nhân khẩu học tĩnh (`gender`, `region`, `highest_education`, `imd_band`, `age_band`) và hành vi học tập chung của sinh viên đó bị rò rỉ sang tập Test $\rightarrow$ Mô hình có nguy cơ "nhớ mặt" sinh viên thay vì học quy luật tổng quát.
2. **Rò rỉ Thời gian (Temporal Leakage):**
   - Không có sự phân biệt giữa quá khứ và tương lai: Cùng một kỳ học (vd: `2013J`) bị chia ngẫu nhiên cả vào Train lẫn Test.
   - Trong ứng dụng thực tế tại trường đại học, hệ thống bắt buộc phải **học từ các học kỳ trước (vd: 2013) để dự báo cho học kỳ sắp tới (vd: 2014)**.

---

## 5. ĐỀ XUẤT 2 CHIẾN LƯỢC ĐÁNH GIÁ MỚI ĐỂ HOÀN THIỆN ĐỀ TÀI

Để nâng tầm học thuật và bảo vệ thuyết phục trước hội đồng đánh giá, Hùng cần bổ sung hai phương pháp đánh giá sau vào báo cáo ML:

### Chiến lược A: GroupKFold theo `id_student` (Đánh giá Khả năng Khái quát hóa Sinh viên Mới)
```python
from sklearn.model_selection import GroupKFold

# Giữ lại cột id_student làm group
gkf = GroupKFold(n_splits=5)
for train_idx, test_idx in gkf.split(X, y, groups=df_final['id_student']):
    # Toàn bộ dữ liệu của một sinh viên chỉ nằm trong Train HOẶC Test!
    ...
```
*Mục tiêu:* Đánh giá xem mô hình có hoạt động chính xác khi gặp một **sinh viên hoàn toàn mới** bước chân vào trường đại học hay không.

### Chiến lược B: Temporal Out-of-Presentation Split (Đánh giá Dự báo Tương lai Thực tế)
```python
# Train trên toàn bộ các kỳ năm 2013: 2013B và 2013J
train_mask = df_final['code_presentation'].isin(['2013B', '2013J'])
# Test trên toàn bộ các kỳ năm 2014: 2014B và 2014J
test_mask = df_final['code_presentation'].isin(['2014B', '2014J'])

X_train, y_train = X[train_mask], y[train_mask]
X_test, y_test = X[test_mask], y[test_mask]
```
*Mục tiêu:* Mô phỏng chính xác bài toán nghiệp vụ thực tế của LearnGuard: Cố vấn học tập dùng dữ liệu tích lũy từ năm học trước để can thiệp sớm cho sinh viên của năm học hiện tại.

