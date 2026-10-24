# Runbook local

1. Cài dependency theo README. Đặt OULAD CSV trong `data/raw` và ghi lại nguồn/giấy phép.
2. `python -m learnguard.cli prepare` tạo `features_day27.csv` và `data_manifest.json` có checksum.
3. `python -m learnguard.cli train` tạo model `.joblib` và manifest JSON ở `artifacts/models`. Xem validation/test metrics và split trước khi chấp thuận model. Script hiện chọn model theo F1 validation; đây là policy tạm.
4. `python -m learnguard.cli batch-predict --manifest artifacts/models/<model>.json` import dự báo. Lệnh lặp với cùng dataset/model không tạo thêm run.
5. `python -m learnguard.cli serve`, sau đó `streamlit run dashboard/app.py`. Cấu hình token trong `.env`.

LLM mặc định là `none` và brief sẽ có `BRIEF_FALLBACK`. Chỉ đặt `LEARNGUARD_LLM_PROVIDER=openai`, API key và model sau khi nhóm phê duyệt guidelines và quyền gửi context. Adapter dùng Structured Outputs của [OpenAI Responses API](https://developers.openai.com/api/docs/guides/structured-outputs), sau đó validator kiểm tra lại các câu/bằng chứng trước khi lưu. Provider lỗi hoặc output không hợp lệ đều chuyển sang fallback có nhãn.

Để chạy container: `docker compose up --build`. Dashboard tại `http://127.0.0.1:8501`. Chạy ETL/training trong container với `docker compose run --rm backend python -m learnguard.cli prepare` và lệnh `train`/`batch-predict` tương ứng. Mount `data` và `artifacts` giữ lại output; SQLite ở volume `state`.

Sau khi seed hoặc batch import, chạy `python scripts/smoke_test.py --cohort "CCC|2014J"` để kiểm tra service và API danh sách dự báo. Đổi cohort theo dữ liệu đã nhập.

## Sự cố

- Model artifact thiếu/sai checksum: batch dừng trước khi ghi DB; khôi phục artifact và manifest khớp checksum, chạy lại idempotently.
- DB lỗi: `/health` trả 503 khi không truy cập được schema. Dừng ghi, sao lưu DB, phục hồi từ bản backup đã kiểm tra và kiểm tra `audit_events`/số predictions.
- Brief provider lỗi: fallback có status `BRIEF_FALLBACK`; dự báo vẫn xem được. Không coi fallback là output LLM được xác thực.
- Leakage phát hiện: dừng sử dụng artifact liên quan, tái tạo snapshot/model bằng dữ liệu đúng cutoff, kiểm tra lại manifest và chỉ import với model version mới.

Lệnh sao lưu SQLite khi service dừng: `python -c "import sqlite3; src=sqlite3.connect('learnguard.db'); dst=sqlite3.connect('learnguard.backup.db'); src.backup(dst); dst.close(); src.close()"`. Phục hồi cần xác nhận phiên bản DB/schema và kiểm tra event count.
