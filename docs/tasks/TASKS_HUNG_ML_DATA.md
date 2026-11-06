# LearnGuard — Tasks for Hùng (Data, Machine Learning & MLOps Lead)

**Mục tiêu:** Hoàn thiện pipeline dữ liệu OULAD mốc Ngày 27, đồng bộ logic chống rò rỉ dữ liệu (`assess_cma_avg_score`), khắc phục hạn chế của phương pháp phân chia dữ liệu ngẫu nhiên (`row-wise split`), đo lường mô hình theo `GroupKFold` và `Temporal Split`, và hỗ trợ so sánh đa mô hình trong LearnGuard.

**Phạm vi chính:** `scripts/ouladdataminer.ipynb`, `src/learnguard/data.py`, `src/learnguard/pretrained_models.json`, tài liệu Model Card, báo cáo đánh giá mô hình học máy.

> [!IMPORTANT]
> **Quy tắc phân định trách nhiệm:** Hùng chịu trách nhiệm toàn diện về tính đúng đắn của dữ liệu đầu vào ML, logic feature engineering Ngày 27, artifact của 4 mô hình (`lgb`, `lr`, `rf`, `xgb`), giá trị giải thích SHAP và các chỉ số đo lường học máy.

---

## ML-01 — Đồng bộ Logic Trích xuất Bài tập trong `src/learnguard/data.py`

**Ưu tiên: P0 — Blocker | Phối hợp: Đạt + Công Anh**

