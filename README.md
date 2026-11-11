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

# 3. Kích hoạt Trợ lý AI (Google Gemini LLM API Thật)
LEARNGUARD_LLM_PROVIDER=gemini
LEARNGUARD_GEMINI_API_KEY=<YOUR_GEMINI_API_KEY>
LEARNGUARD_GEMINI_MODEL=gemini-3-flash-preview
LEARNGUARD_LLM_PROVIDER_APPROVED=true
LEARNGUARD_LLM_DATA_SHARING_APPROVED=true
LEARNGUARD_LLM_GUIDELINES_APPROVED_VERSION=local-provisional-v1
```

> [!TIP]
> Để AI Assistant gọi trực tiếp Google Gemini API thay vì sử dụng luật dự phòng (`rule_template`), hãy điền API key hợp lệ vào `LEARNGUARD_GEMINI_API_KEY` và đặt các cờ phê duyệt `APPROVED=true`.

---

### Phương Án 1: Khởi Chạy Bằng Docker Compose (Khuyên dùng)

Đây là cách nhanh nhất và chuẩn hóa nhất để chạy toàn bộ hệ thống gồm **PostgreSQL 17**, **Flask ML Backend**, và **Next.js Web Frontend**:

#### Bước 1: Khởi động toàn bộ các dịch vụ
```powershell
docker compose up -d --build
```
> [!NOTE]
> Container `migrate` sẽ tự động khởi tạo cấu trúc bảng (schema) và phân quyền cho PostgreSQL trong vòng vài giây.

#### Bước 2: Nạp dữ liệu vào Database (Bắt buộc cho máy mới / Teammate)
Vì dữ liệu CSDL được lưu trong Docker Volume cục bộ và không commit lên Git, nên khi clone dự án về lần đầu, PostgreSQL sẽ chưa có dữ liệu sinh viên. Bạn hãy chọn **1 trong 2 cách nạp dữ liệu** sau:

* **Lựa chọn A: Nạp dữ liệu Demo mẫu (Khuyên dùng để kiểm tra UI/AI ngay — dưới 5 giây)**:
  ```powershell
  docker compose exec backend python -m learnguard.cli seed-demo
  ```
  *Lệnh này sẽ nạp ngay một sinh viên mẫu (`AAA|2013J`) với đầy đủ điểm rủi ro, phân tích SHAP và Advisor Brief để bạn trải nghiệm ngay.*

* **Lựa chọn B: Nạp toàn bộ dữ liệu OULAD thật (54,989 sinh viên & 22 cohorts — mất ~10 phút)**:
  ```powershell
  # 1. Tải bộ dữ liệu gốc OULAD từ UCI Archive về data/raw/
  python scripts/download_oulad.py

  # 2. Xử lý và trích xuất đặc trưng mốc ngày 27 (tạo features_day27.csv)
  docker compose exec backend python -m learnguard.cli prepare

  # 3. Chạy mô hình ML (LightGBM) dự báo batch và nạp toàn bộ vào PostgreSQL
  docker compose exec backend python -m learnguard.cli batch-predict --model lgb --allow-unverified-source
  ```

#### Các Cổng Truy Cập Dịch Vụ:
* **Giao diện Web Cố vấn**: [http://localhost:3000](http://localhost:3000) (tự động liên kết vai trò Cố vấn học tập).
* **Workspace Trợ lý AI**: [http://localhost:3000/assistant](http://localhost:3000/assistant).
* **Flask ML API**: [http://localhost:5000](http://localhost:5000) (kiểm tra sức khỏe tại `http://localhost:5000/ready`).
* **PostgreSQL Database**: `localhost:5433` (Database: `learnguard`).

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
# Chạy toàn bộ unit test Python
python -m unittest discover -s tests -p "test_*.py"

# Kiểm tra định dạng và style code bằng Ruff
ruff check .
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
