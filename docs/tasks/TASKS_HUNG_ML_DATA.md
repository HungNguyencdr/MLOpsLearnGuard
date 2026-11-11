# LearnGuard — Tasks for Hùng (Machine Learning & Data Modeling Lead)

**Mục tiêu:** Xác định mô hình chuẩn mực làm Baseline để so sánh đối chuẩn, khắc phục triệt để hạn chế của phương pháp phân chia dữ liệu ngẫu nhiên theo dòng (`row-wise split`), thực hiện đo lường mô hình theo `GroupKFold` và `Temporal Split`, và cập nhật đầy đủ tài liệu thông số kỹ thuật mô hình (Model Card).

**Phạm vi chính:** `scripts/ouladdataminer.ipynb`, các thực nghiệm đánh giá mô hình, tài liệu `docs/model-card.md` và `docs/pretrained-models.md`.

> [!IMPORTANT]
> **Trọng tâm công việc của Hùng:** Tập trung hoàn toàn vào chất lượng mô hình học máy (Machine Learning), phương pháp luận phân chia tập dữ liệu tránh rò rỉ (Data Leakage), đo đạc chỉ số thực nghiệm khách quan và xây dựng luận cứ so sánh đối chuẩn giữa Baseline với Random Forest, XGBoost và LightGBM.

---

## ML-01 — Xác định Mô hình Chuẩn làm Baseline để So sánh (Model Baseline Formulation)

**Ưu tiên: P0 — Trọng tâm Phương pháp luận**

**Bối cảnh:** Để chứng minh tính hiệu quả và giá trị thực sự của các thuật toán học máy phức tạp (Random Forest, XGBoost, LightGBM), đề tài bắt buộc phải có **một mô hình Baseline chuẩn mực** làm mốc tham chiếu so sánh đối chuẩn (Benchmark Baseline).

**Việc cần làm:**
1. **Lựa chọn & Khẳng định Mô hình Baseline:**
   - Chọn **Logistic Regression** (với `class_weight='balanced'`, tiền xử lý chuẩn hóa `StandardScaler` + `OneHotEncoder`) làm **Mô hình Baseline Cốt lõi**.
   - *Lý do khoa học:* Logistic Regression là mô hình tuyến tính chuẩn mực trong thống kê y tế và giáo dục, có tính giải thích trực tiếp qua hệ số trọng số (weights). Nó đại diện cho giả định rằng các yếu tố rủi ro tác động độc lập tuyến tính vào khả năng bỏ học của sinh viên.
2. **Thiết lập Bộ Chỉ số Đo lường Đối chuẩn (Benchmark Metrics):**
   - Lấy các kết quả thực nghiệm của Baseline trên tập Test (4,133 mẫu) làm điểm tựa:
     - **Threshold tối ưu F1:** `0.4030`
     - **PR-AUC Baseline:** `0.6806`
     - **ROC-AUC Baseline:** `0.7266`
     - **$F_1$-Score Baseline:** `0.6481`
     - **Recall Baseline:** `80.55%` | **Precision Baseline:** `54.22%`
     - **Flagged Rate Baseline:** `65.59%` (Gán cờ tới 2,711 / 4,133 SV, tạo ra 1,241 ca báo động giả FP).
3. **Xác định Khoảng cách Hiệu năng Cần Vượt qua (Performance Delta Criteria):**
   - Chứng minh sự vượt trội của các mô hình phi tuyến (Random Forest, XGBoost, LightGBM) so với Baseline:
     - **Về khả năng phân tách (PR-AUC):** Phải vượt Baseline ít nhất **+3% đến +5.6%** (XGBoost đạt `0.7361`, LightGBM đạt `0.7367`).
     - **Về khả năng tối ưu tài nguyên cố vấn (Precision & Flagged Rate):** Random Forest phải chứng minh giảm được báo động giả so với Baseline (Precision đạt `59.03%` so với `54.22%` của Baseline; tỷ lệ gán cờ giảm từ `65.59%` xuống `59.06%`).
     - **Về khả năng bắt trúng nguy cơ (Recall):** XGBoost phải chứng minh bắt trúng nhiều sinh viên rủi ro nhất (`81.53%`, cao hơn Baseline `80.55%` và chỉ bỏ sót 337 ca).

**DONE khi:** Có bảng phân tích luận điểm rõ ràng giải thích vì sao chọn Logistic Regression làm Baseline, và chỉ ra ranh giới vượt trội cụ thể của Random Forest và XGBoost so với Baseline này.

---

## ML-02 — Khắc phục Hạn chế của Row-Wise Split: Đánh giá bằng GroupKFold & Temporal Split

**Ưu tiên: P0 — Trọng tâm Khoa học & Nghiệm thu**

