# Cấu trúc dự án và kiến trúc LearnGuard

> Sơ đồ gốc được lập tại commit `6bf9bb3`. Đường ML đã được cập nhật theo [thiết kế hệ thống](system-design.md), [module ML](modules/ml-serving.md) và [ADR](adr/README.md).

Tài liệu này ánh xạ các module, component và luồng xử lý vào mã nguồn trên nhánh `main` tại commit `6bf9bb3291d228c9d72d7a3cb0cb9bcbab562683`. Phạm vi là kiến trúc **đang được triển khai trong repository**, không phải toàn bộ tính năng được đề xuất trong tài liệu kế hoạch.

> **Nguồn đối chiếu:** Cây tệp và quan hệ import được kiểm tra trực tiếp trên `main`. Graphify hiện lập chỉ mục repository `kieuquy283/LearnGuard` tại commit `82e2b6a`, khác repository/commit cục bộ; vì vậy không dùng kết quả Graphify làm bằng chứng cho các chi tiết chỉ có trên `main`.

## 1. Tổng quan hệ thống

LearnGuard hỗ trợ cố vấn học tập xem nguy cơ không hoàn thành học phần, kiểm tra bằng chứng, duyệt bản tóm tắt và ghi nhận can thiệp. Hệ thống có hai đường xử lý chính:

1. **Xử lý ngoại tuyến:** CLI nạp OULAD, tạo đặc trưng tại mốc ngày 27, chạy mô hình đã đóng gói và lưu dự báo. Việc chạy batch không diễn ra trong HTTP request.
2. **Sử dụng trực tuyến:** Next.js hiển thị hồ sơ và gửi yêu cầu qua API routes tới Flask. Flask kiểm tra quyền, đọc/ghi dữ liệu hệ thống, tạo brief hoặc phản hồi trợ lý khi được yêu cầu.

```mermaid
flowchart LR
    User["Cố vấn học tập"] --> Pages["Next.js pages và components<br/>src/web/src"]
    Pages --> Routes["Next.js API routes<br/>src/web/src/app/api"]
    Routes --> Flask["Flask API<br/>src/learnguard/api.py"]
    Flask --> DBLayer["DB adapter và truy vấn<br/>src/learnguard/db.py"]
    Flask --> Advisor["Brief và assistant<br/>advisor.py, assistant_context.py"]
    DBLayer --> Store[("PostgreSQL hoặc SQLite local")]
    Raw["OULAD CSV / nguồn PostgreSQL"] --> CLI["CLI<br/>src/learnguard/cli.py"]
    CLI --> Data["Chuẩn bị snapshot<br/>data.py, postgres_data.py"]
    Data --> ML["Model và giải thích<br/>ml_service.py + model_pipeline.joblib"]
    ML --> DBLayer
```

`compose.yaml` triển khai bốn service: `postgres`, `migrate`, `backend`, `web`. Service `migrate` hoàn thành trước `backend`; `web` đợi backend healthy. Trong cấu hình Compose, backend dùng PostgreSQL. Khi chạy cục bộ, `db.py` còn hỗ trợ SQLite.

## 2. Cây thư mục theo trách nhiệm

```text
LearnGuard/
├── src/
│   ├── web/                          Ứng dụng Next.js
│   │   ├── src/app/                  Trang, layout và API routes
│   │   ├── src/components/           UI theo miền chức năng
│   │   ├── src/context/              Trạng thái cohort dùng chung
│   │   ├── src/hooks/                Logic hội thoại ở client
│   │   ├── src/lib/                  Client HTTP, kiểu và trình bày
│   │   ├── src/types/                Kiểu assistant và auth
│   │   └── tests/                    Unit/component và E2E tests
│   └── learnguard/                   Gói Python backend
│       ├── api.py                    Flask routes và request workflow
│       ├── cli.py                    Lệnh dữ liệu, dự báo, serve
│       ├── data.py                   Đọc OULAD, tạo feature snapshot
│       ├── postgres_data.py          Nhập dữ liệu OULAD vào PostgreSQL
│       ├── ml_service.py             Suy luận, SHAP từ một pipeline
│       ├── model_pipeline.joblib     Artifact đang phục vụ
│       ├── pretrained.py            Công cụ đối chiếu notebook cũ
│       ├── db.py                     Kết nối và truy vấn hệ thống
│       ├── contracts.py              Hợp đồng dữ liệu nghiệp vụ
│       ├── advisor.py                Sinh và kiểm tra advisor brief
│       ├── assistant_context.py      Ngữ cảnh, phản hồi assistant
│       ├── oidc.py                   Xác minh access token OIDC
│       └── migration.py              Chuyển SQLite sang PostgreSQL
├── migrations/                       Alembic schema PostgreSQL
├── scripts/                          Tải OULAD, bootstrap, backup, E2E
├── tests/                            Backend, dữ liệu, ML, OIDC, LLM
├── data/{raw,interim,processed}/     Dữ liệu và snapshot theo giai đoạn
├── artifacts/models/legacy/          Artifact .pkl nghiên cứu và manifest
├── docs/                             Hợp đồng API, runbook, thiết kế
├── compose.yaml                      Topology triển khai local
├── Dockerfile, src/web/Dockerfile     Ảnh backend và web
└── pyproject.toml                     Package và dependency Python
```