**Hiện trạng:** Trong notebook `scripts/ouladdataminer.ipynb` (Cell 4), Hùng đã cải tiến rất tốt việc chống Data Leakage bằng cách chỉ lấy bài chấm máy tự động:
```python
assess_28['safe_score_cma'] = np.where(assess_28['assessment_type'] == 'CMA', assess_28['score'], np.nan)
assess_features = assess_28.groupby(...).agg(..., assess_cma_avg_score=('safe_score_cma', 'mean'))
```
Tuy nhiên, trong file pipeline chính của hệ thống [`src/learnguard/data.py:302`](file:///d:/KieuQuy/Documents/LearnGuard/src/learnguard/data.py#L302), code vẫn đang dùng logic cũ (`assess_avg_score=("score", "mean")`). Nếu chạy lại lệnh CLI `prepare`, file `features_day27.csv` mới sinh ra sẽ thiếu cột `assess_cma_avg_score` và làm lỗi 2 model Random Forest và XGBoost.

**Việc cần làm:**
1. Cập nhật hàm xử lý assessment trong `src/learnguard/data.py`:
   - Lọc bài nộp có `0 <= date_submitted <= CUTOFF_DAY`.
   - Tạo cột `safe_score_cma` cho bài kiểm tra `CMA`.
   - Sinh đồng thời cả 2 đặc trưng trong bảng kết quả: `assess_avg_score` (giữ tương thích) và `assess_cma_avg_score` (chuẩn chống leakage).
2. Kiểm tra hàm `prepare()` chạy mượt mà từ file CSV thô và xuất đủ 34 cột đặc trưng (gồm 33 feature cũ + `assess_cma_avg_score`).

**DONE khi:** Chạy lệnh `python -m learnguard.cli prepare` tạo ra file snapshot CSV chứa đầy đủ đặc trưng `assess_cma_avg_score` mà không báo lỗi.

---

## ML-02 — Phối hợp Đồng bộ 54,989 Bản ghi OULAD sang PostgreSQL Docker

**Ưu tiên: P0 — Blocker | Phối hợp: Công Anh**

**Hiện trạng:** SQLite `learnguard.db` hiện có đầy đủ 54,989 snapshots và predictions, nhưng database PostgreSQL trong Docker hiện chưa có dữ liệu.

**Việc cần làm:**
1. Cùng Công Anh chạy script migrate dữ liệu sang PostgreSQL:
   ```bash
   python -m learnguard.cli migrate-sqlite-to-postgres --sqlite-db learnguard.db
   ```
2. Thực hiện đối soát số liệu (Verification Check):
   - Đảm bảo 54,989 bản ghi được ánh xạ đúng vào schema `public` của PostgreSQL.
   - Kiểm tra sinh viên demo `2065691` (khóa `AAA 2013J`) có Risk Score `0.9304` và 3 yếu tố rủi ro SHAP khớp 100% với Model Registry.

**DONE khi:** Docker PostgreSQL chứa đủ 54,989 bản ghi và Backend chạy được trên môi trường Docker của bất kỳ thành viên nào.

---

## ML-03 — Khắc phục Hạn chế của Row-Wise Split: Đánh giá bằng GroupKFold & Temporal Split

**Ưu tiên: P1 — Rất Quan trọng cho Nghiệm thu & Báo cáo Đề tài**

**Hiện trạng & Vấn đề:**
Trong notebook hiện tại (Cell 8), Hùng đang dùng:
```python
X_train, X_temp, y_train, y_temp = train_test_split(X, y, test_size=0.30, random_state=42, stratify=y)
```
Việc chia ngẫu nhiên từng dòng (`row-wise split`) này gặp phải 2 rủi ro phương pháp luận lớn:
1. **Rò rỉ danh tính sinh viên (Student Identity Leakage):** Sinh viên học nhiều môn có thể có 1 môn nằm ở Train, 1 môn nằm ở Test $\rightarrow$ Mô hình bị học thuộc đặc điểm cá nhân của sinh viên đó.
2. **Rò rỉ thời gian (Temporal Leakage):** Cùng một kỳ học bị chia đôi ngẫu nhiên $\rightarrow$ Không phản ánh đúng thực tế là trường đại học phải dùng dữ liệu năm trước để dự báo cho học kỳ năm sau.

**Việc Hùng cần làm:**
1. **Thực nghiệm 1 — GroupKFold theo `id_student` (Đánh giá trên Sinh viên Mới):**
   - Viết đoạn code đánh giá 5-Fold Cross Validation với `GroupKFold(n_splits=5, groups=df_final['id_student'])`.
   - Bảo đảm toàn bộ các bản ghi của cùng một sinh viên chỉ nằm trong Train HOẶC trong Test.
   - Đo lường lại: $F_1$, Recall, Precision, PR-AUC, ROC-AUC cho cả 4 mô hình.
2. **Thực nghiệm 2 — Temporal Out-of-Presentation Split (Đánh giá Dự báo Tương lai Thực tế):**
   - Phân chia theo kỳ học:
     - Tập Train: Toàn bộ dữ liệu năm 2013 (`2013B` và `2013J`).
     - Tập Test: Toàn bộ dữ liệu năm 2014 (`2014B` và `2014J`).
   - Đánh giá khả năng khái quát hóa của mô hình khi chuyển giao sang năm học mới.
3. So sánh độ chênh lệch chỉ số giữa `Row-wise split` vs `GroupKFold` vs `Temporal split` để đưa vào báo cáo kỹ thuật.

**DONE khi:** Có file notebook hoặc script chạy thực nghiệm độc lập và xuất ra bảng so sánh chi tiết giữa các phương pháp chia tập dữ liệu.

---

## ML-04 — Cập nhật Tài liệu Kỹ thuật `docs/model-card.md` & `docs/pretrained-models.md`

**Ưu tiên: P1 | Phối hợp: Đạt**

**Hiện trạng:** Hai file tài liệu trên trong repo vẫn ghi thông tin cũ (từ tháng 10/2026 với 6 features hoặc chỉ có 2 model LGB/LR). Chưa ghi nhận sự hiện diện của **Random Forest** và **XGBoost**.

**Việc cần làm:**
1. Cập nhật `docs/model-card.md` và `docs/pretrained-models.md` theo nội dung đã chuẩn hóa trong [`docs/ML_MODELS_BENCHMARK_AND_SPECIFICATIONS.md`](file:///d:/KieuQuy/Documents/LearnGuard/docs/ML_MODELS_BENCHMARK_AND_SPECIFICATIONS.md):
   - Bảng thông số kỹ thuật (Hyperparameters) của cả 4 models: Baseline (Logistic Regression), Random Forest, XGBoost và Champion (LightGBM).
   - Ngưỡng threshold tối ưu F1 trên Validation: LR (`0.4030`), RF (`0.3650`), XGB (`0.3715`), LGB (`0.3811`).
   - Kết quả đo lường trên tập Test (4,133 mẫu): Bảng so sánh ROC-AUC, PR-AUC, F1, Recall, Precision, Flagged Rate và Ma trận nhầm lẫn (Confusion Matrix).
   - Mã băm SHA-256 chính thức của các file artifact `.pkl` trong `src/learnguard/`.
2. Trình bày rõ luận điểm giải thích SHAP:
   - SHAP giải thích đóng góp toán học của đặc trưng, **không suy diễn quan hệ nhân quả**.
   - Cố vấn học tập là người ra quyết định can thiệp cuối cùng (Human-in-the-Loop).

**DONE khi:** File `docs/model-card.md` và `docs/pretrained-models.md` phản ánh trung thực 100% tình trạng của 4 mô hình hiện tại trong kho lưu trữ.

---

## ML-05 — Chạy Batch-Predict Đa Mô hình & Lập Kịch bản Champion-Challenger

**Ưu tiên: P1 | Phối hợp: Quý**

**Hiện trạng:** Cơ sở dữ liệu hiện tại mới chỉ lưu kết quả dự báo của duy nhất mô hình LightGBM.

**Việc cần làm:**
1. Kiểm tra lệnh CLI chạy batch-predict cho các mô hình mới:
   ```bash
   python -m learnguard.cli batch-predict --model xgb
   python -m learnguard.cli batch-predict --model rf
   ```
2. Lập kịch bản so sánh Champion - Challenger để làm nổi bật đề tài khi thuyết trình:
   - **Champion Model:** LightGBM ($F_1 = 0.6803$, PR-AUC = $0.7367$) — Cân bằng hài hòa giữa độ chính xác và tỷ lệ thu hồi rủi ro.
   - **Challenger Model:** XGBoost (Recall = $81.53\%$) — Bắt trúng sinh viên nguy cơ cao nhất trong toàn bộ các mô hình (chỉ bỏ sót 337 ca so với 1,825 ca rủi ro).
   - **Precision Model:** Random Forest (Precision = $59.03\%$) — Ít báo động giả nhất, giúp tiết kiệm công sức tiếp cận cho Cố vấn học tập.
   - **Linear Baseline:** Logistic Regression ($F_1 = 0.6481$) — Chứng minh sự vượt trội rõ ràng (+5.6% PR-AUC) của các thuật toán Tree Ensemble.

**DONE khi:** Có thể trình diễn khả năng chuyển đổi hoặc so sánh kết quả dự báo giữa LightGBM và XGBoost trên dữ liệu thật.

---

## ML-06 — Giám sát Data Drift / Concept Drift giữa các Ngành học (Có thể hoãn sau Demo)

**Ưu tiên: P2 | Phối hợp: Công Anh**

- Phân tích sự khác biệt về hành vi tương tác VLE giữa khối ngành STEM (các học phần `FFF`, `GGG`) và khối ngành Xã hội (`AAA`, `BBB`).
- Thống kê tỷ lệ gắn cờ rủi ro theo từng học phần để đề xuất policy điều chỉnh threshold cảnh báo linh hoạt theo từng môn học trong giai đoạn vận hành thực tế.

---

## Lộ trình Triển khai cho Hùng (Execution Roadmap)

```text
[BƯỚC 1 - LÀM NGAY TRONG 12 GIỜ ĐẦU]
├── 1. Đồng bộ logic assess_cma_avg_score vào data.py (ML-01).
└── 2. Cùng Công Anh đồng bộ dữ liệu sang PostgreSQL Docker (ML-02).

[BƯỚC 2 - 24-48 GIỜ TIẾP THEO]
├── 3. Cập nhật Model Card & Pretrained Models docs (ML-04).
├── 4. Chạy thực nghiệm đánh giá GroupKFold và Temporal Split (ML-03).
└── 5. Kiểm tra chạy batch-predict cho XGBoost và Random Forest (ML-05).

[BƯỚC 3 - CẢI TIẾN SAU DEMO]
└── 6. Lập báo cáo phân tích Data Drift và Concept Drift theo từng khối ngành (ML-06).
```

---

## Đầu ra Bàn giao Bắt buộc của Hùng (Deliverables)

- [ ] File `src/learnguard/data.py` đã trích xuất đồng thời `assess_avg_score` và `assess_cma_avg_score`.
- [ ] Dữ liệu 54,989 bản ghi hiển thị trơn tru trên PostgreSQL Docker.
- [ ] File `docs/model-card.md` và `docs/pretrained-models.md` được cập nhật thông số chuẩn xác cho 4 mô hình.
- [ ] Báo cáo kết quả đo lường thực nghiệm theo GroupKFold và Temporal Split (so sánh khách quan với row-wise split).

