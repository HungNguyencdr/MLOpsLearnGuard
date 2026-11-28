# LearnGuard — Hệ Thống Hỗ Trợ Ra Quyết Định Cố Vấn Học Tập

LearnGuard là nền tảng AI/ML hỗ trợ **Cố vấn học tập** nhận diện sớm nguy cơ sinh viên không hoàn thành học phần, giải thích các yếu tố đóng góp vào dự báo bằng SHAP, xem xét bằng chứng và đưa ra quyết định can thiệp kịp thời.

Mỗi dự báo được gắn chặt với bộ ba định danh `(id_student, code_module, code_presentation)` và tính toán dựa trên dữ liệu tích lũy đến hết **ngày 27** của học kỳ (mốc can thiệp sớm OULAD). Quyết định can thiệp cuối cùng luôn thuộc về Cố vấn học tập (Human-in-the-loop).

---

## Tính Năng Chính

* **Tổng quan Cohort (Dashboard)**: Theo dõi số lượng hồ sơ trong cohort, tỷ lệ sinh viên vượt ngưỡng rủi ro, tiến độ dự báo và danh sách hồ sơ cần ưu tiên xem trước.
* **Hồ sơ Sinh viên & Bằng chứng (Student Profile & Evidence)**:
  * Điểm dự báo rủi ro trực quan kèm ngưỡng quyết định (`threshold`).
  * Phân tích các yếu tố đóng góp (Top SHAP risk factors) đối chiếu trực tiếp dữ liệu VLE, bài tập và hồ sơ nhập học.
  * Ngăn trượt tra cứu bằng chứng (`EvidenceDrawer`) chi tiết từng chỉ số.
  * Xem xét, chỉnh sửa và phê duyệt bản tóm tắt cố vấn (*Advisor Brief*).
  * Lịch sử ghi nhận quyết định can thiệp (*Intervention Timeline*).
* **Trợ lý AI Cố vấn Học tập (AI Assistant Workspace - `/assistant`)**:
  * Trợ lý hội thoại thông minh hỗ trợ phân tích tình hình học tập và đề xuất phương án can thiệp theo quy chế.
  * **Bộ lọc tra cứu nhanh**: Phân tách rõ theo **Sinh viên**, **Học phần** và **Học kỳ**.
  * **Quản lý hội thoại**: Danh sách cuộc trò chuyện dạng dọc, hỗ trợ tạo hội thoại mới và tìm kiếm lịch sử trao đổi.
  * **Bằng chứng tương tác (Interactive Citations)**: Trích dẫn `⚡ ev-xxx` trong phản hồi AI có thể bấm để mở ngay bảng bằng chứng chi tiết.
  * **Cơ chế hybrid an toàn**: Phối hợp LLM sinh nội dung cùng bộ quy tắc dự phòng (*Rule template fallback*) khi mất kết nối hoặc dữ liệu không chắc chắn.
  * **Giao diện Responsive**: Tối ưu hiển thị cho Desktop (bố cục 2 cột độc lập), Tablet và Mobile (Drawer trượt).

---

## Hướng Dẫn Cài Đặt & Khởi Chạy

### Yêu Cầu Hệ Thống
* **Docker & Docker Compose** (khuyên dùng để chạy đầy đủ stack)
* **Python**: 3.10 trở lên
* **Node.js**: 20.9 trở lên (khuyên dùng Node 20 LTS hoặc 22) & **npm**: 10+

---

### Bước 0: Thiết Lập Cấu Hình Môi Trường (`.env`)

Tại thư mục gốc của dự án, sao chép file mẫu:

```powershell
Copy-Item .env.example .env
```

Các biến môi trường quan trọng cần lưu ý trong `.env`:

```env
# 1. Cấu hình Cơ sở dữ liệu PostgreSQL
LEARNGUARD_POSTGRES_PORT=5433
LEARNGUARD_POSTGRES_DB=learnguard
LEARNGUARD_MIGRATOR_DB_PASSWORD=learnguard_migrator_secret_password_32char
LEARNGUARD_RUNTIME_DB_PASSWORD=learnguard_runtime_secret_password_32char
LEARNGUARD_DATABASE_URL=postgresql+psycopg://learnguard_runtime:learnguard_runtime_secret_password_32char@postgres:5432/learnguard

# 2. Token xác thực môi trường Local/Dev (tối thiểu 32 ký tự)
LEARNGUARD_ENV=development
LEARNGUARD_AUTH_MODE=token
LEARNGUARD_ADMIN_TOKEN=learnguard-admin-secret-token-local-dev-32chars
LEARNGUARD_ADVISOR_TOKEN=learnguard-advisor-secret-token-local-dev-32chars
LEARNGUARD_API_TOKEN=learnguard-advisor-secret-token-local-dev-32chars

# 3. Dùng model open-source chạy local qua Ollama (Docker Compose)
LEARNGUARD_LLM_PROVIDER=opensource
LEARNGUARD_OPENSOURCE_BASE_URL=http://host.docker.internal:11434/v1
LEARNGUARD_OPENSOURCE_MODEL=qwen2.5:3b
LEARNGUARD_OPENSOURCE_TIMEOUT_SECONDS=240
LEARNGUARD_LLM_PROVIDER_APPROVED=false
LEARNGUARD_LLM_DATA_SHARING_APPROVED=false
LEARNGUARD_LLM_GUIDELINES_APPROVED_VERSION=
```

