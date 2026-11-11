# TÀI LIỆU THÔNG SỐ MÔ HÌNH HỌC MÁY & ĐO LƯỜNG CHỈ SỐ (ML BENCHMARK & SPECIFICATIONS)

**Dự án:** LearnGuard — Student Success Early-Warning Assistant  
**Mục tiêu:** Cung cấp thông số kỹ thuật (Hyperparameters), quy trình tiền xử lý, kết quả đánh giá thực nghiệm (Evaluation Metrics) và phân tích rủi ro phương pháp luận giữa mô hình Baseline (Logistic Regression), Random Forest, XGBoost và Champion (LightGBM).

> [!NOTE]
> Đây là bản tham khảo/đầu việc cũ. Các benchmark cũ bên dưới đã được thay thế; dùng [tài liệu benchmark hiện hành](../ML_MODELS_BENCHMARK_AND_SPECIFICATIONS.md) cho metric temporal 2013→2014, leakage audit và các giới hạn của lần chạy mới.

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
- **Tránh rò rỉ dữ liệu:** `ColumnTransformer` chỉ được gọi `fit()` trên tập huấn luyện (`Train Set`), sau đó chỉ dùng `transform()` cho tập `Validation` và `Test`.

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

## 3. KẾT QUẢ ĐO LƯỜNG CHỈ SỐ THỰC NGHIỆM TRÊN TẬP TEST (4,133 MẪU)

*Nguồn trích xuất: `scripts/ouladdataminer.ipynb` (Tập Test độc lập gồm 2,308 mẫu nhãn 0 và 1,825 mẫu nhãn 1).*

| Chỉ số Đánh giá (Metrics) | Logistic Regression (Baseline) | Random Forest | XGBoost | LightGBM (Champion) | Nhận xét So sánh |
|---|:---:|:---:|:---:|:---:|---|
| **Ngưỡng quyết định tối ưu (`Threshold`)** | **`0.4030`** | **`0.3650`** | **`0.3715`** | **`0.3811`** | Quét tối ưu theo $F_1$-score trên Validation Set. |
| **PR-AUC (Độ chính xác - Thu hồi)** | `0.6806` | `0.7116` | `0.7361` | **`0.7367`** | LightGBM và XGBoost vượt trội hơn Baseline **+5.6%**. |
| **ROC-AUC** | `0.7266` | `0.7530` | `0.7651` | **`0.7670`** | Các mô hình dạng cây phân tách lớp tốt hơn hẳn tuyến tính. |
| **$F_1$-Score (Lớp Nguy cơ 1)** | `0.6481` | `0.6756` | `0.6757` | **`0.6803`** | LightGBM đạt F1 cao nhất, chênh lệch sát nút với XGBoost. |
| **Recall (Tỷ lệ Bắt trúng Nguy cơ)** | `80.55%` | `78.96%` | **`81.53%`** | `81.04%` | **XGBoost bắt trúng sinh viên nguy cơ cao nhất (1,488 / 1,825 SV)**. |
| **Precision (Độ chuẩn xác khi gán cờ)** | `54.22%` | **`59.03%`** | `57.70%` | `58.62%` | **Random Forest có độ chuẩn xác cao nhất (ít báo động giả nhất)**. |
| **Flagged Rate (Tỷ lệ Sinh viên bị gắn cờ)** | `65.59%` | **`59.06%`** | `62.40%` | `61.05%` | Random Forest tối ưu tài nguyên cho Cố vấn học tập nhất. |
| **Accuracy (Độ chính xác toàn thể)** | `61.38%` | **`66.51%`** | `65.45%` | `66.37%` | Random Forest đạt Accuracy tổng thể cao nhất. |

### Ma trận Nhầm lẫn (Confusion Matrix Breakdown trên 4,133 sinh viên Test):
```text
1. LOGISTIC REGRESSION:  TN: 1,067 | FP: 1,241 | FN: 355 | TP: 1,470 (Báo động giả FP rất cao: 1,241 ca)
2. RANDOM FOREST:        TN: 1,308 | FP: 1,000 | FN: 384 | TP: 1,441 (Giảm báo động giả tốt nhất)
3. XGBOOST:              TN: 1,217 | FP: 1,091 | FN: 337 | TP: 1,488 (Bỏ sót rủi ro ít nhất: chỉ 337 ca FN)
4. LIGHTGBM:             TN: 1,264 | FP: 1,044 | FN: 346 | TP: 1,479 (Cân bằng hài hòa giữa Precision & Recall)
```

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

