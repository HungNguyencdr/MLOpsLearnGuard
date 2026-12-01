# Thiết kế hệ thống LearnGuard

Tài liệu này giải thích kiến trúc LearnGuard cho người phát triển, người vận hành và người đánh giá mô hình. Nguồn thiết kế là [Technical Design Revised](../reference/LEARNGUARD_SYSTEM_ARCHITECTURE_TECHNICAL_DESIGN_REVISED.docx) và [sơ đồ architecture](../reference/architecture.drawio). Sơ đồ/ánh xạ gốc được lập tại commit `8d5d0fd`; các thay đổi đã đối chiếu với cây mã tại merge commit `55a322b` được ghi trong [trạng thái hiện tại](../operations/progress.md). Xem [các module](modules/README.md) để đi từ kiến trúc đến mã nguồn và [ADR](adr/README.md) để hiểu các quyết định triển khai.

## 1. Mục tiêu và giới hạn

LearnGuard hỗ trợ cố vấn học tập phát hiện sớm hồ sơ cần xem xét trong OULAD. Đơn vị dự báo là `(id_student, code_module, code_presentation)`; snapshot dùng dữ liệu ngày 0–27 của học phần. Mô hình tạo `risk_score`, ngưỡng tạo nhãn cảnh báo, SHAP cung cấp yếu tố đóng góp. Trợ lý LLM chỉ diễn đạt bằng chứng và gợi ý lựa chọn hỗ trợ; cố vấn vẫn duyệt brief, quyết định can thiệp và ghi follow-up.

Ranh giới quan trọng của thiết kế gốc: score là ước lượng, không phải kết luận học vụ; LLM không tạo hay sửa score; hệ thống không tự liên hệ sinh viên hoặc ra quyết định thay cố vấn. `final_result` và sự kiện sau cutoff không được dùng làm input suy luận.

**Cách đọc trạng thái:** “Thiết kế gốc” chỉ yêu cầu hoặc mô tả từ DOCX/draw.io. “Hiện trạng” là hành vi tìm thấy trong code. “Khoảng cách” là chỗ hai nguồn chưa trùng nhau; mục này không mặc nhiên là lỗi đã được khắc phục.

| Chủ đề | Thiết kế gốc | Hiện trạng trên `main` |
|---|---|---|
| UI | Streamlit Dashboard và Human-in-the-Loop Review | Next.js App Router, các component hồ sơ, brief, case và assistant. |
| Core | Orchestrator và Audit Logging Engine | Flask `api.py` điều phối request, `db.py` ghi trạng thái/audit; CLI điều phối batch. |
| ML | OULAD → cutoff → feature → LightGBM → SHAP | `data.py` tạo snapshot; `ml_service.py` tải `model_pipeline.joblib`, suy luận batch, tạo evidence. Artifact hiện là LightGBM pipeline. |
| LLM | Prompt, context, provider, API status, rule template | `advisor.py` và `assistant_context.py` cung cấp provider, kiểm tra nội dung và fallback. |
| Lưu trữ | System DB chung | PostgreSQL trong Compose; SQLite được hỗ trợ cho local/dev. |
| Model thiếu | Thiết kế gốc yêu cầu abstain/failed, không xuất score giả | Lệnh suy luận dừng với `FileNotFoundError`; không ghi prediction mới. |

Ở cây mã hiện tại, `prepare` còn tạo báo cáo PSI `drift_report.json` và metadata `drift_monitoring` trong manifest; batch inference vẫn là thao tác CLI, không tự chạy lại mô hình hoặc tự quyết định triển khai khi drift. Assistant đã có hội thoại nhiều lượt, lưu message, idempotency key tùy chọn và buffer nội dung SSE đến sau kiểm tra. Khóa tuần tự hội thoại chỉ có phạm vi một process; xem [báo cáo Phase 5](../reports/backend-phase-5-ai-02.md) và [hợp đồng assistant](../contracts/assistant-llm-contract.md).

## 2. Các container và quan hệ chạy

