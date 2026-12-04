# Đo độ trễ suy luận của bốn mô hình

## Kết quả

Đo trên cùng tập Golden Test gồm 1.000 dòng và 33 đặc trưng, bằng cách gọi `predict_proba` trên toàn bộ pipeline. Thời gian bao gồm bước tiền xử lý nằm trong pipeline; không gồm đọc CSV, SHAP, ghi cơ sở dữ liệu hoặc xử lý API.

| Mô hình | Median cho batch 1.000 dòng | Quy đổi mỗi dòng trong batch | Thông lượng | Một dòng p50 / p95 | Nạp artifact |
|---|---:|---:|---:|---:|---:|
| Logistic Regression | 3,96 ms | 0,00396 ms | 252.442 dòng/giây | 2,98 / 3,77 ms | 572,23 ms |
| Random Forest | 90,06 ms | 0,09006 ms | 11.104 dòng/giây | 59,44 / 63,82 ms | 138,78 ms |
| XGBoost | 22,03 ms | 0,02203 ms | 45.385 dòng/giây | 14,49 / 19,21 ms | 33,26 ms |
| LightGBM | 7,65 ms | 0,00765 ms | 130.729 dòng/giây | 3,63 / 4,26 ms | 36,07 ms |

Số liệu chi tiết có thể đọc bằng máy nằm trong [`model_latency_results.csv`](model_latency_results.csv).

## Cách đo

- Dùng bốn pipeline đã xuất: `joblib/lr_pipeline.joblib`, `rf_pipeline.joblib`, `xgb_pipeline.joblib`, `lgb_pipeline.joblib`. Không huấn luyện, tinh chỉnh hay ghi lại model.
- Mỗi model nhận cùng 1.000 dòng; các cột được sắp theo `model.feature_names_in_`.
- Thực hiện một lượt chạy batch khởi động, không tính vào kết quả; sau đó đo 10 lần batch bằng đồng hồ độ phân giải cao. Giá trị batch báo cáo là median.
- Đo đường gọi từng dòng 90 lần: 30 dòng đầu, lặp ba lượt. p50 là median; p95 dùng phương pháp nearest-rank.
- Đo thời gian nạp artifact riêng. Con số này không cộng vào thời gian dự đoán.
- Môi trường: Python 3.12.16, scikit-learn 1.6.1, XGBoost 3.4.1, LightGBM 4.7.0, NumPy 2.2.6, pandas 2.3.3, joblib 1.6.0; Linux x86_64, 12 CPU logic.

## Nhận xét

LightGBM mất khoảng 7,65 ms cho batch 1.000 mẫu, nhanh hơn Random Forest và XGBoost trong phép đo này. Logistic Regression nhanh nhất, còn Random Forest chậm nhất và có artifact lớn nhất (72,4 MB). Số đo của XGBoost dao động đáng kể giữa các lượt batch (11,17–36,95 ms); số lần lặp hiện tại chưa đủ để kết luận về độ trễ đuôi ổn định.

`Quy đổi mỗi dòng trong batch` là thời gian batch chia cho 1.000, không phải độ trễ của một yêu cầu đơn. Độ trễ yêu cầu đơn được ghi riêng ở cột p50/p95.

Đây là số đo cục bộ trên một máy, một tiến trình và một workload nhỏ; không phải cam kết SLA production. Kết quả có thể khác khi tải đồng thời, tranh chấp CPU, kích thước batch lớn hơn hoặc đo cold-start. Các thành phần API, SHAP và cơ sở dữ liệu chưa được tính. Thời gian nạp Logistic Regression (572 ms) cao bất thường so với ba artifact còn lại; nên đo thêm nếu cold-start là tiêu chí quan trọng.

## Kết luận

Trong bốn artifact đã đo, LightGBM có độ trễ batch thấp nhất trong nhóm boosting. Random Forest tốn thời gian suy luận cao nhất. Kết quả độ trễ chỉ mô tả hiệu năng tính toán của các artifact này, không chứng minh chất lượng dự đoán hay tính hợp lệ thời gian của dữ liệu.
