# Trạng thái

## Hiện trạng mã nguồn (đối chiếu ngày 2026-12-01)

Đây là bản tóm tắt theo cây mã ở nhánh `FinalReport` sau merge commit `55a322b` (hai parent `916e71d` và `68857b0`). Phần mã ngoài báo cáo không khác `origin/main` tại mốc đó. Các mốc bên dưới là lịch sử kiểm chứng ở thời điểm tương ứng; không suy diễn kết quả kiểm thử cũ thành kết quả của commit hiện tại.

| Phần | Hiện có trong repository | Giới hạn cần nhớ |
|---|---|---|
| Ứng dụng và lưu trữ | Next.js 16/React 19 tại `src/web`, Flask API tại `src/learnguard/api.py`; Compose gồm `postgres` (17), `migrate`, `backend`, `web`. Host local còn hỗ trợ SQLite. | Compose local dùng Flask development server; môi trường nhiều người dùng, TLS và IdP thực cần kiểm chứng riêng. |
| Dữ liệu và ML | CLI nạp OULAD vào PostgreSQL, tạo snapshot ngày 27 với 33 feature, báo cáo PSI `drift_report.json`, chạy batch qua `model_pipeline.joblib` và lưu provenance/evidence. | Artifact phục vụ hiện là một pipeline LightGBM; không có lựa chọn LR trong lệnh batch hiện tại. Drift `INVESTIGATE` cần người phụ trách xem xét; threshold, fairness và nguy cơ leakage từ thời điểm công bố điểm assessment chưa được phê duyệt cho can thiệp thực tế. |
| Cố vấn và assistant | API có brief/review/case decision/intervention/follow-up và thread/message/feedback. Chat hỗ trợ history, idempotency key tùy chọn, phân quyền theo thread; SSE chỉ phát nội dung sau bước kiểm tra/fallback. | Khóa tuần tự thread nằm trong một process; chưa có bảo đảm thứ tự giữa nhiều worker. Kiểm tra claim bằng quy tắc không chứng minh được mọi suy luận ngôn ngữ tự nhiên. Provider ngoài chỉ bật khi cấu hình và phê duyệt chia sẻ dữ liệu. |
| Kiểm thử | `.github/workflows/ci.yml` chạy Ruff, Python suite với PostgreSQL service, và frontend lint/typecheck/unit/build/Playwright mock. | Đây là cấu hình CI trong repo, không phải xác nhận một run đã xanh ở commit này. E2E frontend dùng mock API; tích hợp IdP/provider và quy trình vận hành production chưa được xác minh tại đây. |

Hướng dẫn chạy hiện hành: [README dự án](../../README.md), [runbook](runbook.md), [API contract](../contracts/api-contracts.md) và [LLM contract](../contracts/assistant-llm-contract.md). Các tài liệu trong `planning/`, `reports/` và phần mốc cũ bên dưới giữ vai trò kế hoạch hoặc bằng chứng lịch sử.

## Nhật ký lịch sử

Ngày 2026-11-06: thiết lập notebook cho nhóm làm trên Kaggle. `scripts/download_oulad.py` giải nén đủ bảy CSV (bổ sung `vle.csv` mà notebook cần); `scripts/ouladdataminer.ipynb` tự dò `/kaggle/input` hoặc `data/raw` nên bỏ được đường dẫn hardcode, đọc CSV với `na_values=["?"]` giống ETL, ghi `.pkl` vào `/kaggle/working` và có `scripts/kernel-metadata.json` để push bằng CLI. Quy trình tạo dataset, chia sẻ, pin version và lấy output ghi ở [Kaggle cho nhóm](../data-ml/kaggle-team-setup.md). Đã chạy cell nạp dữ liệu trên `data/raw` thật: cohort 27.553 dòng, target 44,16%; chưa chạy lại toàn bộ notebook trên Kaggle. Lưu ý: `pandas 2.3.3` trên Python 3.14 của `.venv` local trả index MultiIndex sai ở `pivot_table` (làm `df_final` thành 53.225 dòng), nên chỉ chạy notebook với Python 3.10–3.13; feature/model/threshold không đổi.