```mermaid
flowchart LR
    Advisor["Cố vấn"] --> Browser["Trình duyệt"]
    Browser --> Web["Next.js web<br/>trang, component, API routes"]
    Web --> API["Flask API<br/>auth, workflow, audit"]
    API --> DB[("PostgreSQL<br/>system + oulad")]
    API --> LLM["LLM provider<br/>khi được cấu hình"]
    Operator["Người vận hành"] --> CLI["Python CLI<br/>import, prepare, batch-predict"]
    Raw["OULAD CSV"] --> CLI
    CLI --> Artifact["model_pipeline.joblib"]
    CLI --> DB
    Migrate["Alembic migration"] --> DB
```

Compose khởi động `postgres` → `migrate` → `backend` → `web`. `backend` và `web` là hai process/container riêng. Model inference **không** được gọi trong request xem hồ sơ: CLI chạy batch rồi ghi DB; Flask đọc prediction đã lưu. Tên “ML socket” trong nhánh refactor chỉ module adapter Python `ml_service.py`, không phải TCP/WebSocket service hay endpoint suy luận thời gian thực.

Next.js có API routes riêng cho cohort, prediction, brief và intervention; `/api/v1/[...path]` proxy các đường backend còn lại, trong đó có assistant. Backend dùng `/api/v1` cho nghiệp vụ. `GET /live` kiểm tra process; `/ready` và `/health` kiểm tra khả năng phục vụ cùng DB. Chi tiết endpoint, role và lỗi nằm trong [API contracts](../contracts/api-contracts.md).

## 3. Ranh giới module

```mermaid
flowchart TB
    subgraph UI["Giao diện và BFF"]
      Pages["app pages"] --> Components["components + context + hooks"]
      Components --> WebRoutes["app/api + lib/api.ts"]
    end
    subgraph Core["Core và dữ liệu hệ thống"]
      Flask["api.py"] --> Contracts["contracts.py"]
      Flask --> Store["db.py"]
      Flask --> Advisor["advisor.py + assistant_context.py"]
      Flask --> OIDC["oidc.py"]
    end
    subgraph Batch["Dữ liệu và ML ngoại tuyến"]
      Cmd["cli.py"] --> Ingest["postgres_data.py + data.py"]
      Cmd --> Model["ml_service.py + artifact"]
      Model --> Contracts
      Cmd --> Store
    end
    WebRoutes --> Flask
```

Chi tiết trách nhiệm và đường dẫn: [Web/BFF](modules/web-bff.md), [Core API](modules/core-api.md), [Dữ liệu](modules/data-pipeline.md), [ML](modules/ml-serving.md), [Advisor và LLM](modules/advisor-llm.md), [Persistence và audit](modules/persistence-audit.md), [Xác thực](modules/identity-security.md).

## 4. Hợp đồng dữ liệu tại cutoff

`contracts.py` định nghĩa `StudentKey`, `FeatureSnapshot`, `RiskPrediction`, `RiskFactor`, `AdvisorBrief`, review và case decision. Cohort hợp lệ loại sinh viên rút học vào hoặc trước ngày 27. Các sự kiện VLE và submission được lọc trong `[0, 27]`; `final_result` chỉ là nhãn để đánh giá/huấn luyện. `data.py` tạo `features_day27.csv` và `data_manifest.json`. `batch-predict` kiểm tra checksum manifest khớp CSV, trừ khi người vận hành chủ động dùng `--allow-unverified-source`.

```mermaid
flowchart LR
    O["OULAD CSV hoặc oulad.source_rows"] --> I["Import + checksum + dataset version"]
    I --> S["Snapshot day 27<br/>33 feature + manifest"]
    S --> V["Kiểm tra schema/cutoff"]
    V --> P["Pipeline artifact<br/>score + SHAP"]
    P --> R["prediction_runs + feature_snapshots<br/>risk_predictions + risk_factors"]
    R --> Q["API cohort/detail/evidence"]
```

