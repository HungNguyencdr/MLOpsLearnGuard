# LearnGuard

Prototype cảnh báo sớm nguy cơ không hoàn thành học phần, theo [kế hoạch triển khai](LEARNGUARD_IMPLEMENTATION_PLAN.md). Mỗi dự báo thuộc một bộ `(id_student, code_module, code_presentation)` và chỉ dùng dữ liệu từ ngày 0 đến hết ngày 27. Quyết định hỗ trợ luôn do cố vấn thực hiện.

## Chạy nhanh

Yêu cầu Python 3.10+.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
Copy-Item .env.example .env
.venv\Scripts\python -m unittest discover -s tests -v
.venv\Scripts\python -m learnguard.cli init-db
.venv\Scripts\python -m learnguard.cli seed-demo
.venv\Scripts\python -m learnguard.cli serve
```

Ở terminal khác:

```powershell
$env:LEARNGUARD_API_TOKEN='change-me-advisor'
streamlit run dashboard/app.py
```

`seed-demo` chỉ tạo bản ghi **SYNTHETIC DEMO**, không phải dự báo ML. Xem [hướng dẫn dữ liệu](data/README.md) và [quy trình chạy OULAD](docs/runbook.md) để tạo dự báo thật. Không nên dùng dự báo này để ra quyết định học vụ hoặc kết luận về một cá nhân.

Để chạy OULAD thật: `python scripts/download_oulad.py`, rồi `python -m learnguard.cli prepare`, `train` và `batch-predict --manifest <đường dẫn manifest model>`.

## Thành phần

- `learnguard/data.py`: kiểm tra OULAD và tạo feature snapshot tại ngày 27.
- `learnguard/ml.py`: train Logistic Regression và LightGBM cùng split, chọn threshold trên validation, đánh giá held-out test, sinh artifact và SHAP evidence.
- `learnguard/api.py`, `learnguard/db.py`: Flask REST API, SQLite, RBAC tối thiểu, review và audit.
- `learnguard/advisor.py`: structured brief, validator và rule-based fallback.
- `dashboard/app.py`: Streamlit, chỉ truy cập backend API.

Các quyết định còn cần dữ liệu hoặc xác nhận của nhóm được ghi trong [decisions](docs/decisions.md). Trạng thái triển khai thực tế ở [progress](docs/progress.md).