> [!TIP]
> Cài Ollama trên máy host và chạy `ollama pull qwen2.5:3b`. Khi nhóm đã phê duyệt sử dụng model và dữ liệu, đặt hai cờ approval thành `true` và `LEARNGUARD_LLM_GUIDELINES_APPROVED_VERSION=local-provisional-v1`. Ollama local không cần API key. Khi chạy backend trực tiếp trên host thay vì Docker, dùng `http://127.0.0.1:11434/v1`.

---

### Phương Án 1: Khởi Chạy Bằng Docker Compose (Khuyên dùng)

Đây là cách nhanh nhất và chuẩn hóa nhất để chạy toàn bộ hệ thống gồm **PostgreSQL 17**, **Flask ML Backend**, và **Next.js Web Frontend**:

#### Bước 1: Khởi động toàn bộ các dịch vụ
```powershell
docker compose up -d --build
```
> [!NOTE]
> Container `migrate` sẽ tự động khởi tạo cấu trúc bảng (schema) và phân quyền cho PostgreSQL trong vòng vài giây.

#### Bước 2: Nạp dữ liệu vào Database (Bắt buộc cho máy mới)
Dữ liệu nằm trong Docker Volume (không commit lên Git), nên lần đầu khởi chạy PostgreSQL sẽ trống. Chọn **một** cách sau:

* **Cách A — Dữ liệu demo (dưới 5 giây, để kiểm tra UI/AI)**:
  ```bash
  docker compose exec backend python -m learnguard.cli seed-demo
  ```
  Tạo một sinh viên tổng hợp `DEMO|2026J` với `is_demo=true` (không phải kết quả ML thật).

* **Cách B — Toàn bộ OULAD thật (khuyến nghị)**:
  ```bash
  # 1. Tải bộ dữ liệu gốc OULAD vào data/raw/ (~10.9 triệu dòng nguồn)
  python scripts/download_oulad.py

  # 2. Trích xuất đặc trưng mốc ngày 27 → data/processed/features_day27.csv
  docker compose exec backend python -m learnguard.cli prepare

  # 3. Batch inference bằng LightGBM và ghi vào PostgreSQL
  docker compose exec backend python -m learnguard.cli batch-predict --model lgb
  ```
  Snapshot hiện tại (`dataset_version=oulad-14cded2b54332bcb`) tạo **27.553 hồ sơ / 22 cohort**; batch inference mất khoảng 2–3 phút và mỗi hồ sơ có 3 risk factor (SHAP). Số lượng phụ thuộc snapshot, nên luôn đối chiếu `COUNT(*)` với số dòng CSV thay vì hard-code con số kỳ vọng.

* **Cách C — Chuyển dữ liệu từ SQLite có sẵn sang PostgreSQL**:
  ```bash
  # Chạy trên host; LEARNGUARD_DATABASE_URL phải trỏ tới PostgreSQL (runtime user)
  python -m learnguard.cli migrate-sqlite-to-postgres --sqlite-db learnguard.db
  ```
  Importer copy theo thứ tự FK, dùng `ON CONFLICT DO NOTHING`, sau đó **verify từng bảng** bằng `COUNT(*)` + SHA-256 và kiểm tra FK violations. Chạy lại là no-op (idempotent). Source SQLite được mở read-only và không bị sửa. Lưu ý: chỉ migrate những gì có trong file SQLite nguồn — nếu file chỉ có dữ liệu demo thì PostgreSQL cũng chỉ nhận đúng bấy nhiêu bản ghi.

#### Bước 3: Kiểm tra dữ liệu, quyền và API

