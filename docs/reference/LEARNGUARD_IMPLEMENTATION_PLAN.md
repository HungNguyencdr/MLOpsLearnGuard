# LEARNGUARD — KẾ HOẠCH TRIỂN KHAI HỆ THỐNG

> **Project:** Student Success Early-Warning Assistant  
> **Phiên bản kế hoạch:** 1.0  
> **Trạng thái:** Kế hoạch triển khai đề xuất; các ô checklist chưa xác nhận hoàn thành  
> **Tài liệu làm căn cứ:** `CHỦ ĐỀ 4.docx`, `architecture.drawio`, `LEARNGUARD_SYSTEM_ARCHITECTURE_TECHNICAL_DESIGN_REVISED.docx` và `Group-projects.pdf`.

## 1. Mục tiêu và nguyên tắc triển khai

LearnGuard hỗ trợ giảng viên/cố vấn phát hiện sớm sinh viên có nguy cơ **không hoàn thành thành công học phần**, xem kết quả dự báo và bằng chứng học tập, nhận **Advisor Brief** từ LLM, sau đó **tự quyết định** cách hỗ trợ. Sản phẩm phải chạy được **end-to-end**, không chỉ dừng ở notebook huấn luyện mô hình.

**Chuỗi phụ thuộc cốt lõi:**

`OULAD → kiểm tra dữ liệu → feature snapshot ngày 0–27 → ML/SHAP → Orchestrator/API/DB → LLM Advisor → Human Review/Streamlit → Audit/Monitoring`

Quy tắc ưu tiên:

1. **Data correctness trước model accuracy:** không có feature sau thời điểm dự báo và không để target lọt vào input.
2. **ML trước LLM thật:** LLM phải dùng risk score và evidence đã kiểm chứng, không tự tạo kết quả dự báo.
3. **API contract sớm, triển khai song song:** backend và giao diện có thể phát triển bằng mock response khi chờ ML.
4. **Human-in-the-loop bắt buộc:** hệ thống không tự gửi thông báo, áp đặt can thiệp hay quyết định học vụ.
5. **MLOps từ đầu:** version dữ liệu/mô hình/prompt, test, audit và logging xuyên suốt các giai đoạn.

### 1.1. Các quyết định cố định

| Hạng mục | Quyết định |
|---|---|
| Bài toán ML | Early Prediction of Unsuccessful Course Completion |
| Dataset | OULAD |
| Đơn vị dự báo | `student–module–presentation` |
| Thời điểm dự báo | Cuối tuần 4: **ngày 0–27** (bao gồm cả ngày 27) |
| Cohort hợp lệ | Chỉ sinh viên **còn đăng ký** tại thời điểm dự báo; loại người đã rút học trước hoặc tại cutoff |
| Nhãn `at_risk=1` | `Fail` hoặc `Withdrawn` **sau** cutoff |
| Nhãn `at_risk=0` | `Pass` hoặc `Distinction` |
| Baseline ML | Logistic Regression, tự huấn luyện |
| Candidate ML | LightGBM, tự huấn luyện; là lựa chọn của sơ đồ kiến trúc, cần được đánh giá trước khi chốt model triển khai |
| Explainability | SHAP và evidence dựa trên các feature thật |
| Frontend | Streamlit Dashboard |
| Core | Orchestrator, Audit Logging, System DB; đề xuất triển khai bằng Flask REST API |
| LLM | Prompt Engine + Context Builder + OpenAI/Gemini adapter + Brief Validator + Rule-based Fallback |
| Người quyết định | Cố vấn/giảng viên; AI chỉ hỗ trợ |

> **Quy ước:** Các mục về cutoff, nhãn, phạm vi sản phẩm và kiểm soát leakage là **yêu cầu đề bài**. Streamlit, LightGBM, SHAP và các module chính phản ánh **file architecture**. Flask, tên endpoint, schema và cách tổ chức repository dưới đây là **đề xuất hiện thực**, có thể điều chỉnh nếu vẫn giữ đúng hợp đồng kiến trúc.

### 1.2. Không nằm trong MVP

- Không tự động can thiệp hoặc liên hệ sinh viên khi chưa có cố vấn duyệt.
- Không đánh giá tâm lý, động cơ, phẩm chất hay năng lực cá nhân bằng suy đoán AI.
- Không bắt buộc tích hợp LMS thật; chạy batch trên OULAD là đủ cho prototype.
- Không yêu cầu chứng minh việc triển khai làm giảm tỷ lệ bỏ học thực tế.
- Không yêu cầu microservices, Kubernetes hay RAG nếu không phục vụ mục tiêu dự án.

---

## 2. Kiến trúc triển khai và phụ thuộc module

```mermaid
flowchart TD
    subgraph OFFLINE["Offline Data & ML"]
        OULAD["OULAD raw tables"] --> VAL["Data validation & temporal cutoff"]
        VAL --> FE["Feature engineering / snapshot day 27"]
        FE --> SPLIT["Train / validation / test"]
        SPLIT --> TRAIN["Logistic Regression + LightGBM"]
        TRAIN --> EVAL["Evaluation + threshold selection"]
        EVAL --> ART["Versioned model artifact"]
    end

    subgraph CORE["Core / Backend"]
        API["Flask REST API"] <--> ORCH["Orchestrator"]
        ORCH <--> DB[("System DB")]
        ORCH --> AUDIT["Audit Logging"]
        AUDIT --> DB
    end

    subgraph ML["Inference"]
        ART --> PRED["Risk inference"]
        FE --> PRED
        PRED --> SHAP["SHAP evidence"]
    end

    subgraph LLM["LLM Advisor"]
        CTX["Context Builder"] --> GEN["Prompt Engine + LLM API"]
        GEN --> CHECK{"Brief Validator"}
        CHECK -->|Valid| BRIEF["Validated brief"]
        CHECK -->|API error / invalid| FALL["Rule-based fallback"]
    end

    subgraph UI["User Interface"]
        DASH["Streamlit Dashboard"] --> REVIEW["Brief review + Case decision"]
    end

    SHAP --> ORCH
    ORCH --> CTX
    BRIEF --> ORCH
    FALL --> ORCH
    DASH <--> API
    REVIEW --> API
```

