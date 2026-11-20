# Model Card — OULAD Day-27 Risk Models

## Tóm tắt

Card này thay thế kết quả prototype 6 feature bằng số liệu benchmark bốn mô hình từ lần chạy notebook mới nhất do nhóm cung cấp. Logistic Regression là baseline; LightGBM là mô hình có PR-AUC, ROC-AUC, F1 và precision cao nhất trong bảng benchmark được báo cáo. Các số liệu chưa được tái chạy độc lập trong workspace.

Nguồn dữ liệu: [UCI Open University Learning Analytics dataset](https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset), Kuzilek, Hlosta & Zdrahal (2015), DOI 10.24432/C5KK69, CC BY 4.0. Pipeline hiện tại dùng schema OULAD notebook ngày 27 với 33 feature; thời điểm khả dụng của assessment score chưa được xác minh, nên vẫn có nguy cơ temporal leakage.

## Benchmark bốn mô hình

| Model | PR-AUC | ROC-AUC | Recall | Precision | F1-Score | Alert Rate | Threshold |
|---|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression (Baseline) | 0.661982 | 0.715818 | 0.810405 | 0.547549 | 0.653537 | 0.650906 | 0.405816 |
| Random Forest | 0.691697 | 0.734474 | 0.793353 | 0.563250 | 0.658787 | 0.619447 | 0.395000 |
| XGBoost | 0.704109 | 0.743609 | 0.860694 | 0.540080 | 0.663695 | 0.700858 | 0.347833 |
| LightGBM | 0.704899 | 0.745590 | 0.791474 | 0.575376 | 0.666342 | 0.604957 | 0.411109 |

Các threshold và metric trong bảng benchmark được ghi nguyên theo kết quả đầu vào; chưa có thông tin về cách tối ưu threshold hoặc tập dùng để chọn threshold trong lần chạy này.

## Audit chiến lược chia dữ liệu

| Splitting Strategy | PR-AUC | ROC-AUC | Recall | Precision | F1-Score |
|---|---:|---:|---:|---:|---:|
| Random Row Split (rò rỉ cao) | 0.742324 | 0.778392 | 0.673377 | 0.676713 | 0.675041 |
| GroupKFold `id_student` (chống rò rỉ ID) | 0.734452 | 0.759416 | 0.660377 | 0.654472 | 0.657411 |
| Temporal Split 2013→2014 | 0.704899 | 0.745590 | 0.672977 | 0.626868 | 0.649104 |

Audit này được trình bày riêng với benchmark bốn mô hình. Chưa có mô tả đầy đủ về mô hình được chấm, cách gộp fold, threshold và số lượng mẫu của từng split; do đó không diễn giải chênh lệch giữa hai bảng như một phép so sánh trực tiếp.

## LightGBM confusion matrix

Thứ tự nhãn theo quy ước scikit-learn `[0, 1]` (hàng là nhãn thật, cột là nhãn dự đoán):

```text
[[4773, 4042],
 [1443, 5477]]
```

Tương ứng TN=4.773, FP=4.042, FN=1.443, TP=5.477. Tổng số mẫu trong ma trận là 15.735.

## Artifact và truy xuất

Ứng dụng hiện nạp `src/learnguard/model_pipeline.joblib`; SHA-256 của file trong repository là `4732ce05bf02ad68959ccbd0001d1e4d40cb84886b66f7d1704890c9db395b0c`. Một báo cáo notebook khác nêu hash `f7335c822e2858219fd1541095448435eadb2fd225f16a555fde07bd3293cb15`, nhưng chưa có bằng chứng liên kết hash đó với artifact đang phục vụ. Các chỉ số trong card này không được tự động gắn cho `.joblib` hiện tại; cần đánh giá riêng đúng file và cohort.

## Giới hạn và sử dụng

- Notebook/source output và checksum dataset của lần chạy mới chưa được cung cấp để tái lập độc lập các metric.
- Audit cho thấy PR-AUC/ROC-AUC giảm từ Random Row Split sang GroupKFold và Temporal Split; đánh giá ngẫu nhiên theo dòng không đại diện cho dự báo sinh viên mới hoặc kỳ học tương lai.
- Feature assessment có nguy cơ temporal leakage vì dữ liệu OULAD không xác nhận thời điểm công bố điểm so với cutoff ngày 27.
- SHAP mô tả đóng góp của feature vào dự đoán của mô hình, không chứng minh quan hệ nhân quả.
- Cố vấn học tập là người ra quyết định can thiệp cuối cùng (Human-in-the-Loop). Các metric này không tự phê duyệt mô hình cho vận hành/pilot; cần xác nhận workload, mục tiêu recall, fairness và đánh giá trên cohort phù hợp.