```bash
# Row count theo từng bảng
docker compose exec postgres psql -U learnguard_migrator -d learnguard -c "
SELECT 'risk_predictions' AS table_name, count(*) FROM public.risk_predictions
UNION ALL SELECT 'feature_snapshots', count(*) FROM public.feature_snapshots
UNION ALL SELECT 'risk_factors', count(*) FROM public.risk_factors"

# Alembic revision (API từ chối khởi động nếu khác 0003_audit_immutability)
docker compose exec postgres psql -U learnguard_migrator -d learnguard -c "SELECT version_num FROM alembic_version"

# Runtime role không có quyền DDL và không sửa/xóa được audit
docker compose exec postgres psql -U learnguard_migrator -d learnguard -c "SET ROLE learnguard_runtime; CREATE TABLE should_fail (i int)"
docker compose exec postgres psql -U learnguard_migrator -d learnguard -c "UPDATE audit_events SET action=action WHERE event_id=(SELECT event_id FROM audit_events LIMIT 1)"

# API trả cohort thật
curl -s -H "Authorization: Bearer $LEARNGUARD_ADVISOR_TOKEN" http://localhost:5000/api/v1/cohorts
```

#### Troubleshooting

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| `backend` restart loop, log `failed to resolve host 'postgres'` | container `postgres` đã dừng hoặc không cùng network | `docker compose up -d postgres` rồi `docker compose up -d backend`; kiểm tra `docker compose ps` |
| `bind: address already in use` ở cổng 5433 | một PostgreSQL khác đang giữ cổng | đổi `LEARNGUARD_POSTGRES_PORT` trong `.env` rồi `docker compose up -d postgres` |
| API báo `PostgreSQL schema is not migrated` | chưa chạy Alembic | `docker compose run --rm migrate` |
| API báo `migration revision is not supported` | DB đang ở revision cũ hơn code | `docker compose run --rm migrate` để upgrade lên head |
| `migrate` fail vì thiếu biến | compose bắt buộc `LEARNGUARD_POSTGRES_DB`, `LEARNGUARD_MIGRATOR_DB_PASSWORD`, `LEARNGUARD_RUNTIME_DB_PASSWORD`, `LEARNGUARD_ENV` | điền đủ trong `.env` theo `.env.example` |
| Cần reset dữ liệu PostgreSQL | volume giữ dữ liệu cũ | `docker compose down` rồi `docker volume rm mlopslearnguard_postgres` (**xóa toàn bộ dữ liệu**, chỉ làm khi chấp nhận mất) |