**Luồng xử lý chính:**

1. **Offline:** chuẩn bị cohort/ngày cutoff, tạo feature dataset, train và đánh giá ML, lưu artifact có version.
2. **Batch inference:** đưa feature snapshots qua model để lấy risk score, thresholded label và SHAP evidence; lưu DB qua Orchestrator.
3. **Advisor Brief:** Orchestrator tạo context dựa trên prediction đã lưu; LLM tạo brief; validator xác thực; lỗi thì chuyển fallback có nhãn.
4. **Review:** Streamlit lấy dữ liệu qua API; cố vấn duyệt/chỉnh sửa/từ chối brief và ghi quyết định xử lý ca, mọi thao tác được audit.

---

## 3. Kế hoạch theo 10 tuần học phần

Lịch này bám **khung 10 tuần của `Group-projects.pdf`**. Nếu nhóm đã hoàn thành yêu cầu/architecture thì đánh dấu các việc tương ứng thay vì làm lại; công việc ở các nhánh được phép chạy song song.

| Tuần | Trọng tâm | Đầu ra bắt buộc / mốc kiểm tra |
|---|---|---|
| **1** | Scope, stakeholders, yêu cầu chức năng | Product scope, FR-01 đến FR-09, phạm vi/out-of-scope |
| **2** | Data/task definition, rủi ro, tiêu chí chất lượng | Prediction contract ngày 27; risk register; quality/evaluation plan |
| **3** | Architecture, API contracts, project setup | Chốt 4 layers; skeleton repo; interface schemas; phân công trách nhiệm |
| **4** | OULAD ETL + feature cutoff, baseline | Cohort/feature snapshot; tests temporal leakage; Logistic Regression baseline |
| **5** | LightGBM + evaluation + SHAP | Báo cáo đánh giá chung protocol; chọn threshold; lưu model artifact/version |
| **6** | LLM Advisor, validator, fallback | Advisor Brief có evidence; quality rubric; giả lập lỗi provider và lỗi output |
| **7** | Flask/DB/Streamlit integration, human review | Demo end-to-end, lưu brief review, case decision và audit |
| **8** | System tests, reproducibility, CI/CD, deployment | Automated tests, build/deploy, replay được training/inference |
| **9** | Monitoring, SLO/observability, incident recovery | Metrics/dashboard vận hành, incident runbook, rollback rehearsal |
| **10** | Final demo, engineering review | Demo 3 scenarios + báo cáo ML/system quality + tài liệu bàn giao |

**Điểm cần lưu ý:** Backend skeleton, DB schema và Streamlit mock nên bắt đầu ngay từ tuần 3; không nhất thiết chờ xong toàn bộ model. MLOps/testing là công việc **xuyên suốt** từ tuần 3, không phải chỉ có ở tuần 8–9.

### Các cổng nghiệm thu (gates)

| Gate | Thời điểm mục tiêu | Chỉ được đi tiếp khi… |
|---|---|---|
| **G0 — Contract Ready** | Cuối tuần 3 | Nhóm thống nhất cutoff/nhãn/cohort, feature schema, prediction/brief schema và owners |
| **G1 — ML Ready** | Cuối tuần 5 | Reproduce được ML; có validation/test metrics, threshold, leakage tests và SHAP/evidence |
| **G2 — Product Slice** | Cuối tuần 7 | Chạy được `OULAD → prediction → brief → advisor review → audit` |
| **G3 — Deployable** | Cuối tuần 8 | CI xanh, secrets đúng cách, triển khai được và có integration tests |
| **G4 — Operable** | Cuối tuần 9 | Quan sát được lỗi/latency/fallback; có kịch bản incident và rollback |
| **G5 — Final Demo** | Tuần 10 | Demo đủ normal, AI failure/uncertainty, production incident |

---

## 4. Work breakdown — từng phase có thể thực hiện

### Phase 0 — Setup và thống nhất hợp đồng hệ thống (tuần 1–3)

**Mục tiêu:** Tạo nền tảng để các thành viên làm song song mà không xung đột schema/API.

- [ ] **P0-01** Tạo Git repository, `README.md`, `.gitignore`, `.env.example`, quy trình branch/PR.
- [ ] **P0-02** Tạo Python environment, lock/pin dependencies, lệnh chạy test và format.
- [ ] **P0-03** Chốt OULAD version/source/checksum, `cutoff_day=27`, cohort và target contract.
- [ ] **P0-04** Chốt JSON/Pydantic schemas: `FeatureSnapshot`, `RiskPrediction`, `RiskFactor`, `AdvisorBrief`, `AdvisorReview`, `CaseDecision`.
- [ ] **P0-05** Chốt status/error contracts: `READY`, `INSUFFICIENT_DATA`, `PREDICTION_FAILED`, `BRIEF_VALIDATED`, `BRIEF_FALLBACK`, `BRIEF_FAILED`.
- [ ] **P0-06** Dựng Flask `/health`, tạo migration/schema DB ban đầu, mock API.
- [ ] **P0-07** Dựng Streamlit mock trang danh sách sinh viên và trang chi tiết (dùng dữ liệu giả được ghi rõ).
- [ ] **P0-08** Tạo CI tối thiểu: lint, unit tests; mô tả quyền truy cập và dữ liệu không được đưa lên Git.

