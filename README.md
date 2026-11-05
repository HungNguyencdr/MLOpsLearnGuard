# LearnGuard

LearnGuard hỗ trợ cố vấn học tập xem dự báo nguy cơ không hoàn thành học phần, kiểm tra bằng chứng và ghi nhận quyết định hỗ trợ. Mỗi dự báo gắn với `(id_student, code_module, code_presentation)` và dùng dữ liệu đến hết ngày 27. Quyết định hỗ trợ thuộc về cố vấn.

## Chạy local

Yêu cầu Python 3.10+ và Node.js 20.9+.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
Copy-Item .env.example .env
# Local/dev: tạo hai bearer token riêng (>= 32 ký tự), điền ADMIN/ADVISOR,
# rồi sao chép advisor token vào LEARNGUARD_API_TOKEN trong .env.
.venv\Scripts\python -m learnguard.cli init-db
.venv\Scripts\python -m learnguard.cli seed-demo
.venv\Scripts\python -m learnguard.cli serve
```

Trong terminal khác, chạy giao diện Next.js:

```powershell
cd src/web
Copy-Item .env.example .env.local
# Chỉ dùng local/dev: điền LEARNGUARD_API_TOKEN trong .env.local bằng advisor token.
npm ci
npm run dev
```

Mở [http://localhost:3000](http://localhost:3000). Có thể chạy cả hai dịch vụ bằng `docker compose up --build`.

Token mẫu để trống có chủ đích. Shared bearer token chỉ dùng trong local/development. Cho người dùng tổ chức, cấu hình `LEARNGUARD_AUTH_MODE=oidc` cùng issuer/client credentials/JWKS/audience/role claim; backend từ chối token không hợp lệ và user chưa active. Next.js giữ access token trong session Auth.js được mã hóa server-side; browser không nhận advisor token. OIDC cần HTTPS và redirect URI `https://<host>/api/auth/callback/organization` đã đăng ký ở IdP.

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