Ngày 2026-11-05: hoàn thiện nhập OULAD vào PostgreSQL với dataset fingerprint/version, content checksum, số hàng và idempotency; `prepare` đọc đúng bản đã pin và kiểm tra lại checksum/số hàng; `prediction_runs`/`feature_snapshots` lưu dataset version, source checksum, feature schema, cutoff và thời điểm chạy. Đã kiểm chứng trên PostgreSQL 16 dựng tạm với fixture CSV tổng hợp: import lặp 1 bản ghi, batch-predict lặp idempotent, evidence truy được về snapshot/model/dataset. Chưa chạy lại toàn bộ OULAD thật; không đổi feature/model/threshold. Chi tiết và câu hỏi product owner trong [rà soát nhập liệu](../data-ml/data-ingestion-review.md).

Ngày 2026-10-30: chuyển engine chính sang `.pkl` từ `scripts/ouladdataminer.ipynb`, tái tạo 33 feature và cohort 27.553 dòng từ OULAD. Lệnh `batch-predict` dùng LightGBM mặc định hoặc LR, không train lại. Chấm lại đúng test split của notebook bằng hai file `.pkl`: LightGBM F1 0,6928, PR-AUC 0,7515; LR F1 0,6633, PR-AUC 0,6983, trùng số liệu notebook. Đã import thử 27.553 dự báo và 82.659 evidence vào DB riêng, xác nhận API cohort/detail/evidence 200 và fallback brief 201. Bộ test backend 17/17, Next build thành công. Các kết quả 6 feature bên dưới là lịch sử prototype. Điểm assessment có nguy cơ temporal leakage vì OULAD thiếu ngày công bố điểm.

Prototype đã có data pipeline, training/inference, API, adapter OpenAI tùy chọn, fallback brief, review/audit, Dashboard, Docker Compose và test. Bộ test tự động dùng fixture; ETL/training và một lần thử API đã chạy trên OULAD thật. Các gate sản phẩm/vận hành vẫn cần review của nhóm và kiểm chứng trong môi trường triển khai.

Ngày 2026-10-23: đã xác minh nguồn UCI OULAD, tải qua container, ghi checksum, tạo 27.435 snapshot thật và train/đánh giá hai model. Logistic Regression được chọn theo F1 validation; xem [model card](../data-ml/model-card.md). Đã nhập 27.435 dự báo và 82.305 risk factors vào SQLite, thử API/brief với một dự báo thật và human review trên bản ghi synthetic. G1 đạt về mặt kỹ thuật; threshold có workload cao nên chưa phê duyệt model để sử dụng thực tế. G2 còn thiếu review trên dữ liệu thật bởi cố vấn và đánh giá brief từ provider/guidelines chính thức.

Docker Compose build thành công sau khi bổ sung `libgomp1` cho LightGBM trên Linux. Backend/Dashboard trả HTTP 200; DB của container cũng đã nhận 27.435 dự báo thật và một bản ghi synthetic để thử UI. Chưa có kiểm chứng hiệu năng dài hạn, SLO hoặc rubric đánh giá LLM từ người dùng.

Intervention và follow-up đã có API/UI thủ công, chỉ sau quyết định `intervene` của cố vấn; các thao tác đều tạo audit event. Test có ca DB unavailable → health 503 → phục hồi 200.

Smoke test cuối: container backend và Dashboard đều trả HTTP 200; cohort `CCC|2014J` trả 1.992 dự báo. Trên bản ghi synthetic, tạo brief → approve → quyết định intervene → tạo intervention → ghi follow-up đều trả HTTP 201. Streamlit AppTest hiển thị bảng/form và không có exception. Đây là kiểm tra local prototype, chưa phải nghiệm thu với cố vấn thật.