**Deliverables:** repository skeleton, contract document, architecture diagram, API mock, `Makefile`/scripts để dev khác clone là chạy được.

**Definition of Done:** Có thể khởi động Flask và Streamlit; chạy test tối thiểu; API mock trả đúng schema đã thống nhất; không commit secret hoặc dataset nhạy cảm.

### Phase 1 — OULAD Data Pipeline (tuần 4)

**Mục tiêu:** Tạo tập dữ liệu có thể tái lập tại cuối ngày 27, không dùng thông tin tương lai.

- [ ] **P1-01** Load/validate các bảng OULAD cần thiết: `studentInfo`, `studentRegistration`, `studentVle`, `studentAssessment`, `assessments`, thông tin khóa học liên quan.
- [ ] **P1-02** Tạo khóa dự báo theo `id_student`, `code_module`, `code_presentation`.
- [ ] **P1-03** Xác định cohort chỉ gồm sinh viên đang đăng ký tại cutoff; loại rút học ngày ≤ 27.
- [ ] **P1-04** Xây dựng temporal filter cho hoạt động LMS và các sự kiện assessment đã **thực sự khả dụng** trước/tại cutoff; loại trường không chứng minh được tính khả dụng.
- [ ] **P1-05** Tạo feature allowlist (ví dụ activity counts, trends, available assessments, missing indicators) và data dictionary.
- [ ] **P1-06** Tạo nhãn từ outcome cuối kỳ, không nhập `final_result` hay dữ liệu sau cutoff vào features.
- [ ] **P1-07** Xử lý null/duplicates/outliers; lưu số lượng record bị loại cùng lý do.
- [ ] **P1-08** Lưu version/checksum của input, code/config tạo features và output snapshot.
- [ ] **P1-09** Viết các leakage tests có chủ đích chèn dữ liệu tương lai/target để xác nhận pipeline chặn được.

**Deliverables:** `features_day27.parquet` (hoặc định dạng tương đương), cohort manifest, data dictionary, báo cáo chất lượng dữ liệu, leakage test report.

**Definition of Done:** Chạy lại bằng cùng input/config cho output tương đương; khóa dự báo không trùng; snapshot không chứa feature tương lai/label; **100% ca tiêm leakage trong bộ test phải bị bắt/chặn** (đúng tiêu chí temporal correctness của đề bài).

### Phase 2 — ML Training, Evaluation & SHAP (tuần 4–5)

**Phụ thuộc:** feature snapshot đã đạt P1 acceptance criteria.

- [ ] **P2-01** Định nghĩa split train/validation/test dùng chung, ghi seed và danh sách khóa split; rà soát nguy cơ trùng người/kỳ học giữa các tập.
- [ ] **P2-02** Xây preprocessing fit chỉ trên train; version transformer cùng model.
- [ ] **P2-03** Train và đánh giá **Logistic Regression** baseline.
- [ ] **P2-04** Train và đánh giá **LightGBM** candidate trên cùng protocol.
- [ ] **P2-05** Tính Precision, Recall, F1, PR-AUC, confusion matrix cho lớp at-risk.
- [ ] **P2-06** Tính FPR, Precision@K/Recall@K, tỉ lệ sinh viên cần xem xét theo các ngưỡng threshold khác nhau.
- [ ] **P2-07** Chọn threshold **trên validation**, sau đó chỉ dùng held-out test để báo cáo đánh giá cuối; phân tích false negatives.
- [ ] **P2-08** Đánh giá performance theo `code_module`/`code_presentation` và các slice phù hợp, mô tả giới hạn generalization/fairness.
- [ ] **P2-09** Sinh SHAP risk factors liên kết tới tên feature, giá trị và snapshot; không diễn giải feature importance thành nguyên nhân.
- [ ] **P2-10** Đóng gói inference function, model artifact, preprocessing artifact, threshold, feature schema và metadata.
- [ ] **P2-11** Định nghĩa trường hợp **abstain/insufficient evidence**, tránh trả risk score giả khi features không hợp lệ.

**Deliverables:** notebook/script training tái lập, evaluation report, model artifact có version, `predict_risk()` và `explain_risk()`, inference test fixtures.

**Definition of Done:** Có thể từ 1 feature snapshot tạo `risk_score`, `predicted_label`, `model_version`, `risk_factors`; cùng input/version cho output nhất quán; test leakage và inference pass.

> Chọn LightGBM làm triển khai chính theo kiến trúc là **mục tiêu**, không phải giả định nó luôn tốt hơn Logistic Regression. Nếu thí nghiệm dẫn đến model khác, phải ghi quyết định và cập nhật sơ đồ/tài liệu đồng bộ.

### Phase 3 — Core Layer, Database & REST API (bắt đầu tuần 3; tích hợp tuần 5–7)

**Mục tiêu:** Quản lý trạng thái hệ thống, lưu phiên bản/kết quả và cung cấp API ổn định cho giao diện/LLM.