#### Các Cổng Truy Cập Dịch Vụ:
* **Giao diện Web Cố vấn**: [http://localhost:3000](http://localhost:3000) (tự động liên kết vai trò Cố vấn học tập).
* **Workspace Trợ lý AI**: [http://localhost:3000/assistant](http://localhost:3000/assistant).
* **Flask ML API**: [http://localhost:5000](http://localhost:5000) (kiểm tra sức khỏe tại `http://localhost:5000/ready`).
* **PostgreSQL Database**: `127.0.0.1:5433` (Database: `learnguard`) — chỉ binding loopback, không truy cập được từ máy khác.

```powershell
# Xem logs của các container
docker compose logs -f

# Dừng các dịch vụ
docker compose down
```

---

### Phương Án 2: Khởi Chạy Từng Thành Phần Trên Máy Host (Local Dev)

Nếu bạn muốn phát triển mã nguồn trực tiếp mà không đóng gói container:

#### 1. Khởi động Backend (Flask & ML Engine)

```powershell
# Khởi tạo và kích hoạt môi trường ảo Python
python -m venv .venv
.venv\Scripts\Activate.ps1    # Trên Windows PowerShell
# source .venv/bin/activate   # Trên Linux/macOS

# Cài đặt dependencies
pip install -e ".[dev]"

# Khởi tạo cơ sở dữ liệu và seed dữ liệu demo (hoặc chạy scripts/bootstrap_postgres.py nếu dùng Postgres)
python -m learnguard.cli init-db
python -m learnguard.cli seed-demo

# Khởi chạy Flask API Server (mặc định tại http://localhost:5000)
python -m learnguard.cli serve
```

#### 2. Khởi động Frontend (Next.js App)

Mở terminal mới tại thư mục `src/web`:

```powershell
cd src/web

# Cài đặt thư viện
npm ci

# Khởi chạy Next.js ở chế độ phát triển
npm run dev
```

Truy cập ứng dụng tại: **[http://localhost:3000](http://localhost:3000)**.

Token mẫu để trống có chủ đích. Shared bearer token chỉ dùng trong local/development. Cho người dùng tổ chức, cấu hình `LEARNGUARD_AUTH_MODE=oidc` cùng issuer/client credentials/JWKS/audience/role claim; backend từ chối token không hợp lệ và user chưa active. Next.js giữ access token trong session Auth.js được mã hóa server-side; browser không nhận advisor token. OIDC cần HTTPS và redirect URI `https://<host>/api/auth/callback/organization` đã đăng ký ở IdP.

`seed-demo` chỉ tạo bản ghi **SYNTHETIC DEMO**. Xem [runbook](docs/runbook.md) để tạo 33 feature từ OULAD và import dự báo bằng model `.pkl` đã cung cấp; không cần huấn luyện lại. Dữ liệu OULAD lấy bằng `python scripts/download_oulad.py`; cách cả nhóm chạy và cộng tác trên notebook bằng Kaggle (dataset, version pin, lấy `.pkl` về repo) ở [Kaggle cho nhóm](docs/kaggle-team-setup.md). LightGBM trong `src/learnguard/lgb_model.pkl` là engine mặc định; có thể chọn Logistic Regression bằng `--model lr`. Dự báo là tín hiệu hỗ trợ, không phải kết luận về một sinh viên.

---

### 3. Chạy Bằng Docker Compose (Tùy Chọn)

Bạn có thể chạy đồng thời cả Backend và Frontend qua Docker:

```bash
docker compose up --build
```

---

## Kiểm Thử & Kiểm Soát Chất Lượng (Quality Gate)

### Frontend (`src/web`)
Tại thư mục `src/web`, chạy các bộ lệnh kiểm tra:

```powershell
# Kiểm tra TypeScript typecheck
npm run typecheck

# Kiểm tra cú pháp và quy chuẩn code (ESLint 9)
npm run lint

# Chạy Unit & Component Tests (Vitest)
npm run test:unit

# Chạy kiểm thử End-to-End toàn diện (Playwright với mock API)
npm run test:e2e:mock

# Kiểm tra đóng gói build sản phẩm
npm run build
```

### Backend (`src/learnguard`)
Tại thư mục gốc dự án:

```powershell
# Chạy toàn bộ unit test Python (SQLite mặc định)
python -m unittest discover -s tests -p "test_*.py"

# Kiểm tra định dạng và style code bằng Ruff
ruff check .
ruff format --check src/learnguard tests scripts

# Integration test PostgreSQL (cần một database tạm, không dùng DB đang vận hành)
# LEARNGUARD_TEST_POSTGRES_URL=postgresql://learnguard_migrator:<password>@127.0.0.1:5433/learnguard_test
# python -m unittest discover -s tests -p "test_postgres_oulad.py" -v
```

---

## Cấu Trúc Mã Nguồn

```text
LearnGuard/
├── .github/workflows/          # CI/CD Workflows (GitHub Actions kiểm thử Python & Next.js)
├── data/                       # Dữ liệu OULAD và database SQLite cục bộ
├── artifacts/                  # Mô hình học máy đã huấn luyện (.pkl)
├── docs/                       # Tài liệu thiết kế hệ thống, API và quy chuẩn
│   ├── frontend/               # Tài liệu chuyên sâu giao diện người dùng
│   ├── api-contracts.md        # Hợp đồng API giữa Frontend và Backend
│   ├── runbook.md              # Hướng dẫn tiền xử lý dữ liệu và vận hành
│   ├── pretrained-models.md    # Đặc tả mô hình LightGBM / LR và ngưỡng cutoff
│   └── AI_ASSISTANT_PLAN.md    # Kế hoạch & kiến trúc Trợ lý AI
├── src/
│   ├── learnguard/             # Backend Python Flask, ML Pipelines, SHAP & AI Agents
│   │   ├── cli.py              # CLI quản trị dữ liệu, migrate và serve
│   │   ├── domain/             # Logic nghiệp vụ cố vấn và quy tắc an toàn
│   │   ├── ml/                 # Pipeline trích xuất đặc trưng và suy luận SHAP
│   │   └── api/                # REST endpoints và SSE streaming chat
│   └── web/                    # Frontend Next.js 16 (App Router, React 19)
│       ├── src/
│       │   ├── app/            # App Router routes (/dashboard, /students, /assistant)
│       │   ├── components/     # UI Components (assistant, evidence, cases, layout...)
│       │   ├── context/        # React Context (Cohort state, filter...)
│       │   └── lib/            # Types, API client và helpers
│       └── tests/              # E2E Playwright tests & Vitest unit tests
└── tests/                      # Bộ kiểm thử đơn vị cho backend Python
```

---

## Tài Liệu Tham Khảo

* [API Contracts](docs/api-contracts.md): Chi tiết các endpoints, mã lỗi và schema dữ liệu.
* [Kiến Trúc Giao Diện & UI Guide](docs/frontend/README.md): Hướng dẫn thiết kế component và kiểm thử frontend.
* [Mô Hình Học Máy & SHAP](docs/pretrained-models.md): Giải thích kỹ thuật về đặc trưng OULAD và tính toán SHAP.
* [Kế Hoạch Trợ Lý AI](docs/AI_ASSISTANT_PLAN.md): Thiết kế kỹ thuật và kiến trúc luồng dữ liệu của AI Assistant.
* [Mục Lục Toàn Bộ Tài Liệu](docs/README.md): Danh mục tài liệu gốc và tài liệu vận hành.
