# LearnGuard

LearnGuard hỗ trợ cố vấn học tập xem dự báo nguy cơ không hoàn thành học phần, kiểm tra bằng chứng và ghi nhận quyết định hỗ trợ. Mỗi dự báo gắn với `(id_student, code_module, code_presentation)` và dùng dữ liệu đến hết ngày 27. Quyết định hỗ trợ thuộc về cố vấn.

## Chạy local

Yêu cầu Python 3.10+ và Node.js 20.9+.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
Copy-Item .env.example .env
# Tạo hai bearer token riêng bằng bộ sinh ngẫu nhiên an toàn (>= 32 ký tự),
# rồi điền LEARNGUARD_ADMIN_TOKEN và LEARNGUARD_ADVISOR_TOKEN vào .env.
.venv\Scripts\python -m learnguard.cli init-db
.venv\Scripts\python -m learnguard.cli seed-demo
.venv\Scripts\python -m learnguard.cli serve
```

Trong terminal khác, chạy giao diện Next.js:

```powershell
cd src/web
Copy-Item .env.example .env.local
# Điền LEARNGUARD_API_TOKEN trong .env.local bằng đúng advisor token ở .env.
npm ci
npm run dev
```

Mở [http://localhost:3000](http://localhost:3000). Có thể chạy cả hai dịch vụ bằng `docker compose up --build`.

Token mẫu để trống có chủ đích. Backend từ chối khởi động nếu token thiếu, ngắn hơn 32 ký tự hoặc dùng chung cho advisor/admin. Không mở giao diện local này ra mạng: Next.js route handlers hiện dùng một advisor credential phía server và chưa xác thực từng người dùng. Cần OIDC hoặc reverse proxy có xác thực trước khi triển khai cho nhiều người dùng.

`seed-demo` chỉ tạo bản ghi **SYNTHETIC DEMO**. Xem [runbook](docs/runbook.md) để tạo 33 feature từ OULAD và import dự báo bằng model `.pkl` đã cung cấp; không cần huấn luyện lại. Dự báo là tín hiệu hỗ trợ, không phải kết luận về một sinh viên.

## Cấu trúc

- `src/learnguard/`: backend Flask, dữ liệu, ML, advisor và hợp đồng nghiệp vụ.
- `src/web/`: giao diện Next.js duy nhất; `src/web/src/components/` chia theo luồng sản phẩm.
- `tests/`: kiểm thử backend.
- `scripts/`: công cụ vận hành.
- `data/`, `artifacts/`: dữ liệu và model artifact tại local.
- `docs/`: tài liệu hiện hành và tài liệu gốc trong `docs/reference/`.

Xem [kiến trúc hiện hành](docs/ui-migration.md), [API contracts](docs/api-contracts.md) và [mục lục tài liệu](docs/README.md).

LightGBM trong `src/learnguard/lgb_model.pkl` là engine mặc định; có thể chọn Logistic Regression bằng `--model lr`. Xem [mô tả model](docs/pretrained-models.md) và giới hạn về thời điểm công bố điểm bài tập.
