# Engine ML từ notebook

`src/learnguard/lgb_model.pkl` là engine chính; `lr_model.pkl` là lựa chọn thay thế. Cả hai là pipeline gồm `ColumnTransformer` và classifier, nhận đúng 33 feature theo `scripts/ouladdataminer.ipynb`. Dùng scikit-learn 1.6.1. Loader kiểm tra phiên bản, SHA-256, thứ tự cột và lớp `[0, 1]`.

Notebook chọn threshold theo F1 trên validation: LightGBM `0.4004`, LR `0.3596`. `batch-predict` mặc định dùng LightGBM; `--model lr` chọn LR. Mỗi lần import có model version, schema, cutoff và checksum dataset. `RiskPrediction`, evidence SHAP, brief, API và UI đều dùng các dự báo này. Không chạy `train` trong ứng dụng.

Đối chiếu trên đúng test split theo dòng của notebook (4.133 mẫu) cho kết quả trùng notebook: LightGBM F1 `0.6928`, PR-AUC `0.7515`, tỷ lệ gắn cờ `56.42%`; LR F1 `0.6633`, PR-AUC `0.6983`, tỷ lệ gắn cờ `70.60%`.

```powershell
python -m learnguard.cli prepare
python -m learnguard.cli batch-predict
python -m learnguard.cli batch-predict --model lr
```

`score-pretrained` vẫn dùng để chấm một CSV 33 feature độc lập mà không nhập DB. Output chỉ là xác suất lớp 1.

## Giới hạn

Notebook chỉ lọc bài theo `date_submitted <= 27`, không kiểm tra ngày công bố `score`. Vì model đã học trên `assess_avg_score`, không thể bỏ riêng cột này khi suy luận mà vẫn giữ ý nghĩa model; cần model mới nếu muốn loại nguy cơ temporal leakage. Notebook chia train/validation/test theo dòng, không theo sinh viên, nên chỉ số trong notebook không tương đương với đánh giá group split của prototype trước. Các đánh giá hiện có không chứng minh khả năng vận hành trên cohort mới.