Các tệp model `.pkl` và `pretrained_models.json` nằm trong `artifacts/models/legacy/` để phục vụ đối chiếu notebook. `model_pipeline.joblib` nằm trong `src/learnguard/` và là artifact duy nhất của CLI suy luận. `data/` trong Git chủ yếu giữ cấu trúc thư mục; dữ liệu thực tế được tải hoặc tạo khi vận hành.

## 3. Ánh xạ module và component frontend

Next.js App Router đặt URL trong `src/web/src/app/`. Một `page.tsx` thường chỉ nối route với component chức năng; phần hiển thị và tương tác nằm trong `src/web/src/components/`.

| Chức năng | Route | Component và thư mục | Vai trò |
|---|---|---|---|
| Khung ứng dụng | `app/layout.tsx` | `components/auth/AuthGate.tsx`, `components/layout/{AppShell,Sidebar}.tsx` | Bao trang, điều hướng và cung cấp `CohortProvider`. |
| Tổng quan | `app/dashboard/page.tsx` | `components/overview/OverviewDashboard.tsx`, `components/common/{MetricCard,PredictionTable}.tsx`, `components/CohortSelector.tsx` | Thống kê cohort và danh sách cần ưu tiên. |
| Danh sách sinh viên | `app/students/page.tsx` | `components/students/StudentDirectory.tsx`, `PredictionTable.tsx` | Lọc, phân trang và mở hồ sơ. |
| Chi tiết hồ sơ | `app/students/[enrollmentId]/page.tsx` | `components/predictions/{PredictionDetail,PredictionSummary,EvidencePanel}.tsx` | Hiển thị trạng thái, điểm rủi ro và yếu tố dự báo. Tham số URL được truyền vào component dưới tên `predictionId`. |
| Bằng chứng | Bên trong trang hồ sơ và assistant | `components/evidence/EvidenceDrawer.tsx` | Mở chi tiết yếu tố và nguồn bằng chứng. |
| Brief cố vấn | Bên trong `PredictionDetail` | `components/brief/BriefCard.tsx` | Tạo, xem, sửa và duyệt brief. |
| Quyết định/can thiệp | Bên trong `PredictionDetail` | `components/cases/{CaseWorkflow,CaseDecisionCard,InterventionTimeline,StudentChat}.tsx` | Ghi quyết định, intervention, follow-up và xem lịch sử. |
| Trợ lý AI | `app/assistant/page.tsx` | `components/assistant/*`, `hooks/useAssistantChat.ts`, `types/assistant.ts` | Danh sách hội thoại, composer, phản hồi streaming, citation và feedback. |
| Xác thực | `app/login/page.tsx`, `app/api/auth/*` | `src/auth.ts`, `components/auth/*` | Session/OIDC phía Next.js và token gửi backend. |

`app/page.tsx` chuyển `/` sang `/dashboard`. Các component nhỏ dùng chung gồm `StatusBadge`, `Icon`, `MetricCard`, `PredictionTable` và `CohortSelector`. `context/CohortContext.tsx` giữ cohort đang chọn; `lib/presentation.ts` chuyển dữ liệu kỹ thuật thành nhãn/định dạng hiển thị.

### Ranh giới giữa browser và server Next.js

- Component client dùng `lib/client.ts` để gọi các URL `/api/...` cùng origin. Các route riêng trong `app/api/{cohorts,predictions,briefs,case-decisions,interventions}/` gọi Flask thông qua `lib/api.ts`.
- `app/api/v1/[...path]/route.ts` là proxy tổng quát cho `/api/v1/...`, chuyển method, query, body và token tới backend. Hook assistant dùng đường proxy này cho tin nhắn và feedback.
- `lib/types.ts` và `types/assistant.ts` mô tả payload phía web; nguồn hợp đồng nghiệp vụ phía Python là `contracts.py` cùng các response trong `api.py`. Khi thay đổi payload phải kiểm tra cả hai phía.
- `src/auth.ts` chứa cấu hình NextAuth/OIDC. Trong commit này, `backendAccessToken()` trả token cấu hình hoặc token local mặc định, còn `assertSameOrigin()` trả về ngay. Vì vậy cần đọc mã hiện hành trước khi suy luận rằng mọi kiểm tra session/origin đã được áp dụng ở proxy.