Provenance hiện đi từ prediction tới run, snapshot, model manifest và dataset manifest. Import PostgreSQL giữ checksum/row count của OULAD trong `oulad.imports` và `oulad.source_rows`. Khóa dự báo và idempotency ngăn nạp lặp cùng model/dataset/schema. Xem [Data dictionary](../data-ml/data-dictionary.md) và [rà soát nhập OULAD](../data-ml/data-ingestion-review.md).

**Giới hạn temporal:** `assess_cma_avg_score` hiện nằm trong feature set. OULAD thiếu thời điểm công bố điểm nên `date_submitted ≤ 27` chưa chứng minh score đã khả dụng ở ngày 27. Code/manifest ghi limitation; chưa thể khẳng định pipeline loại trừ toàn bộ temporal leakage. Việc huấn luyện lại model bỏ feature này hoặc có timestamp công bố cần quyết định riêng.

## 5. Vòng đời model và batch inference

Thiết kế DOCX yêu cầu baseline Logistic Regression, candidate LightGBM, cùng cohort/split/metric, chọn threshold trên validation và giữ held-out test. Đó là **giao thức đánh giá**, không phải bằng chứng rằng bản triển khai hiện đã hoàn thành mọi bước. Mã hiện tại đóng gói `model_pipeline.joblib` gồm preprocessing và LightGBM; `cli.py` gọi `ml_service.py` để chạy batch. `serving_info()` ghi checksum artifact vào model version; `DEFAULT_THRESHOLD=0.4004` được đặt trong adapter.

Notebook Kaggle hiện export các tên `lgb_model.pkl`, `lr_model.pkl`, `rf_model.pkl`, `xgb_model.pkl`, không export trực tiếp `model_pipeline.joblib`. Repo đã chứa một artifact `.joblib` hoạt động, nhưng chưa có pipeline tự động tải/promote model mới từ Kaggle. Thay artifact đòi hỏi kiểm tra 33 feature đúng tên/thứ tự, cấu trúc `preprocessor`/`classifier`, phiên bản thư viện, threshold và hiệu năng trên dữ liệu giữ lại. Việc thay file không cập nhật prediction cũ; phải chạy batch mới với model version tương ứng.

CLI không có `--model`: `batch-predict`, `score-model` và `inspect-model` chỉ dùng hoặc mô tả `model_pipeline.joblib`. Khi artifact vắng mặt, suy luận dừng; dữ liệu demo được tạo bằng `seed-demo` riêng. Xem [ADR về batch serving](adr/0003-batch-inference-and-model-artifact.md).

## 6. Luồng cố vấn và trợ lý

```mermaid
sequenceDiagram
    actor A as Cố vấn
    participant W as Next.js
    participant F as Flask
    participant D as System DB
    participant L as LLM provider
    A->>W: Mở hồ sơ
    W->>F: GET prediction + evidence
    F->>D: Đọc prediction/risk factors
    D-->>F: Bản ghi và provenance
    F-->>W: Score, trạng thái, bằng chứng
    A->>W: Yêu cầu brief
    W->>F: POST advisor-briefs
    F->>D: Đọc prediction
    F->>L: Context tối thiểu, nếu provider khả dụng
    alt LLM hợp lệ
      L-->>F: Draft có evidence
    else lỗi/không dùng provider
      F->>F: Rule template fallback
    end
    F->>D: Lưu brief và audit
    F-->>W: Brief có status
    A->>W: Review brief và quyết định case
    W->>F: POST review / case decision
    F->>D: Transaction + audit
```

Review brief (`approve`/`edit`/`reject`) và quyết định case (`intervene`/`monitor`/`dismiss`) là hai chuỗi bản ghi khác nhau. Review dùng `base_version` để từ chối bản cũ; can thiệp và follow-up do cố vấn ghi sau quyết định phù hợp. Assistant hội thoại dùng thread/message/feedback, context từ prediction và đường fallback quy tắc. LLM không được thay score hoặc tạo hành động can thiệp tự động. Xem [LLM contract](../contracts/assistant-llm-contract.md).

## 7. Persistence, xác thực và audit