- [ ] **P3-01** Thiết kế bảng `feature_snapshots`, `model_versions`, `prediction_runs`, `risk_predictions`, `risk_factors`.
- [ ] **P3-02** Thiết kế bảng `advisor_briefs`, `advisor_reviews`, `case_decisions`, `interventions`, `follow_ups`, `audit_events` theo phạm vi MVP.
- [ ] **P3-03** Xây Flask app factory, config theo environment, migrations, health/readiness checks.
- [ ] **P3-04** Xây ML adapter nhận versioned feature snapshot để chạy batch inference, không train model trong HTTP request.
- [ ] **P3-05** Xây Orchestrator điều phối prediction → evidence → brief → review và kiểm soát state transitions.
- [ ] **P3-06** Xây API danh sách prediction, prediction detail, evidence, advisor brief, review và decision.
- [ ] **P3-07** Thêm auth/RBAC tối thiểu và phân biệt roles: advisor/admin hoặc vai trò tương đương.
- [ ] **P3-08** Thêm audit append-only ở mức ứng dụng: `actor`, `action`, `entity_id`, `timestamp`, `versions`, `status`.
- [ ] **P3-09** Kiểm tra idempotency cho batch prediction/brief creation; xử lý timeout, retry, duplicate.
- [ ] **P3-10** Viết contract tests để API đúng với schema đã chốt ở P0.

**API đề xuất (không phải endpoint bắt buộc từ đề bài):**

```http
GET  /health
GET  /api/v1/cohorts/{cohort_id}/predictions
GET  /api/v1/risk-predictions/{prediction_id}
GET  /api/v1/risk-predictions/{prediction_id}/evidence
POST /api/v1/prediction-runs
POST /api/v1/risk-predictions/{prediction_id}/advisor-briefs
GET  /api/v1/risk-predictions/{prediction_id}/advisor-briefs
POST /api/v1/advisor-briefs/{brief_id}/reviews
POST /api/v1/risk-predictions/{prediction_id}/case-decisions
GET  /api/v1/audit-events
```

**Lưu ý nghiệp vụ:** `Approve/Edit/Reject brief` khác với `Intervene/Monitor/Dismiss case`; phải có models và audit events riêng, không gộp hai loại quyết định.

**Deliverables:** Flask API, DB schema/migrations, service orchestration, audit logs và API integration tests.

**Definition of Done:** Backend nhận model output thật, truy xuất dữ liệu đúng version, lưu được brief/review/case decision; endpoint có kiểm tra quyền; yêu cầu gửi lặp không làm nhân đôi kết quả không mong muốn.

### Phase 4 — LLM Advisor Module (tuần 6)

**Phụ thuộc:** tối thiểu có prediction/evidence contract thật; có thể thiết kế prompt sớm bằng fixture.

- [ ] **P4-01** Chuẩn hóa `Common Advisor Guidelines` do giảng viên cung cấp, lưu file/version.
- [ ] **P4-02** Context Builder chỉ truyền dữ liệu được phép: risk score, tín hiệu học tập, feature values, evidence IDs, tình trạng missing/uncertainty.
- [ ] **P4-03** Thiết kế prompt nêu rõ LLM **không** tự chẩn đoán, kết luận nguyên nhân, sửa risk score hay quyết định can thiệp.
- [ ] **P4-04** Lập provider adapter OpenAI/Gemini; cấu hình qua env/secrets, timeouts và giới hạn chi phí.
- [ ] **P4-05** Định nghĩa output structured schema cho tóm tắt, bằng chứng, hạn chế dữ liệu, đề xuất hỗ trợ và `evidence_refs`.
- [ ] **P4-06** Validator kiểm tra schema, facts/evidence references, nội dung unsupported, cấm thay đổi risk score.
- [ ] **P4-07** Khi API lỗi/timeout/output invalid, dùng **Rule-based Template** chỉ từ facts xác thực, gắn status `BRIEF_FALLBACK`.
- [ ] **P4-08** Ghi `prompt_version`, `guidelines_version`, `provider/model`, `latency_ms`, `validation_status`, token/cost nếu có.
- [ ] **P4-09** Đánh giá trên test cases bằng rubric: factual correctness, grounding, safety, usefulness; có người review.
- [ ] **P4-10** Test các ca hallucination, thiếu dữ liệu, prompt injection trong dữ liệu đầu vào và provider outage.

**Deliverables:** `generate_advisor_brief(prediction_id)` hoặc service tương đương, prompt/guidelines versioned, validator, fallback và rubric evaluation.

**Definition of Done:** Mỗi nhận định thực tế phải có căn cứ; lỗi LLM không ngăn người dùng xem prediction có sẵn; fallback không bị hiển thị như một validated LLM brief.

### Phase 5 — Streamlit Dashboard & Human Review (mock từ tuần 3; tích hợp tuần 7)

- [ ] **P5-01** Trang **Cohort Overview**: danh sách sinh viên, điểm rủi ro, lọc/sắp xếp, trạng thái review.
- [ ] **P5-02** Trang **Student Risk Detail**: risk score, model version, cutoff, feature indicators, SHAP evidence, missing data/uncertainty.
- [ ] **P5-03** Trang **Advisor Brief Review**: xem brief/evidence, **Approve / Edit / Reject**, lưu nội dung sau sửa và lý do quyết định.
- [ ] **P5-04** Trang **Case Review**: **Intervene / Monitor / Dismiss**, ghi chú, action owner và follow-up nếu cần.
- [ ] **P5-05** Hiển thị rõ `BRIEF_FALLBACK`, `INSUFFICIENT_DATA`, failure state; không tạo cảm giác dự đoán là sự thật chắc chắn.
- [ ] **P5-06** Streamlit **chỉ** gọi Backend API; không gọi model/LLM bằng API key từ UI.
- [ ] **P5-07** Thêm phân quyền ở các hành động review, xác nhận trước hành động ảnh hưởng trạng thái và kiểm thử UX cơ bản.