Workspace assistant hiện khởi tạo `INITIAL_THREADS`, `DEFAULT_CONTEXT` và `DEFAULT_RISK_FACTORS` trong `AssistantContainer.tsx`. Hook `useAssistantChat.ts` vẫn gửi tin nhắn thật tới `/api/v1/assistant/threads/{id}/messages` theo mặc định; chế độ `useMock` hoặc thread ID bắt đầu bằng `mock-` dùng phản hồi mẫu. Không nên coi các thread/giá trị khởi tạo trên giao diện là dữ liệu DB đã đồng bộ.

## 4. Module backend và quan hệ phụ thuộc

| Tệp | Trách nhiệm | Được gọi từ / gọi tới |
|---|---|---|
| `api.py` | Tạo Flask app, route, auth/role, response, audit workflow | Được `cli.py serve` gọi; dùng `db.py`, `advisor.py`, `assistant_context.py`, `oidc.py`, `contracts.py`. |
| `cli.py` | `prepare`, `batch-predict`, `score-model`, `inspect-model`, `seed-demo`, `serve`, migration và tác vụ quản trị | Điều phối `data.py`, `ml_service.py`, `db.py`. |
| `data.py` | Đọc dữ liệu OULAD, kiểm tra nguồn, tạo snapshot đặc trưng | Được `cli.py prepare` gọi; dùng hằng số và schema trong `contracts.py`. |
| `postgres_data.py` | Nhập và kiểm tra dữ liệu OULAD nguồn trong PostgreSQL | Được `cli.py import-oulad` gọi. |
| `ml_service.py` | Kiểm tra snapshot, tải một `.joblib`, tính điểm và đóng góp SHAP | Được `cli.py batch-predict` gọi; dùng `contracts.py`. |
| `pretrained.py` | Đọc manifest và chấm các `.pkl` lịch sử để đối chiếu notebook | Chỉ còn test nghiên cứu dùng; CLI vận hành không gọi. |
| `db.py` | Adapter SQLite/PostgreSQL; lưu prediction, brief, case, assistant và audit | Được `api.py`, `cli.py` dùng. |
| `contracts.py` | `StudentKey`, `FeatureSnapshot`, `RiskPrediction`, `AdvisorBrief`, quyết định và schema | Được data, ML, CLI, API, advisor dùng. |
| `advisor.py` | Sinh brief, kiểm tra nội dung, chọn LLM provider hoặc fallback | Được API gọi khi tạo brief và phản hồi assistant. |
| `assistant_context.py` | Xây ngữ cảnh từ prediction, prompt, kiểm tra câu trả lời/citation, fallback | Được API gọi trong hội thoại. |
| `oidc.py` | Kiểm tra JWT theo issuer, audience, JWKS và claim | Được API dùng khi cấu hình OIDC. |
| `migration.py` | Sao chép dữ liệu hệ thống từ SQLite sang PostgreSQL | Được CLI gọi qua `migrate-sqlite-to-postgres`. |

Backend lưu **dữ liệu nguồn OULAD** trong schema `oulad` của PostgreSQL và **dữ liệu hệ thống** như prediction, brief, decision, intervention, assistant, audit trong `public`. `migrations/versions/` định nghĩa schema và bổ sung truy vết dataset. Với SQLite local, `db.py` khởi tạo schema tương ứng; với PostgreSQL, Alembic chạy trước backend.

## 5. Luồng xử lý chi tiết

### 5.1 Từ OULAD đến dự báo

```mermaid
flowchart LR
    A["scripts/download_oulad.py<br/>data/raw"] --> B["cli.py import-oulad<br/>postgres_data.py"]
    A --> C["cli.py prepare<br/>data.py"]
    B --> C
    C --> D["features_day27.csv<br/>data_manifest.json"]
    D --> E["cli.py batch-predict<br/>ml_service.py + model_pipeline.joblib"]
    E --> F["RiskPrediction + SHAP<br/>contracts.py"]
    F --> G["db.py: prediction_runs,<br/>feature_snapshots, risk_predictions, risk_factors"]
```

`prepare` tạo snapshot đặc trưng tại mốc `CUTOFF_DAY` và manifest nguồn. `batch-predict` đọc CSV, kiểm tra checksum của manifest (trừ khi dùng cờ cho phép nguồn chưa xác minh), tải một pipeline, tạo dự báo và lưu theo idempotency key. `ml_service.py` tạo các yếu tố giải thích cho prediction đủ dữ liệu. Thiếu artifact thì batch dừng, không tạo score mock. API chỉ đọc kết quả đã lưu; request xem hồ sơ không chạy lại model.