Trong PostgreSQL, schema `oulad` giữ dữ liệu nguồn; bảng hệ thống trong `public` giữ `model_versions`, `feature_snapshots`, `prediction_runs`, `risk_predictions`, `risk_factors`, `advisor_briefs`, `advisor_reviews`, `case_decisions`, `interventions`, `follow_ups`, assistant và `audit_events`. Alembic tạo/nâng cấp schema trước khi Flask khởi động; runtime DB role không sở hữu DDL. Audit event được ghi cùng transaction nghiệp vụ, và migration có trigger chống sửa/xóa audit trong PostgreSQL. SQLite giữ đường local/dev.

Backend hỗ trợ `LEARNGUARD_AUTH_MODE=token` cho local/development và `oidc` để xác minh JWT theo issuer/audience/JWKS/role, cùng danh sách subject active trong DB. Tuy nhiên `src/web/src/auth.ts` ở commit được đối chiếu có `backendAccessToken()` trả token cấu hình hoặc token local mặc định và `assertSameOrigin()` trả ngay. Vì vậy không suy ra từ sơ đồ rằng BFF đã bảo đảm mọi chính sách session/origin cho production. Phạm vi cohort theo người dùng cũng cần xác nhận riêng với chính sách phân quyền thực tế.

## 8. Chất lượng vận hành và failure modes

| Tình huống | Hành vi/kiểm soát hiện tại | Mục tiêu từ thiết kế gốc hoặc việc cần kiểm tra |
|---|---|---|
| LLM không khả dụng | Có rule template fallback, brief gắn trạng thái. | Kiểm tra grounding, giới hạn retry/chi phí và guideline đã duyệt. |
| DB không khả dụng | `/ready` phản ánh DB; API trả lỗi thay vì kết quả rỗng giả. | Diễn tập restore và đo recovery. |
| Snapshot sai schema/cutoff | `validate_snapshots()` từ chối input không hợp lệ. | Bổ sung kiểm chứng `available_at`, đặc biệt score assessment. |
| Artifact ML thiếu | Batch và chấm CSV dừng trước khi sinh score. | Khôi phục/promote artifact hợp lệ rồi chạy lại; prediction cũ trong DB không tự thay đổi. |
| LLM claim sai | Validator/fallback kiểm tra evidence và một số nội dung không an toàn. | Rubric đánh giá thủ công và test tình huống chưa thể thay bằng kiểm tra chuỗi đơn thuần. |
| Model hoặc threshold mới | Chưa có tự động retrain/promote từ Kaggle. | Version artifact, đánh giá, approval, smoke test và rollback trước phát hành. |

CI chạy lint, format, backend tests và frontend lint/typecheck/unit/build/E2E mock. Các mục như model quality theo cohort, calibration, fairness, SLO, drift, privacy retention và rollback là tiêu chí đánh giá/vận hành trong Technical Design; chỉ báo là đã đạt khi có kết quả đo hoặc diễn tập tương ứng.

## 9. Nguồn và thứ tự ưu tiên khi cập nhật

1. Yêu cầu nghiệp vụ/cutoff trong Technical Design Revised và sơ đồ draw.io xác định **ý định thiết kế**. Bản Word dùng nhãn `[REQUIRED]`, `[ARCH]`, `[DESIGN]`, `[TBD]`; khi trích dẫn phải giữ sự phân biệt đó.
2. Code trên `main`, migration, Compose và test xác định **hành vi hiện tại**. Khi code khác sơ đồ cũ, ghi cả hai và giải thích tại ADR thay vì âm thầm đổi nguồn.
3. [API contracts](../contracts/api-contracts.md), [Data dictionary](../data-ml/data-dictionary.md), [Runbook](../operations/runbook.md), [LLM contract](../contracts/assistant-llm-contract.md) là tài liệu chi tiết theo miền. Nếu thay API/schema, cập nhật chúng cùng tài liệu module tương ứng.

Sơ đồ draw.io vẫn có giá trị diễn giải bốn lớp, nhưng nhãn “Streamlit” là lịch sử. Các sơ đồ Mermaid ở đây thể hiện topology của bản đang triển khai; không bổ sung service chưa tồn tại.