**Deliverables:** 4 màn hình MVP, API client, user flow từ danh sách tới review, UX smoke tests.

**Definition of Done:** Có thể dùng dashboard để xem 1 ca thật từ OULAD, duyệt/sửa/từ chối brief, đưa case decision và thấy audit event trong DB.

### Phase 6 — End-to-end, MLOps, Security, Deployment (xuyên suốt; tổng kết tuần 8–10)

- [ ] **P6-01** Tạo CI workflow chạy formatting/lint, unit tests, API contract tests, leakage tests, integration tests.
- [ ] **P6-02** Viết scripts tái lập ETL → train → evaluate → artifact → infer với config/seed/version.
- [ ] **P6-03** Quản lý artifact manifest gồm dataset checksum, code commit, model version, feature schema, threshold và các metric.
- [ ] **P6-04** Containerize backend/dashboard (khuyến nghị Docker Compose cho MVP); cung cấp `.env.example`, không commit real secrets.
- [ ] **P6-05** Chạy E2E với database sạch; kiểm tra migration, seed/sample data và backup/restore.
- [ ] **P6-06** Thiết lập structured logging: request/correlation ID, component, status, error code; tránh log raw data không cần thiết.
- [ ] **P6-07** Theo dõi latency inference, LLM p50/p95, error/fallback rate, model distribution, missing data, prompt/model versions và chi phí LLM.
- [ ] **P6-08** Định nghĩa ngưỡng vận hành/SLO **đề xuất** sau khi có số đo; không ghi số giả là kết quả thực nghiệm.
- [ ] **P6-09** Viết rollback runbook: model version trước, prompt version trước, database migration và feature compatibility.
- [ ] **P6-10** Chạy đủ 3 demo: normal, AI failure/uncertainty, production incident.
- [ ] **P6-11** Tổng hợp báo cáo chất lượng ML, LLM, hệ thống, user value và limitations.

**Deliverables:** pipeline có thể tái lập, CI/CD, bản deploy demo, monitoring/report, incident runbook, final engineering demo.

**Definition of Done:** Người khác clone repository, cấu hình secrets/dữ liệu hợp lệ và làm theo README có thể chạy toàn bộ demo; khi LLM lỗi hoặc model/input bất thường, hệ thống vẫn thể hiện trạng thái an toàn, có log và kịch bản phục hồi.

---

## 5. Phân công song song và trách nhiệm

Không có tên thành viên trong nguồn tài liệu, nên các vai trò dưới đây **chưa được gán người**. Với nhóm 4 người, có thể phân như sau; nếu số người khác, điều chỉnh owner nhưng giữ trách nhiệm kỹ thuật.

| Workstream | Owner (điền tên) | Công việc chính | Interface cần phối hợp |
|---|---|---|---|
| **A — Data/ML** | `TBD` | ETL OULAD, cutoff, features, LR/LightGBM, evaluation, SHAP | Bàn giao inference/evidence contract cho B và C |
| **B — Backend/MLOps** | `TBD` | Flask, System DB, Orchestrator, audit, tests/CI, deploy | API contracts cho C/D; tích hợp artifact từ A |
| **C — LLM/Quality** | `TBD` | Guidelines, context, prompt, validator, fallback, LLM evaluation | Nhận evidence từ A/B; trả brief schema cho B/D |
| **D — Frontend/UX** | `TBD` | Streamlit, brief review, case decision, UX, demo cases | Gọi API từ B; review workflows cùng C |

**Điểm phối hợp bắt buộc:**

- **Trước tuần 4:** A/B/C/D ký xác nhận prediction và brief contracts.
- **Cuối tuần 5:** A bàn giao artifact và fixtures; B tích hợp inference vào core.
- **Trong tuần 6:** C test bằng evidence thật; D hoàn thiện UI trên mock API ổn định.
- **Trong tuần 7:** B/C/D ghép end-to-end; A hỗ trợ các lỗi evidence/model.
- **Tuần 8–10:** Tất cả cùng sở hữu test coverage, incident demo và báo cáo.

---

## 6. Cấu trúc repository đề xuất

```text
learnguard/
├── README.md
├── .env.example
├── .gitignore
├── pyproject.toml             # hoặc requirements*.txt có pin version
├── compose.yaml               # đề xuất cho môi trường demo
├── configs/
│   ├── data.yaml
│   ├── train.yaml
│   └── inference.yaml
├── data/
│   ├── README.md              # cách tải OULAD, không commit raw data tùy tiện
│   ├── raw/                   # gitignored
│   ├── interim/               # gitignored
│   └── processed/             # gitignored / artifact store
├── ml/
│   ├── ingestion/
│   ├── validation/
│   ├── features/
│   ├── training/
│   ├── evaluation/
│   ├── inference/
│   └── explainability/
├── artifacts/
│   ├── README.md              # manifest, provenance, model versions
│   └── manifests/
├── backend/
│   ├── app.py
│   ├── api/
│   ├── services/
│   │   ├── orchestrator.py
│   │   ├── prediction_service.py
│   │   ├── advisor_service.py
│   │   └── audit_service.py
│   ├── models/
│   ├── schemas/
│   └── migrations/
├── llm/
│   ├── prompts/
│   ├── guidelines/
│   ├── context_builder.py
│   ├── provider_adapter.py
│   ├── validator.py
│   └── fallback.py
├── dashboard/
│   ├── app.py
│   ├── pages/
│   └── api_client.py
├── tests/
│   ├── unit/
│   ├── data_leakage/
│   ├── contracts/
│   ├── integration/
│   └── e2e/
├── scripts/
│   ├── prepare_data.py
│   ├── train.py
│   ├── evaluate.py
│   ├── batch_predict.py
│   └── demo_seed.py
├── docs/
│   ├── architecture.md
│   ├── api-contracts.md
│   ├── data-dictionary.md
│   ├── model-card.md
│   ├── runbook.md
│   └── decisions.md
└── .github/workflows/
    └── ci.yml
```