### 5.2 Xem hồ sơ và bằng chứng

1. `/students` hiển thị `StudentDirectory`; chọn một dòng mở `/students/[enrollmentId]`.
2. `PredictionDetail` gọi API route `/api/predictions/{id}` qua `lib/client.ts`.
3. Route Next.js dùng `backendFetch()` trong `lib/api.ts` gọi Flask `/api/v1/risk-predictions/{id}`.
4. `api.py` kiểm tra quyền, đọc bản ghi bằng `db.py`, trả `RiskPrediction`. Khi mở bằng chứng, endpoint `/evidence` bổ sung thông tin nguồn/đơn vị cho từng yếu tố.
5. `PredictionSummary`, `EvidencePanel` và `EvidenceDrawer` hiển thị điểm, SHAP và dữ liệu đối chiếu. Nếu trạng thái không phải `READY`, trang hiển thị trạng thái thay vì điểm rủi ro.

### 5.3 Brief, quyết định và can thiệp

`BriefCard` gọi endpoint tạo/xem brief. Backend lấy prediction, chuyển thành ngữ cảnh trong `advisor.py`, thử provider được cấu hình và dùng rule template khi cần. Brief được lưu trong `advisor_briefs`; review là bản ghi riêng trong `advisor_reviews` với `base_version` để phát hiện phiên bản cũ. `CaseWorkflow` ghi `case_decisions`; một quyết định `intervene` có thể tạo nhiều `interventions`, mỗi intervention có thể có nhiều `follow_ups`. Các thay đổi và audit event tương ứng được ghi trong transaction. Cố vấn là người phê duyệt và quyết định can thiệp cuối cùng.

### 5.4 Hội thoại trợ lý

`AssistantContainer` ghép sidebar, vùng hội thoại, composer và drawer bằng chứng. `useAssistantChat` gửi message tới Next.js proxy `/api/v1/...`; Flask lưu thread/message, tìm prediction liên quan và xây ngữ cảnh bằng `assistant_context.py`. Khi provider LLM được cấu hình, backend kiểm tra phản hồi và citation; khi không có provider hoặc phản hồi không dùng được, nó có đường fallback bằng quy tắc. Trạng thái thread ban đầu của UI là dữ liệu khởi tạo tại client như ghi ở mục 3.

## 6. Triển khai, cấu hình và kiểm thử

- `compose.yaml`: PostgreSQL 17, migration, Flask backend, Next.js web; volume DB riêng và mount `data/`, `artifacts/` cho backend.
- `.env.example` và `src/web/.env.example`: mẫu biến môi trường. `LEARNGUARD_DATABASE_URL` chọn PostgreSQL; `LEARNGUARD_DB` chọn SQLite local; `LEARNGUARD_AUTH_MODE` chọn `token` hoặc `oidc`.
- `migrations/` và `alembic.ini`: nâng cấp schema PostgreSQL. `scripts/bootstrap_postgres.py` chạy trong service `migrate`.
- `tests/`: kiểm tra API, dữ liệu, ML, model đóng gói, assistant, OIDC và tương thích PostgreSQL. `src/web/tests/`: component tests và Playwright E2E. `scripts/e2e_test.py` kiểm tra luồng backend/web đang chạy.
- `.github/workflows/ci.yml`: cấu hình CI. `pyproject.toml` và `src/web/package.json` là hai điểm bắt đầu khi xem dependency hoặc lệnh kiểm thử.

## 7. Bắt đầu đọc mã theo nhu cầu

| Muốn tìm hiểu | Bắt đầu ở | Theo tiếp |
|---|---|---|
| Một màn hình hiển thị dữ liệu thế nào | `src/web/src/app/<route>/page.tsx` | Component được import, `lib/client.ts`, API route tương ứng. |
| Một request được xử lý thế nào | `src/web/src/app/api/` | `lib/api.ts` → `src/learnguard/api.py` → `db.py`. |
| Một điểm rủi ro được tạo thế nào | `src/learnguard/cli.py` (`prepare`, `batch-predict`) | `data.py` → `ml_service.py` → `model_pipeline.joblib` → `db.py`. |
| Brief/assistant lấy ngữ cảnh ở đâu | `src/learnguard/api.py` | `advisor.py`, `assistant_context.py`, `db.py`. |
| Bảng dữ liệu và truy vết dataset | `migrations/versions/` | `postgres_data.py`, `data.py`, `docs/data-ml/data-dictionary.md`. |

Tài liệu liên quan: [API contracts](../contracts/api-contracts.md), [Data dictionary](../data-ml/data-dictionary.md), [Runbook](../operations/runbook.md), [Pretrained models](../data-ml/pretrained-models.md), [Rà soát nhập OULAD](../data-ml/data-ingestion-review.md).
