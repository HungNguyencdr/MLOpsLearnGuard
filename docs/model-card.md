# Model card lịch sử — prototype 6 feature (chạy ngày 2026-10-23)

Tài liệu này ghi kết quả prototype trước khi chuyển engine chính sang hai file `.pkl` của notebook. Không dùng các số liệu dưới đây để mô tả model hiện tại; xem [engine hiện tại](pretrained-models.md).

Nguồn: [UCI Open University Learning Analytics dataset](https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset), Kuzilek, Hlosta & Zdrahal (2015), DOI 10.24432/C5KK69, CC BY 4.0. SHA-256 archive: `f2ed1902616c1fe8d2824d872c0b7d2d72be435bf0124d077044fe4be2c6d3e4`. SHA-256 snapshot: `7ab4c5b2b522789b41a56340e901af20e2e65904ca0b2fdebbe5169efd0f4096`.

## Dữ liệu và protocol

- Đơn vị: sinh viên–module–presentation; 27.435 snapshot hợp lệ tại hết ngày 27, gồm 12.057 ca at-risk (`Fail` hoặc `Withdrawn` sau cutoff) và 15.378 ca còn lại.
- 5.065 enrollment không còn hợp lệ tại cutoff; 93 ca có nhãn thiếu/mâu thuẫn bị loại. 1.186 snapshot không có hoạt động LMS trong giai đoạn quan sát.
- Feature chỉ gồm tổng click, số ngày hoạt động và click theo bốn tuần từ `studentVle`. Không dùng outcome, điểm assessment, thông tin sau cutoff hoặc thuộc tính cá nhân.
- Split theo `id_student`, seed 42: train 16.476, validation 5.498, test 5.461. Transformer được fit trên train; threshold chọn trên validation bằng F1, sau đó đánh giá một lần trên test.

## Kết quả

| Model | Validation F1 | Validation PR-AUC | Threshold chọn từ validation |
|---|---:|---:|---:|
| Logistic Regression | 0,637 | 0,616 | 0,356 |
| LightGBM | 0,636 | 0,620 | 0,301 |

Logistic Regression được chọn theo policy F1 validation hiện tại; chênh lệch F1 chỉ khoảng 0,001, nên đây không phải bằng chứng model này vượt trội ổn định. Version artifact: `logistic_regression-7ab4c5b2b522`.

| Test metric của model được chọn | Giá trị |
|---|---:|
| Precision | 0,503 |
| Recall | 0,811 |
| F1 | 0,621 |
| PR-AUC | 0,602 |
| FPR | 0,615 |
| Flagged fraction | 0,700 |
| Precision@10% | 0,724 |
| Recall@10% | 0,167 |
| Confusion matrix | TN 1.190; FP 1.901; FN 447; TP 1.923 |

Trong test, module `FFF|2013B` có recall 0,621 trên 140 ca dương; `AAA|2013J` có precision 0,275 nhưng chỉ 17 ca dương. Báo cáo đầy đủ theo 22 presentation nằm trong manifest model ở `artifacts/models/` (artifact không commit).

## Giới hạn và quyết định tiếp theo

Threshold hiện gắn cờ khoảng 70% cohort và tạo nhiều false positive; cần xác nhận reviewer capacity trước khi dùng làm danh sách ưu tiên. Vẫn có 447 false negative trên test. Dữ liệu OULAD cũ và chỉ có LMS click nên khả năng chuyển sang học phần/LMS khác chưa được chứng minh. SHAP diễn giải đóng góp của feature đối với model, không xác định nguyên nhân học tập hay phẩm chất cá nhân. Cố vấn phải tự xem xét trước mọi quyết định hỗ trợ.

Chưa có đánh giá rubric của brief từ provider thật, SLO, hoặc kiểm thử trên cohort mới. Model này chỉ là kết quả prototype cần review, chưa được duyệt cho vận hành thực tế.