Cấu trúc là **gợi ý tổ chức mã nguồn**, không bắt buộc phải dùng đúng từng đường dẫn.

---

## 7. Các hợp đồng dữ liệu tối thiểu cần khóa sớm

### 7.1. Risk prediction response (ví dụ minh họa, không phải kết quả ML thật)

```json
{
  "prediction_id": "pred-example-001",
  "student_key": {
    "id_student": "example-123",
    "code_module": "EXAMPLE",
    "code_presentation": "202XJ"
  },
  "cutoff_day": 27,
  "status": "READY",
  "risk_score": 0.73,
  "predicted_label": 1,
  "threshold": 0.55,
  "model_version": "lgbm-demo-v1",
  "feature_snapshot_id": "snap-example-001",
  "risk_factors": [
    {
      "feature": "vle_clicks_days_0_27",
      "observed_value": 12,
      "shap_value": 0.18,
      "evidence_id": "ev-example-01"
    }
  ],
  "limitations": ["Only observations available through day 27 were used"]
}
```

**Validation yêu cầu:** `risk_score` trong `[0,1]` nếu `status=READY`; `predicted_label` được suy ra từ threshold của model đã chọn; `model_version`, cutoff và snapshot ID không được thiếu; dữ liệu chưa đủ thì dùng trạng thái lỗi/abstain, không tự bịa score.

### 7.2. Advisor Brief response (ví dụ schema tối thiểu)

```json
{
  "brief_id": "brief-example-001",
  "prediction_id": "pred-example-001",
  "status": "BRIEF_VALIDATED",
  "summary": "Tình hình học tập cần được cố vấn xem xét.",
  "observations": [
    {
      "text": "Mức tương tác LMS trong giai đoạn quan sát thấp.",
      "evidence_refs": ["ev-example-01"]
    }
  ],
  "uncertainties": ["Dữ liệu hiện tại không xác định nguyên nhân của xu hướng này."],
  "suggested_support_options": ["Cố vấn trao đổi để xác minh các khó khăn trong học tập."],
  "requires_human_review": true,
  "prompt_version": "advisor-prompt-v1",
  "guidelines_version": "guidelines-v1"
}
```

Một brief do Rule-based Template tạo phải có `status=BRIEF_FALLBACK`, đồng thời giao diện hiển thị thông báo rõ ràng. Tránh dùng cùng trạng thái `BRIEF_VALIDATED` cho cả hai loại đầu ra.

### 7.3. Audit event tối thiểu

`event_id`, `timestamp`, `actor_id`, `actor_role`, `action`, `entity_type`, `entity_id`, `previous_status`, `new_status`, `model_version`, `prompt_version`, `request_id`.

Lưu được lịch sử sửa brief nhưng không ghi đè/xóa mất evidence gốc. Không cần lưu toàn bộ prompt hoặc dữ liệu cá nhân vào log vận hành nếu không cần thiết.

---

## 8. Chiến lược kiểm thử và tiêu chí nghiệm thu

### 8.1. Checklist theo Functional Requirements

| FR | Phần mềm/kiểm thử chứng minh | Hoàn thành |
|---|---|:---:|
| **FR-01** Data ingest + feature engineering | Pipeline tạo snapshot từ OULAD | [ ] |
| **FR-02** Temporal correctness | Tự động chặn future feature/label leakage | [ ] |
| **FR-03** Non-generative ML | Model đã train trả score, label, version | [ ] |
| **FR-04** Dashboard | Danh sách, filter, ranking và student detail | [ ] |
| **FR-05** Explanation/uncertainty | SHAP evidence, limitations, abstain state | [ ] |
| **FR-06** LLM Advisor Brief | Nội dung có evidence refs, validator + rubric | [ ] |
| **FR-07** Human review | Approve/Edit/Reject; lưu sửa đổi và quyết định | [ ] |
| **FR-08** Safe failure | Missing-data / uncertain-model / LLM-down fallback | [ ] |
| **FR-09** Traceability | Model/prompt/data versions, review/audit/error logs | [ ] |

### 8.2. Test suite cần có

- **Unit/data:** key uniqueness, schema validation, datetime/cutoff filter, null handling, mapping target.
- **Leakage:** cố ý chèn `final_result`, ngày >27, kết quả assessment chưa khả dụng; pipeline phải loại/chặn.
- **ML:** split integrity, transformer fit chỉ trên train, model artifact load, prediction reproducibility, feature schema mismatch.
- **LLM:** schema invalid, unsupported reference, hallucinated facts, unsupported causal claim, timeout, rate limit, injected instruction.
- **API/backend:** auth/RBAC, invalid state transition, retry/idempotency, duplicate review, consistent DB transaction, audit event.
- **Frontend/E2E:** display đúng prediction/version/status; Edit lưu text mới; Reject và Case Decision không lẫn với nhau.
- **Operations:** model artifact unavailable, DB unavailable, provider API outage, recovery/rollback rehearsal.