**Hiện trạng & Vấn đề Phát hiện:**
Trong notebook hiện tại (Cell 8), việc phân chia dữ liệu đang dùng:
```python
X_train, X_temp, y_train, y_temp = train_test_split(X, y, test_size=0.30, random_state=42, stratify=y)
```
Việc chia ngẫu nhiên theo dòng (`row-wise split`) này gặp phải **2 rủi ro phương pháp luận nghiêm trọng**:
1. **Rò rỉ Danh tính Sinh viên (Student Identity Leakage):**
   - Trong dữ liệu OULAD, một sinh viên có thể học nhiều môn hoặc học lại ở các học kỳ sau.
   - Khi chia ngẫu nhiên từng dòng, các bản ghi của cùng một sinh viên bị rải rác: môn A nằm ở tập `Train`, môn B nằm ở tập `Test`.
   - Các đặc trưng nhân khẩu học tĩnh (`gender`, `region`, `highest_education`, `imd_band`, `age_band`) và hành vi của sinh viên đó bị rò rỉ sang tập Test $\rightarrow$ Mô hình có nguy cơ **"học thuộc mặt sinh viên"** thay vì học quy luật hành vi tổng quát.
2. **Rò rỉ Thời gian (Temporal Leakage):**
   - Cùng một học kỳ (vd: `2013J`) bị chia đôi ngẫu nhiên giữa Train và Test.
   - Trong triển khai thực tế tại các trường đại học, hệ thống bắt buộc phải **học từ dữ liệu quá khứ (các kỳ năm 2013) để dự báo cho học kỳ tương lai (các kỳ năm 2014)**.

**Việc Hùng cần làm:**
1. **Thực nghiệm 1 — GroupKFold theo `id_student` (Đánh giá trên Sinh viên Mới):**
   - Viết đoạn code đánh giá 5-Fold Cross Validation với `GroupKFold(n_splits=5)` dựa trên nhóm `id_student`:
     ```python
     from sklearn.model_selection import GroupKFold
     gkf = GroupKFold(n_splits=5)
     for train_idx, test_idx in gkf.split(X, y, groups=df_final['id_student']):
         # Toàn bộ bản ghi của một sinh viên chỉ nằm trong Train HOẶC trong Test!
         ...
     ```
   - Đo lường và ghi lại chỉ số trung bình qua 5 folds: PR-AUC, ROC-AUC, $F_1$, Recall, Precision của cả Baseline, Random Forest, XGBoost và LightGBM.
2. **Thực nghiệm 2 — Temporal Out-of-Presentation Split (Đánh giá Dự báo Tương lai Thực tế):**
   - Phân chia tập dữ liệu theo mốc thời gian học kỳ:
     - **Tập Huấn luyện (Train Set):** Toàn bộ dữ liệu năm 2013 (`2013B` và `2013J`).
     - **Tập Kiểm thử (Test Set):** Toàn bộ dữ liệu năm 2014 (`2014B` và `2014J`).
   - Đánh giá khả năng khái quát hóa và độ sụt giảm hiệu năng (Performance Degradation) của các mô hình khi chuyển giao sang năm học mới.
3. **Tổng hợp Báo cáo So sánh Phương pháp Chia Dữ liệu:**
   - Lập bảng so sánh 3 chiều: `Row-wise Split` vs `GroupKFold` vs `Temporal Split` để chứng minh tính trung thực khoa học trước hội đồng thẩm định.

**DONE khi:** Có file notebook hoặc script chạy thực nghiệm độc lập và xuất ra bảng so sánh chi tiết giữa 3 phương pháp phân chia dữ liệu, chỉ ra mô hình nào giữ phong độ ổn định nhất khi dự báo cho học kỳ tương lai.

---

## ML-03 — Cập nhật Tài liệu Kỹ thuật `docs/model-card.md` & `docs/pretrained-models.md`

**Ưu tiên: P1 | Hoàn thiện Tài liệu Đề tài**

**Hiện trạng:** Hai file tài liệu trên trong repo vẫn ghi thông tin cũ từ prototype tháng 10/2026. Chưa phản ánh sự hiện diện của **Random Forest** và **XGBoost**, cũng như chưa cập nhật bảng chỉ số đối chuẩn với **Baseline (Logistic Regression)**.

