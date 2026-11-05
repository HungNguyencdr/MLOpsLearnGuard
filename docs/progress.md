# Trạng thái

Ngày 2026-11-05: hoàn thiện nhập OULAD vào PostgreSQL với dataset fingerprint/version, content checksum, số hàng và idempotency; `prepare` đọc đúng bản đã pin và kiểm tra lại checksum/số hàng; `prediction_runs`/`feature_snapshots` lưu dataset version, source checksum, feature schema, cutoff và thời điểm chạy. Đã kiểm chứng trên PostgreSQL 16 dựng tạm với fixture CSV tổng hợp: import lặp 1 bản ghi, batch-predict lặp idempotent, evidence truy được về snapshot/model/dataset. Chưa chạy lại toàn bộ OULAD thật; không đổi feature/model/threshold. Chi tiết và câu hỏi product owner trong [rà soát nhập liệu](data-ingestion-review.md).

Ngày 2026-10-30: chuyển engine chính sang `.pkl` từ `scripts/ouladdataminer.ipynb`, tái tạo 33 feature và cohort 27.553 dòng từ OULAD. Lệnh `batch-predict` dùng LightGBM mặc định hoặc LR, không train lại. Chấm lại đúng test split của notebook bằng hai file `.pkl`: LightGBM F1 0,6928, PR-AUC 0,7515; LR F1 0,6633, PR-AUC 0,6983, trùng số liệu notebook. Đã import thử 27.553 dự báo và 82.659 evidence vào DB riêng, xác nhận API cohort/detail/evidence 200 và fallback brief 201. Bộ test backend 17/17, Next build thành công. Các kết quả 6 feature bên dưới là lịch sử prototype. Điểm assessment có nguy cơ temporal leakage vì OULAD thiếu ngày công bố điểm.

Prototype đã có data pipeline, training/inference, API, adapter OpenAI tùy chọn, fallback brief, review/audit, Dashboard, Docker Compose và test. Bộ test tự động dùng fixture; ETL/training và một lần thử API đã chạy trên OULAD thật. Các gate sản phẩm/vận hành vẫn cần review của nhóm và kiểm chứng trong môi trường triển khai.

Ngày 2026-10-23: đã xác minh nguồn UCI OULAD, tải qua container, ghi checksum, tạo 27.435 snapshot thật và train/đánh giá hai model. Logistic Regression được chọn theo F1 validation; xem [model card](model-card.md). Đã nhập 27.435 dự báo và 82.305 risk factors vào SQLite, thử API/brief với một dự báo thật và human review trên bản ghi synthetic. G1 đạt về mặt kỹ thuật; threshold có workload cao nên chưa phê duyệt model để sử dụng thực tế. G2 còn thiếu review trên dữ liệu thật bởi cố vấn và đánh giá brief từ provider/guidelines chính thức.

Docker Compose build thành công sau khi bổ sung `libgomp1` cho LightGBM trên Linux. Backend/Dashboard trả HTTP 200; DB của container cũng đã nhận 27.435 dự báo thật và một bản ghi synthetic để thử UI. Chưa có kiểm chứng hiệu năng dài hạn, SLO hoặc rubric đánh giá LLM từ người dùng.

Intervention và follow-up đã có API/UI thủ công, chỉ sau quyết định `intervene` của cố vấn; các thao tác đều tạo audit event. Test có ca DB unavailable → health 503 → phục hồi 200.

Smoke test cuối: container backend và Dashboard đều trả HTTP 200; cohort `CCC|2014J` trả 1.992 dự báo. Trên bản ghi synthetic, tạo brief → approve → quyết định intervene → tạo intervention → ghi follow-up đều trả HTTP 201. Streamlit AppTest hiển thị bảng/form và không có exception. Đây là kiểm tra local prototype, chưa phải nghiệm thu với cố vấn thật.