### 8.3. Quality metrics cần báo cáo (không tự đặt kết quả trước)

| Phân hệ | Metrics/kiểm chứng |
|---|---|
| **ML** | Precision, Recall, F1, PR-AUC, confusion matrix, false negatives, FPR |
| **Alert workload** | Precision@K, Recall@K, % cohort flagged, reviewer capacity |
| **Data integrity** | 100% các ca cố ý tiêm leakage trong test suite được phát hiện/chặn |
| **LLM** | Groundedness/factual correctness, helpfulness, safety bằng rubric; tỷ lệ brief bị reject/edit |
| **Human oversight** | 100% đề xuất can thiệp phải được cố vấn xem xét trước khi thực hiện |
| **System** | ETL/inference duration, LLM p50/p95 latency, failure/fallback rate, LLM cost |
| **User value** | Thời gian cố vấn xử lý cùng nhóm tình huống khi có/không có trợ lý; feedback về tính hữu ích |
| **Robustness** | Slice evaluation theo course/presentation, missing data, drift/shift khi có dữ liệu mới |

Ngoài các điều kiện bắt buộc trong đề bài, mọi SLO/threshold khác nên là **mục tiêu nội bộ đề xuất** và cần được đo/duyệt trước khi tuyên bố đạt.

---

## 9. Ba kịch bản demo bắt buộc

### Demo A — Normal case

1. Chọn một cohort OULAD tại cutoff ngày 27.
2. Chạy (hoặc mở kết quả của) batch inference với artifact đã version.
3. Dashboard hiển thị risk score, threshold, model version, SHAP evidence.
4. Tạo Advisor Brief có evidence references hợp lệ.
5. Cố vấn mở brief, chỉnh sửa hoặc approve, chọn case decision.
6. Kiểm tra DB/audit event chứng minh thao tác và nguồn gốc dự đoán.

**Pass:** đi trọn luồng mà không dùng mock data ngoài những fixture được giới thiệu rõ.

### Demo B — AI failure / uncertainty

1. Giả lập lỗi LLM API, timeout hoặc trả nội dung sai schema/unsupported claim.
2. Validator từ chối nội dung không đạt; kích hoạt rule-based fallback từ evidence có thật.
3. Dashboard ghi rõ đây là fallback, không có một brief được xác thực giả.
4. Nếu feature thiếu/không hợp lệ, model path trả `INSUFFICIENT_DATA` hoặc trạng thái tương đương, không dự đoán tùy tiện.

**Pass:** hệ thống không hallucinate, không che giấu lỗi và không tự quyết định can thiệp.

### Demo C — Production incident / recovery

1. Giả lập backend dependency/model artifact hoặc database lỗi theo kế hoạch đã chọn.
2. Chứng minh log/health/metrics ghi nhận được sự cố; UI hiển thị error state rõ ràng.
3. Thực hiện rollback hoặc phục hồi theo runbook, bảo vệ dữ liệu/audit state.
4. Kiểm tra lại endpoint health, prediction API và case record sau phục hồi.

**Pass:** có đường dẫn chẩn đoán → phản ứng → khôi phục → xác nhận, không chỉ giải thích bằng lời.

---

## 10. Rủi ro và phương án kiểm soát

| Rủi ro | Mức ưu tiên | Kiểm soát | Owner |
|---|---|---|---|
| Temporal/target leakage | P0 | Feature allowlist, temporal tests, immutable cutoff contract | Data/ML |
| False negatives | P0 | Recall, FN case analysis, cho phép cố vấn tự xem ca khác | Data/ML + UI |
| False positives / quá tải | P0 | Threshold tuning, alert workload, ranked list | Data/ML + Product |
| Hallucinated/ungrounded advice | P0 | Evidence refs, validator, human review, no causal inference | LLM + Backend |
| API/LLM outage | P0 | Timeout, fallback status, retries có giới hạn, audit | LLM + Backend |
| Sai phạm dữ liệu riêng tư | P0 | Data minimization, RBAC, secrets, redact logs | Backend/MLOps |
| Schema mismatch giữa module | P1 | Shared Pydantic/JSON schemas, contract tests | Tất cả |
| Không reproduce được model | P1 | Dataset checksum, config/seed, artifact versions, CI | Data/ML + MLOps |
| Model/generalization shift | P1 | Slice evaluation, monitoring, limitations | Data/ML |
| Chậm tích hợp vì làm giao diện/LLM quá sớm | P1 | Mock contracts, G1/G2 integration gates | Tech lead |

---

## 11. Milestones và thứ tự ưu tiên khi thiếu thời gian

### M0 — Repo và contracts sẵn sàng

- [ ] Có README, source structure, API mock và JSON contracts.
- [ ] Có cutoff/target/cohort rules và definition-of-done được mọi người đồng ý.

### M1 — **ML vertical slice đầu tiên** (ưu tiên tuyệt đối)

- [ ] OULAD → feature snapshot ngày 27.
- [ ] Logistic Regression + LightGBM được train/so sánh đúng protocol.
- [ ] Chọn threshold trên validation, có báo cáo test và SHAP evidence.
- [ ] Backend API trả một prediction thật cho Dashboard.

### M2 — Advisor brief + Human Review

- [ ] LLM tạo brief có validator; fallback an toàn.
- [ ] Streamlit review Approve/Edit/Reject và Case Decision.
- [ ] Database lưu đủ audit và version.

### M3 — Deployable/Operable system

- [ ] CI, test end-to-end, reproducibility, Docker/deployment.
- [ ] Monitoring/observability và incident runbook.
- [ ] Chạy đủ 3 kịch bản demo và báo cáo kết quả.