**Việc cần làm:**
1. Cập nhật `docs/model-card.md` và `docs/pretrained-models.md` đồng bộ với tài liệu [`docs/ML_MODELS_BENCHMARK_AND_SPECIFICATIONS.md`](file:///d:/KieuQuy/Documents/LearnGuard/docs/ML_MODELS_BENCHMARK_AND_SPECIFICATIONS.md):
   - Bảng thông số Hyperparameters chi tiết của 4 mô hình: Baseline (Logistic Regression), Random Forest, XGBoost và Champion (LightGBM).
   - Ngưỡng threshold tối ưu F1: Baseline (`0.4030`), RF (`0.3650`), XGB (`0.3715`), LGB (`0.3811`).
   - Bảng so sánh đa chiều: PR-AUC, ROC-AUC, F1, Recall, Precision, Flagged Rate và Ma trận nhầm lẫn (Confusion Matrix).
   - Mã băm SHA-256 chính thức của các file artifact `.pkl` trong `src/learnguard/`.
2. Trình bày rõ luận điểm giải thích SHAP:
   - SHAP giải thích đóng góp toán học của đặc trưng, **không suy diễn quan hệ nhân quả**.
   - Cố vấn học tập là người ra quyết định can thiệp cuối cùng (Human-in-the-Loop).

**DONE khi:** File `docs/model-card.md` và `docs/pretrained-models.md` phản ánh trung thực 100% tình trạng của 4 mô hình hiện tại trong kho lưu trữ.

---

## Lộ trình Triển khai cho Hùng (Execution Roadmap)

```text
[BƯỚC 1 - LÀM NGAY]
├── 1. Khẳng định mô hình Baseline (Logistic Regression) và chốt bộ chỉ số đối chuẩn (ML-01).
└── 2. Viết thực nghiệm GroupKFold theo id_student và Temporal Split (2013 -> 2014) trong notebook (ML-02).

[BƯỚC 2 - HOÀN THIỆN NGHIỆM THU]
├── 3. Đo lường lại toàn bộ metrics cho Baseline, RF, XGB, LGB trên các phương pháp split mới (ML-02).
└── 4. Cập nhật đầy đủ thông số và kết quả đối chuẩn vào docs/model-card.md (ML-03).
```

---

## Đầu ra Bàn giao Bắt buộc của Hùng (Deliverables)

- [x] Notebook `scripts/ouladdataminer.ipynb` chạy lại thành công trên dữ liệu OULAD, giữ đúng một dòng cho mỗi khóa student-module-presentation và tạo outputs có thể tái lập.
- [x] Bảng so sánh hiệu năng giữa Baseline (Logistic Regression), Random Forest, XGBoost và LightGBM được xác nhận trên dataset không bị nhân dòng.
- [x] Báo cáo phân tích mức độ ảnh hưởng của Student Identity Leakage và Temporal/Concept Drift dựa trên metrics đã xác thực, kèm giới hạn diễn giải.
- [x] File `docs/model-card.md` và `docs/pretrained-models.md` được cập nhật thông số và phân biệt rõ kết quả notebook mới với artifact runtime.

## Rà soát trạng thái (2026-11-11, chạy lại trong workspace)

- Notebook chạy tuần tự thành công trên dữ liệu tải bằng `scripts/download_oulad.py`. Cohort và `df_final` đều có 27.553 dòng; khóa `(code_module, code_presentation, id_student)` được kiểm tra duy nhất trước merge; random test có đúng 4.133 mẫu.
- GroupKFold 5-fold và Temporal Split 2013→2014 đã chạy đủ bốn mô hình. Outputs mới được lưu trong notebook; artifact thí nghiệm `artifacts/models/learnguard_lgbm_temporal_v1.joblib` có SHA-256 `1759b0263f038a0020e7de1d6e7057fb3d9ae76a6b01cbb7ab3eafce3324c321`. Artifact runtime `.pkl` không bị thay đổi.
- Random benchmark: baseline Logistic Regression PR-AUC `0.692414`; RF `0.719934`, XGBoost `0.738737`, LightGBM `0.739693`. RF precision cao hơn baseline (`0.571109` so với `0.557851`) nhưng alert rate cũng cao hơn (`0.649891` so với `0.644084`), nên chưa chứng minh giảm workload. RF recall (`0.840548`) cao hơn XGBoost (`0.830137`), nên tiêu chí yêu cầu XGBoost có recall cao nhất chưa đạt.
- PR-AUC cao nhất trên temporal test thuộc XGBoost (`0.700624`); mức giảm PR-AUC GroupKFold→Temporal thấp nhất thuộc Logistic Regression (`2.70%`). Chênh lệch giữa split được báo cáo như kết quả mô tả, không quy hoàn toàn cho leakage.
- Các cột ngày và điểm assessment được chuẩn hóa số. Feature CMA chỉ giữ bài có ngày assessment và ngày nộp trước cutoff; OULAD không có timestamp công bố điểm, nên availability/leakage của score vẫn là giới hạn chưa xác minh.
- `docs/model-card.md` và `docs/pretrained-models.md` đã đồng bộ với kết quả vừa chạy và phân biệt notebook experiment với runtime artifacts.

**Kết luận:** Deliverables notebook/ML-02 và cập nhật tài liệu đã hoàn thành. ML-01 baseline và benchmark đã được đo, nhưng chưa đạt toàn bộ Performance Delta Criteria ban đầu (RF chưa giảm alert rate; RF chứ không phải XGBoost có recall cao nhất). Không nên mô tả các tiêu chí đó là đã đạt; model owner cần chấp thuận tiêu chí dựa trên kết quả thực nghiệm hoặc chạy thử nghiệm/tuning bổ sung trước khi nghiệm thu ML-01 hoàn toàn.
