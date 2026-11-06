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

## Hướng Dẫn Cài Đặt & Chạy Môi Trường Local

### Yêu Cầu Hệ Thống
* **Python**: 3.10 trở lên
* **Node.js**: 20.9 trở lên (khuyên dùng Node 20 LTS hoặc 22)
* **npm**: 10+

---

### 1. Khởi động Backend (Flask & ML Engine)

Mở terminal tại thư mục gốc của dự án:

```powershell
# Khởi tạo và kích hoạt môi trường ảo Python
python -m venv .venv
.venv\Scripts\Activate.ps1    # Trên Windows PowerShell
# source .venv/bin/activate   # Trên Linux/macOS

# Cài đặt dependencies (bao gồm dev dependencies)
pip install -e ".[dev]"

# Thiết lập file cấu hình môi trường
Copy-Item .env.example .env
# Local/dev: tạo hai bearer token riêng (>= 32 ký tự), điền ADMIN/ADVISOR,
# rồi sao chép advisor token vào LEARNGUARD_API_TOKEN trong .env.
# Compose khởi chạy PostgreSQL; chạy trực tiếp trên host vẫn có thể dùng SQLite.
python -m learnguard.cli init-db
python -m learnguard.cli seed-demo

# Khởi chạy Flask API Server (mặc định tại http://localhost:5000)
python -m learnguard.cli serve
```

> [!NOTE]
> Lệnh `seed-demo` chỉ tạo dữ liệu giả lập **SYNTHETIC DEMO**. Để tạo đầy đủ 33 đặc trưng từ bộ dữ liệu gốc OULAD và nạp dự báo với model LightGBM/Logistic Regression, tham khảo chi tiết tại [Runbook](docs/runbook.md).

---

### 2. Khởi động Frontend (Next.js App)

Mở terminal thứ hai và chuyển vào thư mục `src/web`:

```powershell
cd src/web

# Sao chép cấu hình môi trường Next.js
Copy-Item .env.example .env.local
# Chỉ dùng local/dev: điền LEARNGUARD_API_TOKEN trong .env.local bằng advisor token.
# Cài đặt gói thư viện
npm ci

# Chạy Next.js ở chế độ phát triển (Turbopack)
npm run dev
```

Truy cập ứng dụng tại trình duyệt: **[http://localhost:3000](http://localhost:3000)**.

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