**Nếu bị giới hạn thời gian:**

1. Không đánh đổi correctness của cutoff/cohort/label, test leakage, review và error handling.
2. Giảm scope UI, số biểu đồ, automation nâng cao hoặc tích hợp LMS thật.
3. Dùng SQLite thay PostgreSQL cho demo nếu phù hợp, nhưng giữ abstraction và migration/schema rõ ràng.
4. Không thêm RAG, Kubernetes hay multi-model serving trừ khi có lý do được chứng minh.

---

## 12. Bảng công việc tuần hiện tại (copy để quản lý sprint)

| ID | Task | Owner | Status | Deadline | Bằng chứng hoàn thành |
|---|---|---|---|---|---|
| P0-03 | Chốt data cutoff/cohort/target | `TBD` | `TODO` | `TBD` | Data contract + unit tests |
| P0-04 | Chốt API/prediction/brief schemas | `TBD` | `TODO` | `TBD` | JSON schema + fixtures |
| P1-03 | Tạo cohort ngày 27 | `TBD` | `TODO` | `TBD` | Snapshot report |
| P1-09 | Viết leakage tests | `TBD` | `TODO` | `TBD` | CI/test logs |
| P2-03 | Logistic Regression baseline | `TBD` | `TODO` | `TBD` | Train script + metrics |
| P2-04 | LightGBM candidate | `TBD` | `TODO` | `TBD` | Train script + metrics |
| P3-03 | Flask skeleton + DB | `TBD` | `TODO` | `TBD` | Running service + migration |
| P5-01 | Streamlit overview mock | `TBD` | `TODO` | `TBD` | UI screenshot/demo |

**Các trạng thái khuyến nghị:** `TODO` → `IN_PROGRESS` → `IN_REVIEW` → `DONE` hoặc `BLOCKED`.  
**Quy tắc kết thúc task:** có source code + test (nếu áp dụng) + PR review + bằng chứng đầu ra, không đánh dấu DONE chỉ vì “đã code xong”.

---

## 13. Các quyết định nhóm còn phải ghi nhận

- [ ] Hạ tầng DB demo: SQLite hay PostgreSQL?
- [ ] Cách chọn split train/validation/test đảm bảo so sánh công bằng và hạn chế leakage giữa học phần/kỳ học/sinh viên?
- [ ] Chính sách threshold/khả năng review của cố vấn được nhóm chọn sau validation là gì?
- [ ] Điều kiện tối thiểu để `abstain` khi data thiếu/không hợp lệ là gì?
- [ ] Provider LLM, budget, timeout và rate limit là bao nhiêu?
- [ ] Nơi lưu artifact/model registry đơn giản, cơ chế rollback và deployment target là gì?
- [ ] Phiên bản Common Advisor Guidelines do giảng viên cấp và rubric chính thức là gì?

Mỗi quyết định nên có `decision_id`, ngày, người chịu trách nhiệm, lựa chọn được chốt, lý do, tác động và link PR/tài liệu. **Không coi những mục này là đã chốt nếu nhóm chưa xác nhận.**

---

## 14. Definition of Done của toàn dự án

Dự án LearnGuard đạt trạng thái sẵn sàng demo/bảo vệ khi:

- [ ] Đúng prediction problem, cohort và cutoff **ngày 0–27**, không temporal/target leakage.
- [ ] Tự train baseline ML + model khác; cùng evaluation protocol; có report metric và threshold/workload.
- [ ] Có risk score, model version, explainable evidence và trạng thái uncertain/error.
- [ ] Có LLM Advisor Brief grounded trong evidence, dùng guidelines và validator/fallback an toàn.
- [ ] Có Streamlit Dashboard, review/chỉnh sửa/duyệt/từ chối brief và case decision.
- [ ] Có backend/API, System DB, audit log và kiểm soát quyền tối thiểu.
- [ ] Có reproducibility, CI/test tự động, deployment, logging/monitoring và incident runbook.
- [ ] Demo **Normal → AI failure/uncertainty → Production incident**.
- [ ] Báo cáo đầy đủ ML quality, LLM quality, system quality, limitations và trade-offs.

**Ưu tiên thực thi đầu tiên:** hoàn tất **G0** rồi đạt **M1**: một sinh viên OULAD → feature ngày 27 → LightGBM/threshold → SHAP → Flask API → Streamlit. Sau đó mới hoàn thiện Advisor Brief, Human Review và vận hành.

---

## 15. Nguồn tham chiếu nội bộ

1. **`CHỦ ĐỀ 4.docx`** — Product Definition, prediction contract, FR-01…FR-09, quality criteria, assumptions/risks.
2. **`architecture.drawio`** — 4 lớp: Streamlit UI/HITL, Orchestrator + Audit, OULAD/LightGBM/SHAP, Prompt/Context/LLM/Fallback, System DB.
3. **`LEARNGUARD_SYSTEM_ARCHITECTURE_TECHNICAL_DESIGN_REVISED.docx`** — tài liệu thiết kế đã đồng bộ, schemas/workflows/testing/MLOps gợi ý.
4. **`Group-projects.pdf`** — yêu cầu kỹ thuật hệ thống AI-enabled, tiến độ 10 tuần và 3 tình huống final demo.

*Lưu ý: Đây là kế hoạch thực hiện, không phải báo cáo xác nhận đã triển khai xong. Các mốc, số đo, owners và lựa chọn còn mở cần được nhóm cập nhật khi triển khai thực tế.*
