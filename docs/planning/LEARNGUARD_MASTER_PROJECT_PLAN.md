# LEARNGUARD — PROJECT HANDBOOK & TEAM DELIVERY PLAN

**Tài liệu tổng thể dự án · Phiên bản 1.0 · Ngày 04/11/2026**
**Nhóm:** Hùng — Data & ML · Đạt — LLM & AI · Công Anh — Backend & Ops · Quý — Frontend & Ops
**Đối tượng sử dụng tài liệu:** Cả nhóm, giảng viên hướng dẫn và người review kỹ thuật.
**Trạng thái:** Kế hoạch làm việc và tiêu chuẩn nghiệm thu; **không phải báo cáo xác nhận hệ thống đã hoàn thành**.

> **Cách đọc:** PHẦN I là tài liệu dự án và trạng thái thực tế; PHẦN II là quy tắc làm việc nhóm; PHẦN III là backlog tổng quát theo từng người; PHẦN IV hướng dẫn từng đầu việc phải làm thế nào và phối hợp với ai; PHẦN V–VII là lộ trình, kiểm thử, bàn giao và quản lý rủi ro. Mọi công việc chưa có bằng chứng từ repository/CI phải được ghi `CHƯA XÁC MINH`, không tự coi là `DONE`.

---

# PHẦN I — TÀI LIỆU CỦA PROJECT

## 1. Nguồn yêu cầu, quyết định kiến trúc và độ tin cậy

| Nguồn | Vai trò | Nội dung dùng làm căn cứ |
|---|---|---|
| `CHỦ ĐỀ 4.docx` | **Yêu cầu nghiệp vụ gốc** | Early warning trên OULAD; cutoff ngày 0–27; định nghĩa nhãn; FR-01 đến FR-09; Human Oversight; tiêu chí chất lượng |
| `Group-projects.pdf` | **Yêu cầu của môn MLOps** | ML tự huấn luyện + LLM + API/UI + data pipeline; kiểm thử tự động; versioning; deployment; logging/monitoring; 3 tình huống demo; lộ trình môn 10 tuần |
| `architecture` / `architecture.drawio` | **Kiến trúc logic nhóm đã thiết kế** | ML + SHAP; Orchestrator; Prompt/Context; LLM API; fallback; Audit; System DB; Human Review |
| `LEARNGUARD_SYSTEM_ARCHITECTURE_TECHNICAL_DESIGN_REVISED.docx` | **Thiết kế kỹ thuật tham khảo đã căn chỉnh** | Data flow, DB/API, MLOps, trách nhiệm module, quality và testing; phần thiết kế không phải bằng chứng code đã chạy |
| Quyết định nhóm trong trao đổi | **Cập nhật cách triển khai** | **Next.js thay Streamlit** ở Presentation Layer; Hùng/Đạt/Công Anh/Quý theo phân công đã chốt; Công Anh + Quý chia sẻ Ops |
| `LEARNGUARD_48H_TEAM_EXECUTION_PLAN.md` | **Kế hoạch checkpoint ngắn hạn** | Ưu tiên vertical slice demo/test; chỉ là kế hoạch, không tự chứng minh các task đã xong |

**Quy tắc ưu tiên khi khác nhau:** yêu cầu bài toán trong `CHỦ ĐỀ 4` và yêu cầu MLOps trong `Group-projects` là ràng buộc; sơ đồ quyết định ranh giới module; lựa chọn Next.js mới của nhóm thay vị trí Streamlit trong sơ đồ gốc; lựa chọn chi tiết nào chưa kiểm chứng phải gắn nhãn `ĐỀ XUẤT`.

## 2. Thực trạng được xác nhận tại thời điểm lập tài liệu

| Hạng mục | Trạng thái hiện biết | Căn cứ và hành động tiếp |
|---|---|---|
| Phân vai 4 người | **ĐÃ CHỐT** | Hùng — ML; Đạt — AI; Công Anh — Backend; Quý — Frontend; Công Anh/Quý — Ops |
| Công nghệ Frontend | **ĐÃ CHỌN** | Next.js; cần cập nhật hình kiến trúc bản chính thức thay cho node Streamlit |
| Kiến trúc logic | **ĐÃ CÓ TÀI LIỆU** | Có sơ đồ 4 lớp, chưa chứng minh mọi service đã được triển khai |
| Data/ML pipeline cơ bản của Hùng | **ĐÃ ĐƯỢC NHÓM THÔNG BÁO LÀ CÓ** | Cần kiểm tra nguồn, feature cutoff, model artifact, SHAP, test và kết quả evaluation |
| ML → Backend contract và SHAP evidence | **CHƯA XÁC MINH** | Hùng/Công Anh/Đạt cần chốt schema và payload mẫu |
| Flask Backend, DB, tích hợp ML | **CHƯA XÁC MINH** | Cần code, API smoke tests, dữ liệu được lưu thật |
| Advisor Brief / citation / chat | **CHƯA XÁC MINH** | Cần dịch vụ AI, evaluation và test failure; không suy ra từ mock UI |
| Next.js frontend và bộ test | **CHƯA XÁC MINH** | Có kế hoạch T1 testing; chưa có kết quả repo/CI được cung cấp trong yêu cầu này |
| CI/CD, deployment, System E2E, monitoring | **CHƯA XÁC MINH** | Công Anh/Quý phải đưa link CI, logs và hướng dẫn tái lập khi làm xong |

**Việc cần làm đầu tiên:** mỗi owner mở repository, đối chiếu từng task ở PHẦN III và cập nhật `status`, `PR/commit`, `test evidence`, `blocker`. Bảng trên thể hiện **tình hình được biết qua trao đổi**, không thay thế một lần audit code chính thức.

## 3. Product Definition

**Tên:** LearnGuard — Student Success Early-Warning Assistant.
**Người dùng chính:** Giảng viên/cố vấn học tập.
**Người hưởng lợi:** Sinh viên được hỗ trợ.
**Mục tiêu:** Phát hiện sớm các hồ sơ sinh viên có nguy cơ không hoàn thành thành công học phần để cố vấn ưu tiên xem xét, hiểu bằng chứng, chuẩn bị phương án hỗ trợ và tự đưa ra quyết định cuối cùng.

**Hành trình sử dụng cốt lõi:**

1. Cố vấn vào **Tổng quan** để xem số sinh viên cần quan tâm và số hồ sơ chưa xem xét.
2. Mở **Danh sách sinh viên** và một **Hồ sơ sinh viên** theo học phần/kỳ mở lớp.
3. Xem **risk score, thời điểm dự báo, 2–3 tín hiệu nổi bật, các nguồn dữ liệu có thể kiểm tra**.
4. Xem **Advisor Brief** từ LLM; kiểm tra citation; có thể hỏi thêm trong **AI Chat**.
5. **Approve/Edit/Reject** Advisor Brief, rồi ghi **Intervene/Monitor/Dismiss** đối với trường hợp sinh viên (hai nghiệp vụ khác nhau).
6. Hệ thống lưu trạng thái và audit; khi AI lỗi vẫn hiển thị dự đoán/bằng chứng đã xác minh, không bịa kết quả.

**Trong phạm vi:** pipeline OULAD, early prediction, SHAP/evidence, Advisor Brief, Dashboard/Profiles, review/case decision, logs, tests, CI/CD, demo recovery.
**Ngoài phạm vi bắt buộc:** tự động gửi thông báo cho sinh viên; tự quyết định học vụ, kỷ luật/chấm điểm; suy đoán tâm lý/động cơ; chứng minh tác động can thiệp trong trường đại học thật; tích hợp LMS thật; automatic retraining phức tạp.

## 4. Định nghĩa bài toán ML — không được thay đổi tùy tiện

| Nội dung | Quy ước bắt buộc |
|---|---|
| Dataset | OULAD — thống nhất phiên bản dữ liệu và manifest |
| Prediction unit | `(id_student, code_module, code_presentation)` |
| Prediction time | Cuối tuần 4 — **ngày 0–27**, chỉ dữ liệu đã khả dụng trong cửa sổ đó |
| Eligible cohort | Sinh viên còn đăng ký tại cutoff; loại người Withdrawn tại/trước cutoff |
| Target `at_risk = 1` | `Fail` hoặc `Withdrawn` **sau** cutoff |
| Target `at_risk = 0` | `Pass` hoặc `Distinction` |
| ML protocol | Ít nhất Logistic Regression baseline + một candidate (LightGBM theo sơ đồ); cùng split và preprocessing hợp lệ |
| Threshold | Chọn trên validation; báo cáo ảnh hưởng lên alert workload; không tối ưu bằng test set |
| Evaluation | Precision, Recall, F1, PR-AUC, confusion matrix cho lớp at-risk; thêm FPR, Precision@K/Recall@K khi phù hợp |
| Explainability | SHAP diễn giải model contribution; không suy diễn quan hệ nhân quả |

Feature thiếu thời điểm khả dụng phải loại khỏi benchmark chính hoặc được đánh dấu để kiểm chứng. Không dùng `final_result`, future LMS events hoặc điểm đánh giá chưa khả dụng tại ngày 27 làm feature.

## 5. Kiến trúc triển khai đã chọn

```mermaid
flowchart TB
    UI["Quý — Next.js Advisor Workspace"]
    API["Công Anh — Flask API + Orchestrator"]
    DB[("System DB + Audit")]
    ML["Hùng — OULAD + Logistic Regression / LightGBM + SHAP"]
    AI["Đạt — Context + Brief + Chat + Citation Validator"]
    LLM["OpenAI/Gemini API (adapter)"]
    UI <-->|"REST / review"| API
    API <--> DB
    API <-->|"predict / evidence"| ML
    API <-->|"context / validated response / fallback"| AI
    AI <-->|"structured prompt/response"| LLM
```

**Kiến trúc logic gốc:** User Interface, Core, Non-generative ML và LLM Advisor, cùng System DB/Audit. **Điều chỉnh chính thức cho sản phẩm:** thay Streamlit bằng Next.js; giữ Backend Flask là lớp điều phối trung tâm, không cho Browser trực tiếp gọi ML hoặc LLM API bằng secret key.

**Lựa chọn vận hành khuyến nghị:** Flask modular monolith, prediction chạy batch rồi lưu DB; LLM generate-on-demand khi cần; PostgreSQL nếu đã thiết lập, SQLite có thể dùng cho bản demo nhỏ có test; không cần microservice/Kubernetes ở MVP. Đây là lựa chọn triển khai, không phải yêu cầu bắt buộc của `CHỦ ĐỀ 4`.

## 6. Hợp đồng dữ liệu bắt buộc phải thống nhất

**Không dùng một `prediction schema` chung mơ hồ.** Ít nhất phân biệt:

| Contract | Bên tạo → Bên nhận | Nội dung và trách nhiệm |
|---|---|---|
| `MLPredictionOutput` | **Hùng → Công Anh** | `feature_snapshot_id`, `model_version`, `cutoff_day`, `risk_score`, `threshold`, `predicted_label`, `shap` và schema version |
| `SHAPContribution` | **Hùng → Công Anh/Đạt** | `feature_name`, `feature_value`, `shap_value`, `explained_class`, `output_space`, `base_value`, nguồn feature/provenance nếu có |
| `StoredPrediction` + `EvidenceRecord` | **Công Anh → Đạt/Quý** | `prediction_id`, enrollment key, stable `evidence_id`, source refs, risk category, review status, link truy xuất đúng quyền |
| `AdvisorBrief` | **Đạt → Công Anh → Quý** | summary, claims/evidence IDs, suggested actions, limitations, validation/fallback status, prompt version |
| `ChatResponse` | **Đạt → Công Anh → Quý** | answer, `citations[]`, limitations, status; session gắn với student/enrollment đúng quyền |
| `ReviewDecision` | **Quý → Công Anh** | `brief_review` và `case_decision` lưu độc lập, actor/timestamp/version, audit |

**Các bất biến cross-module:** `risk_score` không do LLM tính lại; `evidence_id` phải resolve ra một record có nguồn; `model_version`, cutoff, enrollment key phải truy vết được; chỉ Backend cấp ID và kiểm tra quyền; một lời khẳng định có citation tồn tại **chưa chắc đã được nguồn hỗ trợ về ngữ nghĩa**, Đạt cần validation bổ sung.

### 6.1. Ví dụ contract tối thiểu (minh họa, chưa phải contract đã được nhóm ký duyệt)

```json
{
  "feature_snapshot_id": "fs_001",
  "model_version": "lightgbm_v1",
  "cutoff_day": 27,
  "risk_score": 0.78,
  "threshold": 0.65,
  "predicted_label": 1,
  "shap": {
    "explained_class": "at_risk",
    "output_space": "raw",
    "base_value": -0.4,
    "feature_contributions": [
      {"feature_name": "vle_clicks_week4", "feature_value": 5, "shap_value": 0.31}
    ]
  }
}
```

**Cần chốt trước khi dùng thật:** quy ước dấu SHAP/positive class; `raw` hay `probability`; output SHAP cộng với base value phải khớp model output trong cùng output space (không cộng raw contributions để suy ra trực tiếp xác suất). Các con số trên hoàn toàn là dữ liệu mẫu.

## 7. Yêu cầu chức năng và phương pháp chứng minh

| Yêu cầu | Phần chính | Cách chứng minh khi nghiệm thu |
|---|---|---|
| FR-01 — OULAD & features | Hùng | Data pipeline + feature snapshot mẫu có provenance |
| FR-02 — Temporal correctness | Hùng | Automated leakage tests, cohort eligibility, cutoff 27 |
| FR-03 — ML risk | Hùng + Công Anh | Baseline/candidate evaluation + API trả score/model version |
| FR-04 — Dashboard | Quý + Công Anh | Browser E2E từ tổng quan đến profile trên dữ liệu DB |
| FR-05 — Evidence/uncertainty | Hùng + Đạt + Quý | SHAP đúng output space; evidence có nguồn; UI hiện giới hạn |
| FR-06 — Grounded LLM brief | Đạt + Công Anh | Brief validated, citation/evidence tests, case review |
| FR-07 — Human oversight | Công Anh + Quý | Approve/Edit/Reject lưu audit; case decision riêng |
| FR-08 — Safe failures | Đạt + Công Anh + Quý | ML error/insufficient data/LLM unavailable không sinh kết luận bịa |
| FR-09 — Traceability/monitoring | Công Anh + Quý; Hùng/Đạt hỗ trợ | Model/prompt version, audit events, CI, logs, deployment/incident demo |

**Tiêu chí product:** đo hiệu quả cảnh báo và khối lượng xử lý; không khẳng định giảm tỷ lệ bỏ học nếu chưa đánh giá thực nghiệm. **Tiêu chí system:** reliability, latency, bảo mật, accessibility, data minimization, automated testing và reproducibility.

---

# PHẦN II — QUY TẮC LÀM VIỆC NHÓM

## 8. Nguyên tắc ownership và hợp tác

1. **Một task có một owner**, các người khác ghi là collaborator/reviewer; không giao task mà không có đầu ra và tiêu chí nghiệm thu.
2. **Code + test + tài liệu bàn giao là một công việc**, không tách test thành việc của người khác ở cuối dự án.
3. **Contract-first:** Thay schema/API phải mở issue, thông báo người nhận, cập nhật fixtures và contract tests cùng PR.
4. **Mock để phát triển song song, không mock để giả vờ hoàn thành:** trạng thái phải phân biệt `MOCK ONLY`, `REAL INTEGRATED`, `NOT VERIFIED`.
5. **Không sửa âm thầm module chuyên môn của owner khác:** cần review của Hùng cho model/SHAP, Đạt cho LLM/citation, Công Anh cho API/DB, Quý cho UI/UX.
6. **Sản phẩm ưu tiên theo vertical slice:** Prediction → Evidence → Advisor Brief → Advisor Review → Audit trước các tính năng phụ như streaming chat, realtime notifications, theme nâng cao.
7. **Quyết định học vụ luôn ở cố vấn:** LLM không suy diễn động cơ/tâm lý, không tự gửi cho sinh viên và không tự đưa ra hành động can thiệp.
8. **Không commit secrets hoặc dữ liệu nhạy cảm:** `.env.example` không chứa giá trị thật; dùng synthetic/OULAD IDs trong tests; log tối thiểu.
9. **Bằng chứng quan trọng hơn nhận định “đã xong”:** phải có code/PR, lệnh test và output, screenshot/video khi phù hợp.
10. **Thất bại được báo sớm:** nếu blocker ảnh hưởng task P0, báo owner liên quan và Công Anh ngay; không chờ buổi tổng kết.

## 9. Git, Pull Request và quy tắc review

- Repository có `main` ổn định. Branch theo task: `feat/ml-H03-shap`, `feat/ai-A04-citations`, `feat/be-B02-api`, `feat/fe-F03-profile`, `test/...`, `ops/...`.
- Mỗi PR ghi **Issue/Task ID**, thay đổi chính, ảnh hưởng contract, các lệnh test đã chạy, test kết quả, cách demo và trạng thái mock/real.
- **Bắt buộc review chéo** tối thiểu một người khác trước merge. ML/SHAP: Công Anh/Đạt review contract; AI: Công Anh; Backend: Quý; Frontend: Công Anh/Đạt tùy màn hình.
- Nhóm nên bật required checks đối với `lint`, `typecheck`, `ml-tests`, `ai-tests`, `backend-tests`, `frontend-tests`, `contract-tests`, `critical-e2e` phù hợp với mức sẵn sàng của repo. Không “bật đỏ rồi bỏ qua”; bổ sung theo giai đoạn và ghi rõ.
- Không tự thay đổi cấu trúc API giữa các nhánh mà không cập nhật `contracts/` và báo người nhận.
- Code được merge không đồng nghĩa chức năng tích hợp đã nghiệm thu: cần test ở môi trường staging dùng API thật.

## 10. Task workflow và Definition of Done

**Trạng thái dùng chung:** `TODO` → `IN PROGRESS` → `IN REVIEW` → `COMPONENT TESTED` → `INTEGRATED` → `DONE`; thêm `BLOCKED`/`NOT VERIFIED` khi cần.

**Definition of Ready:** có owner, mục tiêu, dependencies, API/data contract, acceptance criteria và ví dụ dữ liệu.
**Definition of Done:** code hoàn thành; test tương ứng chạy và pass; docs/README cập nhật; người nhận đã xác nhận tích hợp hoặc ghi rõ pending; không lộ secrets, không lỗi P0 chưa được công khai; link PR/log được đính vào issue.

**Mẫu ghi nhận trong issue:** `Task ID`, `Owner`, `Inputs`, `Steps`, `Acceptance`, `Tests`, `Collaborator`, `Blocker`, `Evidence link`. Test bị skip phải ghi lý do; không được coi là pass.

## 11. Phối hợp và lịch làm việc

- **Họp chốt contract** trước khi triển khai tác vụ phụ thuộc lớn; mỗi lần thay đổi contract cần cập nhật file chung.
- **Daily sync ngắn:** mỗi người báo 3 ý: *đã hoàn thành có bằng chứng; đang bị chặn; bàn giao tiếp theo*. Với mốc gấp có thể sync hai lần/ngày.
- **Demo tích hợp mỗi tuần:** Công Anh khởi động Backend/DB, Quý chạy browser flow, Hùng và Đạt giải thích provenance/LLM behavior.
- **Decision log:** các lựa chọn như DB, threshold, risk levels, LLM provider, auth strategy phải ghi `docs/decisions/ADR-xxx.md` hoặc một decision log tối giản.
- **Triage lỗi:** lỗi feature/SHAP → Hùng; brief/citation → Đạt; API/DB/auth → Công Anh; UI/state → Quý; lỗi cross-module → Công Anh tạo issue và giao owner sau khi khoanh vùng.

## 12. Quy tắc giao hàng giữa các module

Mỗi lần bàn giao interface phải có **(1) schema/type, (2) JSON mẫu hợp lệ, (3) ví dụ lỗi, (4) lệnh test, (5) version/changelog, (6) người nhận xác nhận**.

| Bàn giao | Chủ sở hữu → Người nhận | Thỏa thuận phải rõ |
|---|---|---|
| ML inference + SHAP | Hùng → Công Anh; Đạt review | cutoff, model version, threshold, feature order, SHAP output space, provenance |
| Stored Prediction/Evidence API | Công Anh → Quý, Đạt | stable IDs, 404/403, mapping đúng enrollment, source references |
| AI Advisor/Chat | Đạt → Công Anh; Quý review format | structured output, citation IDs, validated/fallback/failed statuses |
| Review APIs | Công Anh → Quý | approve/edit/reject khác case decision; audit/version/concurrency |
| Frontend test harness | Quý → Công Anh | mock fixtures khớp contracts, Playwright command, screenshots/logs |
| CI jobs & staging | Công Anh + Quý → cả nhóm | job nào pass, artifacts, cách deploy/rollback, health checks |

---

# PHẦN III — CÔNG VIỆC TỔNG QUÁT THEO TỪNG THÀNH VIÊN

## 13. Cách ưu tiên

**P0:** tối thiểu để có luồng hoàn chỉnh, an toàn và kiểm thử được.
**P1:** chất lượng hệ thống, hiệu năng, MLOps và chức năng hỗ trợ nâng cao cần hoàn thiện trước final demo.
**P2:** mở rộng tùy nguồn lực, không được làm ảnh hưởng P0/P1.

## 14. Hùng — Data & ML: backlog tổng quan

| ID | Công việc cụ thể | Đầu ra chính | Ưu tiên |
|---|---|---|---|
| H01 | Audit pipeline hiện có; OULAD cohort, cutoff, label, leakage | Cohort manifest + test report | P0 |
| H02 | Feature Engineering, baseline & LightGBM evaluation | Feature schema + metrics/model artifacts | P0 |
| H03 | SHAP explanation và feature provenance | SHAP contributions + source refs | P0 |
| H04 | `MLPredictionOutput` contract + inference package | Versioned `predict_with_explanation()` + examples | P0 |
| H05 | Automated Data/ML/SHAP tests cho CI | `pytest` suite + fixtures + command | P0 |
| H06 | Reproducibility, artifact/version management | Training manifest + evaluation report | P1 |
| H07 | ML monitoring, drift/quality diagnostics và incident tests | Data/model checks + recovery case | P1 |

## 15. Đạt — LLM & AI: backlog tổng quan

| ID | Công việc cụ thể | Đầu ra chính | Ưu tiên |
|---|---|---|---|
| A01 | Advisor Context Builder và Evidence Selector | Context schema + selector | P0 |
| A02 | Common Advisor Guidelines, prompt & structured output | Prompt versions + Brief schema | P0 |
| A03 | Advisor Brief Generator + provider adapter | Validated Advisor Brief service | P0 |
| A04 | Citation Engine & Grounding Validator | Citation validator + negative tests | P0 |
| A05 | Fallback, uncertainty & AI automated tests | Safe fallback + `pytest` suite | P0 |
| A06 | AI Chat theo sinh viên (có citation) | Chat service + multi-turn policy | P1 |
| A07 | LLM quality evaluation, regression & privacy tests | Evaluation dataset/rubric/report | P1 |

## 16. Công Anh — Backend & Ops: backlog tổng quan

| ID | Công việc cụ thể | Đầu ra chính | Ưu tiên |
|---|---|---|---|
| B01 | Flask skeleton, Database schema, migrations, seeds | Backend + DB chạy được | P0 |
| B02 | Dashboard/Students/Profile/Prediction/Evidence REST APIs | Versioned API contract, testable endpoints | P0 |
| B03 | Batch inference integration, import/upsert, model serving | Prediction persistence + provenance | P0 |
| B04 | AI orchestration (brief/chat/fallback) | AI service integration + status flow | P0 |
| B05 | Advisor Brief Review, Case Decision, Audit | Workflow + persistence + audit | P0 |
| B06 | Authentication, authorization và quyền hồ sơ | Secure API access + negative tests | P0 |
| B07 | Backend unit, DB, API, contract & integration tests | Automated `pytest` suite | P0 |
| B08 | Backend Docker/CI, migration, staging deployment | Reproducible environment + CI | P1 |
| B09 | Logging, metrics, health, incidents, rollback | Ops runbook + monitoring evidence | P1 |
| B10 | System integration coordination và release readiness | End-to-end smoke + release checklist | P1 |

## 17. Quý — Frontend & Ops: backlog tổng quan

| ID | Công việc cụ thể | Đầu ra chính | Ưu tiên |
|---|---|---|---|
| F01 | Next.js project/layout/design system tối giản | Advisor Workspace shell | P0 |
| F02 | Dashboard và Students List | Tổng quan, search/filter/list | P0 |
| F03 | Student Profile + Evidence/Citation Drawer | Profile và nguồn dữ liệu dễ hiểu | P0 |
| F04 | Advisor Brief Review + Case Decision UI | Review/edit/approve/reject & action UI | P0 |
| F05 | AI Chat UI theo sinh viên | Chat + citations + error/fallback states | P1 |
| F06 | Vitest/RTL, mock fixtures, component tests | Frontend unit/component suite | P0 |
| F07 | Playwright mock E2E, responsive, accessibility, performance | Browser tests + UX QA | P0/P1 |
| F08 | API integration, frontend CI/build/deploy và System E2E | Real-data UI + release checks | P1 |

## 18. Ops và testing — ai chịu trách nhiệm cuối

| Hạng mục | Owner | Phối hợp |
|---|---|---|
| ML tests + model evaluation | Hùng | Công Anh (CI), Đạt (evidence interpretation) |
| AI/citation tests + quality eval | Đạt | Công Anh (AI API), Hùng (SHAP semantics) |
| Backend/DB/auth tests + CI orchestration | Công Anh | Hùng, Đạt, Quý |
| Frontend component + mock E2E tests | Quý | Công Anh (contracts) |
| System E2E browser workflow | **Quý** | **Công Anh**, Hùng, Đạt |
| Backend deployment + DB migrations + observability | **Công Anh** | **Quý** |
| Frontend build, release verification, browser smoke | **Quý** | **Công Anh** |
| AI failure và model incident demonstration | **Công Anh** | Đạt (LLM), Hùng (ML), Quý (UI) |

---
# PHẦN IV — HƯỚNG DẪN TRIỂN KHAI CHI TIẾT TỪNG ĐẦU VIỆC

## 19. HÙNG — Data & ML Engineer

**Mục tiêu vai trò:** bảo đảm dữ liệu/nhãn đúng tại ngày 27; huấn luyện/đánh giá mô hình có căn cứ; SHAP đúng toán học; bàn giao một inference interface để Backend sử dụng được trên môi trường sạch. **Đã biết:** Hùng có pipeline cơ bản; **cần audit trước khi mở rộng**, không tự train lại nếu artifacts hiện có dùng được.

### H01 — Audit Data Pipeline, cohort, target và temporal leakage [P0]

- **Cách làm:** (1) Liệt kê OULAD tables, khóa join và data manifest; (2) xác định cohort `(id_student, code_module, code_presentation)` còn đăng ký tại cutoff; (3) xây target từ `final_result` nhưng không đưa target vào features; (4) kiểm tra sự kiện `date > 27`, ngày công bố điểm và những trường không xác định được availability; (5) tạo báo cáo số lượng cohort/nhãn sau filtering.
- **Phối hợp:** Công Anh chốt enrollment key khi lưu DB; Đạt xác nhận context chỉ dùng dữ liệu được phép; nhóm thống nhất interpretation của `Withdrawn`.
- **Bàn giao:** `cohort_manifest`, data dictionary, feature cutoff policy, các fixture eligibility/missing data.
- **Kiểm thử/nghiệm thu:** chèn sự kiện ngày 28 không làm đổi feature ngày 27; rút học tại/trước cutoff bị loại; không có duplicate sai khóa; CI báo fail nếu phát hiện future feature/target leakage.

### H02 — Features, baseline/candidate và ML evaluation [P0]

- **Cách làm:** (1) cố định train/validation/test split, lưu seed và split manifest; (2) tổng hợp tương tác LMS, xu hướng tuần 1–4, assessment đã khả dụng, missingness indicators; (3) train Logistic Regression baseline và LightGBM trên cùng protocol; (4) chọn threshold bằng validation; (5) đánh giá at-risk Precision, Recall, F1, PR-AUC, confusion matrix, FPR và alert workload; (6) lưu preprocessing + model + threshold + schema cùng version.
- **Phối hợp:** Công Anh nhận artifact tương thích để inference; Đạt nhận mô tả feature dễ hiểu và các limitations; Quý cần risk score/level để trình bày.
- **Bàn giao:** `train.py`/pipeline script hoặc command tái lập, feature schema, split manifest, metrics/report và versioned artifact.
- **Kiểm thử/nghiệm thu:** baseline và LightGBM có bảng so sánh trên cùng test set; test không bị dùng chọn threshold; có báo cáo false positives/false negatives; nếu mới chỉ có một model thì ghi `PARTIAL`.

### H03 — SHAP Explainability và provenance [P0]

- **Cách làm:** (1) tích hợp SHAP explainer phù hợp với model đã phê duyệt; (2) làm rõ `explained_class=at_risk`, output space (`raw`/`probability`), base value và dấu contribution; (3) tính SHAP per prediction; (4) gắn mỗi contribution với feature value và nguồn tạo feature, ví dụ `studentVle`/window; (5) trả top risk-increasing/decreasing factors; (6) tách rõ SHAP contribution khỏi factual observed evidence.
- **Phối hợp:** Đạt lựa chọn 2–3 tín hiệu có thể diễn giải và trích dẫn; Công Anh gán stable `evidence_id` và lưu source records; Quý nhận mô tả không kỹ thuật.
- **Bàn giao:** SHAP JSON payload, feature glossary, source-provenance mapping, limitations.
- **Kiểm thử/nghiệm thu:** kích thước contributions đúng feature vector; không NaN/Inf; kiểm tra additivity trong đúng output space với tolerance; dấu/lớp đúng; không phát biểu SHAP là nguyên nhân học kém.

### H04 — Chuẩn hóa `MLPredictionOutput` và inference package [P0]

- **Cách làm:** (1) định nghĩa input `FeatureSnapshot`, output `MLPredictionOutput`; (2) thống nhất kiểu score `[0,1]`, threshold, label, model version, cutoff và `shap`; (3) gói `predict_with_explanation(snapshot)` hoặc batch CLI; (4) xử lý feature order/schema mismatch; (5) làm README setup/run; (6) tạo 3 JSON examples: hợp lệ, thiếu data, feature mismatch.
- **Phối hợp:** Công Anh chốt lưu trữ/`prediction_id` và contract API ngoài; Đạt thống nhất SHAP fields và provenance; Quý dùng payload API đã map, không lấy trực tiếp ML output.
- **Bàn giao:** package importable hoặc batch command, schema JSON/Pydantic, dependencies, artifact path/version, examples và error codes.
- **Kiểm thử/nghiệm thu:** người khác có thể chạy trên môi trường sạch mà không mở notebook của Hùng; `risk_score` hợp lệ; mismatch bị từ chối minh bạch; schema tests pass.

### H05 — Viết bộ Automated ML Tests để CI chạy [P0]

- **Cách làm:** (1) tách functions testable; (2) tạo fixture OULAD rất nhỏ, có trường hợp sau cutoff; (3) viết `pytest` cho preprocessing, cutoff, cohort, features, inference, threshold, SHAP, artifact load; (4) gắn marker `slow` cho evaluation/training nặng; (5) khóa dependencies/test command; (6) tạo JUnit report nếu CI cần.
- **Phối hợp:** Công Anh đưa một lệnh do Hùng xác nhận vào workflow; khi CI fail do data/model Hùng tự sửa; Công Anh sửa runner/CI config khi lỗi hạ tầng.
- **Bàn giao:** thư mục tests/fixtures, `requirements-test` hoặc pyproject, lệnh ví dụ `python -m pytest ml/tests -q -m 'not slow'` (điều chỉnh theo repo).
- **Kiểm thử/nghiệm thu:** chạy được từ checkout mới bằng một lệnh, không tải OULAD đầy đủ, không gọi API ngoài, tests fail khi cố ý thêm sự kiện ngày 28.

### H06 — Reproducibility và Model Lifecycle [P1]

- **Cách làm:** lưu dataset fingerprint/checksum, split seed, feature schema, code commit, config train, library versions, artifact checksum và evaluation metrics; mô tả điều kiện promote model; có lệnh tái chạy training và evaluation; lưu so sánh baseline/candidate và tài liệu model limitations.
- **Phối hợp:** Công Anh dùng artifact manifest trong model serving, CI và rollback; Đạt dùng model version trong context; Quý chỉ hiển thị mốc dự báo dễ hiểu, không cần metadata kỹ thuật.
- **Bàn giao:** experiment manifest, `MODEL_CARD.md`, training/evaluation runbook.
- **Kiểm thử/nghiệm thu:** cùng version artifact load được và cho kết quả inference nhất quán trên fixture; pipeline có thể tái lập trong phạm vi tài nguyên công bố.

### H07 — ML Monitoring và Model Incident Test [P1]

- **Cách làm:** định nghĩa các chỉ số missingness, data/schema drift, prediction distribution và theo dõi hiệu năng khi có nhãn; tạo case model artifact bị hỏng/feature mismatch; yêu cầu Backend không công bố score mới nếu infer lỗi; có phương án quay lại artifact phê duyệt.
- **Phối hợp:** Công Anh tích hợp alerts/rollback/logs; Quý hiển thị thông điệp không có dự báo đáng tin cậy; Đạt tránh tạo brief dựa trên score lỗi.
- **Bàn giao:** monitoring spec, health checks, failure fixtures, model rollback instructions.
- **Kiểm thử/nghiệm thu:** thử model lỗi không làm hệ thống bịa score; incident demo có log, xử lý và kết quả khôi phục.

## 20. ĐẠT — LLM & AI Engineer

**Mục tiêu vai trò:** biến prediction + verified evidence thành Advisor Brief/Chat có căn cứ, ngắn gọn, có citation, biết từ chối suy diễn và có fallback. Đạt **không** train model risk, không tự cấp quyền truy cập DB, không quyết định can thiệp.

### A01 — Advisor Context Builder và Evidence Selector [P0]

- **Cách làm:** (1) nhận `StoredPrediction + EvidenceRecord[]` từ Công Anh; (2) đối chiếu enrollment key, cutoff 27, model version; (3) map feature names sang diễn giải theo glossary của Hùng; (4) chọn tối đa 2–3 tín hiệu có SHAP/giá trị quan sát/nguồn rõ; (5) kèm missing-data/limitations; (6) giới hạn dữ liệu cá nhân gửi provider.
- **Phối hợp:** Hùng giải thích semantics SHAP, provenance; Công Anh cung cấp stable `evidence_id` và source refs; Quý cần nhãn tín hiệu dễ hiểu.
- **Bàn giao:** `build_advisor_context()` + context schema + examples có/không đủ bằng chứng.
- **Kiểm thử/nghiệm thu:** context deterministic với fixture; không có evidence của student khác, không có data sau cutoff, không tạo field values nếu source thiếu.

### A02 — Guidelines, Prompt và Structured Output [P0]

- **Cách làm:** (1) lấy Common Advisor Guidelines từ project brief và bộ hướng dẫn đã được cung cấp/duyệt; (2) quy định `system`/developer instructions; (3) thiết kế output schema `summary`, `evidence_claims`, `suggested_actions`, `limitations`, `status`; (4) đặt giới hạn độ dài phù hợp cố vấn; (5) bắt buộc nêu uncertainty khi evidence thiếu; (6) version prompt và viết test schema.
- **Phối hợp:** Công Anh nhận schema để lưu/API; Quý review cách hiển thị; Hùng kiểm tra không suy diễn từ SHAP.
- **Bàn giao:** `prompts/advisor_v1`, `AdvisorBrief` schema, ví dụ output và prompt change log.
- **Kiểm thử/nghiệm thu:** output có cấu trúc, claims chứa ID nguồn, không tự thay score/threshold, không nói chắc chắn sinh viên sẽ Fail.

### A03 — Advisor Brief Generator và Provider Adapter [P0]

- **Cách làm:** (1) viết adapter độc lập provider có timeout/retry hữu hạn; (2) gọi LLM bằng context đã lọc; (3) parse structured output; (4) chuyển sang validator trước khi kết quả được chấp nhận; (5) trả status `validated`/`fallback`/`failed` và prompt/provider metadata; (6) không log secret hoặc context PII không cần thiết.
- **Phối hợp:** Công Anh viết orchestration generate/get endpoints và persistence; Quý hiển thị Brief và trạng thái; Hùng cung cấp một case prediction/evidence thực để thử.
- **Bàn giao:** `generate_advisor_brief(context)` service, adapter, test mock provider, ví dụ case đã đánh giá.
- **Kiểm thử/nghiệm thu:** có thể chạy offline bằng mock provider; khi gọi provider thật thì ghi rõ kết quả live, chi phí và giới hạn; không coi mock response là LLM live.

### A04 — Citation Engine và Grounding Validator [P0]

- **Cách làm:** (1) buộc từng factual claim chứa `evidence_id[]`; (2) kiểm tra ID thuộc context và đúng enrollment/prediction; (3) kiểm tra số liệu/đơn vị đối chiếu source khi có thể; (4) phát hiện claim không được hỗ trợ, kết luận nhân quả, suy đoán tâm lý/động cơ; (5) invalid → retry giới hạn hoặc fallback; (6) chuẩn bị test cases cố ý citation giả, sai student, sai số, citation đúng ID nhưng diễn giải sai.
- **Phối hợp:** Hùng xác minh nghĩa feature/SHAP; Công Anh hỗ trợ Evidence API/permission; Quý làm Evidence Drawer và hiển thị warning.
- **Bàn giao:** `validate_citations()` / `validate_brief()` + test fixture set + validation error codes.
- **Kiểm thử/nghiệm thu:** ID bịa/ngoài quyền bị chặn; claim không có nguồn không được ghi là `validated`; lưu ý validator ngữ nghĩa chỉ giảm hallucination chứ không bảo đảm tuyệt đối.

### A05 — Uncertainty, Fallback và AI Automated Tests [P0]

- **Cách làm:** (1) tạo rule-based summary từ verified data khi LLM timeout/429/503/invalid output; (2) phân biệt `fallback_summary` khỏi `validated_llm_brief`; (3) trường hợp thiếu bằng chứng phải báo giới hạn, không bịa; (4) viết `pytest` cho context/selector/schema/citation/status transitions/fallback; (5) mock provider để test tự động không mất phí; (6) tạo AI failure demo case.
- **Phối hợp:** Công Anh lưu fallback/audit và trả status rõ qua API; Quý hiển thị nội dung dự phòng; Hùng hỗ trợ missing-data example.
- **Bàn giao:** fallback service, AI test suite, provider mock, error status definitions.
- **Kiểm thử/nghiệm thu:** AI lỗi vẫn không làm mất prediction; request không được báo thành công nếu validation fail; test pass trong CI không cần Internet.

### A06 — AI Chat theo ngữ cảnh một sinh viên [P1]

- **Cách làm:** (1) sử dụng lại Context Builder; (2) xử lý câu hỏi về một enrollment/selected student; (3) giới hạn lịch sử hội thoại/memory theo session; (4) sinh answer + citations + limitations; (5) đảm bảo chuyển student thì context không bị lẫn; (6) không cho chat tự thay đổi score, review hoặc gửi thông báo; (7) hỗ trợ response/error nhất quán và có thể nâng cấp streaming sau.
- **Phối hợp:** Công Anh quản lý chat API/auth/session storage; Quý làm Chat UI, source drawer; Hùng xác minh câu trả lời liên quan dữ liệu.
- **Bàn giao:** `answer_chat(question, context, history)` service, `ChatResponse` contract, chat tests.
- **Kiểm thử/nghiệm thu:** câu trả lời data-grounded có citation; không trả thông tin ngoài phạm vi; nếu chưa có live provider thì ghi `MOCK ONLY`.

### A07 — LLM Evaluation & Regression [P1]

- **Cách làm:** (1) thiết kế test set ~30–50 case minh họa/được chọn có chủ đích; (2) đánh giá groundedness, citation correctness, factual consistency, actionability, uncertainty handling, privacy, fallback; (3) tách deterministic tests với semantic evaluation/human review; (4) so sánh prompt versions trên cùng test set; (5) viết báo cáo limitations và mẫu lỗi.
- **Phối hợp:** Hùng xác minh factual evidence, Quý lấy feedback trải nghiệm, Công Anh giúp log metric/cost/error.
- **Bàn giao:** `AI_EVALUATION_REPORT.md`, rubric, fixtures và command kiểm thử hồi quy.
- **Kiểm thử/nghiệm thu:** có kết quả đo được và ví dụ failure; không dùng điểm của khóa luận khác làm kết quả của LearnGuard; không tuyên bố AI hoàn toàn không hallucinate.

## 21. CÔNG ANH — Backend & Ops Engineer / Integration Owner

**Mục tiêu vai trò:** điều phối thực thi ML/LLM, lưu và truy xuất dữ liệu đúng, cung cấp REST API cho UI, quản lý quyền, audit, CI Backend và vận hành. Không tự sửa model/SHAP/prompt trừ khi phối hợp owner.

### B01 — Flask App, Database, Migrations và Seed [P0]

- **Cách làm:** (1) kiểm tra Backend repo hiện có; (2) tạo Flask app/config/health endpoints; (3) chọn DB theo hiện trạng, thiết kế bảng `students/enrollments`, `feature_snapshots`, `predictions`, `evidence`, `advisor_briefs`, `advisor_reviews`, `case_decisions`, `chat_sessions/messages`, `audit_events`; (4) migration có version; (5) seed demo data theo contract, tránh tạo trùng; (6) `.env.example` không có secrets thật.
- **Phối hợp:** Hùng bàn giao enrollment/prediction key; Đạt thống nhất brief/chat fields; Quý nhận dữ liệu mẫu để UI.
- **Bàn giao:** schema/migrations, DB setup, seed script, `GET /health` và `/ready` (nếu cần).
- **Kiểm thử/nghiệm thu:** app start được trên máy sạch; migration lên/xuống có kiểm soát; seed lặp không duplicate; DB constraints thực sự bảo vệ keys.

### B02 — Dashboard, Students, Predictions và Evidence APIs [P0]

- **Cách làm:** (1) chốt API list và OpenAPI contract với Quý; (2) xây endpoints thống kê Dashboard, search/filter/pagination Students, detail theo enrollment, stored prediction, evidence by ID; (3) trả lỗi có format nhất quán; (4) source/evidence phải thuộc đúng scope; (5) không trả raw feature/SHAP không cần thiết cho màn hình mặc định; (6) API trả timestamps/cutoff rõ ràng.
- **Phối hợp:** Hùng đảm bảo data semantics; Đạt cần evidence retrieval; Quý test UI bằng mock từ API examples.
- **Bàn giao:** versioned REST APIs, OpenAPI/spec/examples, error cases.
- **Kiểm thử/nghiệm thu:** API query ra prediction thực đã lưu; 403/404/422 đúng; tổng Dashboard khớp danh sách cùng scope; không hardcode fake stats.

### B03 — ML Integration, Batch Prediction và Provenance [P0]

- **Cách làm:** (1) dùng inference contract của Hùng, không import notebook; (2) kiểm tra snapshot schema/model version; (3) batch inference hoặc import kết quả hợp lệ, lưu `prediction_id`, snapshot key, model version, threshold; (4) cấp stable `evidence_id` gắn source; (5) upsert idempotent theo key đã chốt; (6) kiểm tra sai schema/model unavailable; (7) không tự tính lại score/SHAP.
- **Phối hợp:** Hùng pair test inference và evidence; Đạt nhận dữ liệu verified context; Quý xem một case thực qua API.
- **Bàn giao:** prediction job/CLI, model adapter, DB persistence, failure codes.
- **Kiểm thử/nghiệm thu:** cùng job chạy hai lần không tạo bản ghi sai; score/evidence khớp Hùng xuất; lỗi model không tạo prediction giả.

### B04 — AI Orchestration, Brief & Chat API [P0/P1]

- **Cách làm:** (1) load prediction/evidence đã verify; (2) gọi service của Đạt qua interface; (3) lưu brief và status `validated`/`fallback`/`failed`, prompt version và provenance; (4) tạo generate/get brief endpoints; (5) tạo chat endpoint/session cho P1; (6) enforce permission trước khi gửi context đến AI; (7) giới hạn retry/timeout ở service boundary.
- **Phối hợp:** Đạt sở hữu prompt/validator/fallback; Quý cần structured response/UI statuses; Hùng kiểm tra đúng model context.
- **Bàn giao:** orchestration service, Advisor Brief API, Chat API và contract tests.
- **Kiểm thử/nghiệm thu:** không lưu invalid output như validated; AI lỗi thì prediction vẫn đọc được; chat session không truy cập student ngoài scope.

### B05 — Human Review, Case Decision và Audit [P0]

- **Cách làm:** (1) định nghĩa hai workflow **Brief Review** (`approve/edit/reject`) và **Case Decision** (`intervene/monitor/dismiss`); (2) xây POST/PATCH APIs có actor/version; (3) lưu lịch sử thay vì ghi đè mất dấu vết; (4) phòng lost update/concurrent edit nếu có; (5) ghi audit events cho thay đổi/không có quyền; (6) trả trạng thái mới cho UI.
- **Phối hợp:** Quý thiết kế nút/hộp xác nhận/tải lại; Đạt đảm bảo brief đề xuất không tự động kích hoạt intervention.
- **Bàn giao:** review APIs, DB records, audit events, demo một case duyệt/chỉnh sửa rồi reload.
- **Kiểm thử/nghiệm thu:** review và case decision độc lập; reload giữ lịch sử; actor và timestamp chính xác; không có đường xử lý tự động can thiệp nếu chưa duyệt.

### B06 — Authentication, Authorization và Privacy [P0]

- **Cách làm:** (1) xác định mô hình tài khoản demo/advisor/admin; (2) bảo vệ API bằng session/token phù hợp stack; (3) kiểm tra quyền theo enrollment/student trên mọi endpoint, bao gồm evidence/chat/review; (4) hạn chế dữ liệu gửi LLM và application logs; (5) secrets ở môi trường; (6) nếu auth MVP chưa có, ghi rõ hạn chế và không tuyên bố an toàn production.
- **Phối hợp:** Quý xử lý route/protected UI states; Đạt rà soát context minimization.
- **Bàn giao:** authorization middleware, permission matrix, sample deny cases.
- **Kiểm thử/nghiệm thu:** thử sửa `student_id`/`evidence_id` sang ngoài phạm vi bị từ chối ở Backend; UI ẩn nút không được xem là kiểm soát quyền.

### B07 — Backend/Contract/Integration Automated Tests [P0]

- **Cách làm:** (1) dùng `pytest` và Flask test client; (2) fixtures DB riêng, dữ liệu seed cố định; (3) test API schema/404/403/422, dashboard aggregates, import idempotency, review persistence/audit; (4) test ML & AI adapters bằng mocks; (5) contract tests dùng payload chung; (6) chạy integration thực với DB khi phù hợp; (7) xuất JUnit logs.
- **Phối hợp:** Hùng/Đạt cung cấp module tests và error fixtures; Quý cung cấp frontend expectations.
- **Bàn giao:** Backend test suite và lệnh ví dụ `python -m pytest backend/tests -q`, contract fixtures.
- **Kiểm thử/nghiệm thu:** CI tự chạy, lỗi schema khi đổi contract bị phát hiện; không dùng DB production trong tests.

### B08 — Backend Build, CI/CD, Staging và Migrations [P1]

- **Cách làm:** (1) Dockerfile hoặc lệnh deploy đáng tin cậy; (2) Compose/test env khi cần; (3) GitHub Actions chạy Hùng/Đạt/Backend tests theo commands riêng; (4) thêm static checks và API contract tests; (5) staging migration và health/smoke checks; (6) document rollback app/model/DB migration; (7) quản lý env/secrets.
- **Phối hợp:** Quý thiết lập frontend CI/build và Playwright; Hùng/Đạt bảo đảm test không cần gọi provider/model training nặng.
- **Bàn giao:** Backend CI workflows, staging setup, runbook, CI test reports.
- **Kiểm thử/nghiệm thu:** clean checkout chạy setup được, required checks pass trước merge; deploy staging không phá migration; rollback đã tập thử.

### B09 — Observability, Incident Handling và Recovery [P1]

- **Cách làm:** (1) structured logs có request/job IDs, không lộ thông tin riêng tư; (2) health/readiness, API latency/error rate; (3) metrics for prediction jobs, LLM timeouts/fallback rate, DB errors; (4) tạo incident drill: LLM outage, model schema mismatch, Backend/container unavailable; (5) ghi detection → response → recovery; (6) xác nhận UI hiển thị trạng thái đúng.
- **Phối hợp:** Đạt tạo LLM failure mode; Hùng tạo model failure fixture; Quý chạy browser smoke và recovery verification.
- **Bàn giao:** monitoring dashboard/log examples, incident runbook, demonstration records.
- **Kiểm thử/nghiệm thu:** ít nhất 3 kịch bản môn học có bằng chứng thực thi; không gọi sự cố mô phỏng là production thật.

### B10 — System Integration & Release Coordination [P1]

- **Cách làm:** (1) duy trì integration branch/staging, data seed chuẩn; (2) lập dependency matrix giữa APIs/UI/AI/ML; (3) chạy integrated smoke có DB thật; (4) rà soát security/error/observability; (5) chốt build/version/release notes; (6) tổ chức final demo run-through.
- **Phối hợp:** Quý làm browser E2E; Hùng kiểm định outputs; Đạt xác nhận groundedness/fallback.
- **Bàn giao:** integration report, release checklist, known issues và owner theo dõi.
- **Kiểm thử/nghiệm thu:** bất kỳ người nào trong nhóm theo README có thể khởi động và chạy một user journey; các lỗi P0 được sửa hoặc công khai rõ.

## 22. QUÝ — Frontend & Ops Engineer / Browser E2E Owner

**Mục tiêu vai trò:** xây Advisor Workspace Next.js dễ hiểu với cố vấn, kiểm tra mọi tương tác frontend bằng unit/component/Mock E2E, rồi thực hiện System E2E cùng Công Anh. Quý **không** tính score, không xác thực citation về mặt ML/LLM ở browser.

### F01 — Next.js Foundation, Navigation, Design System [P0]

- **Cách làm:** (1) audit repo Next.js hiện có, không tạo project mới nếu đã có; (2) chốt App Router, TypeScript, styles/component conventions; (3) ba menu chính **Tổng quan, Sinh viên, Trợ lý AI**; (4) tạo layout/header/sidebar, loading/empty/error components; (5) typed API client và mock mode tách riêng; (6) thiết kế responsive/bàn phím từ đầu.
- **Phối hợp:** Công Anh chốt API URLs/auth; Đạt review trình bày cảnh báo tránh suy diễn.
- **Bàn giao:** App shell, component conventions, mock API fixtures và README chạy frontend.
- **Kiểm thử/nghiệm thu:** mọi route điều hướng được, không hiện thông số kỹ thuật thừa, có states và kiểm tra viewport cơ bản.

### F02 — Dashboard & Student List [P0]

- **Cách làm:** (1) Dashboard giữ 3 số chính: tổng sinh viên, cần quan tâm, chưa review; (2) danh sách ưu tiên và link profile; (3) Student List có tìm kiếm, lọc mức rủi ro/học phần/review status, phân trang/sort nếu dataset lớn; (4) hiển thị prediction cutoff rõ; (5) ghép với typed mock và API thực từng endpoint; (6) xử lý 0 results/API failure.
- **Phối hợp:** Công Anh thống nhất aggregation/search semantics; Hùng làm rõ risk level definitions.
- **Bàn giao:** pages `/dashboard`, `/students`, unit/component tests.
- **Kiểm thử/nghiệm thu:** thống kê không hardcode trong real mode; filters làm đúng; bấm một sinh viên đến đúng enrollment; mock responses có cùng schema API.

### F03 — Student Profile, Risk Summary và Evidence Drawer [P0]

- **Cách làm:** (1) profile trình bày thông tin học phần/kỳ mở lớp, risk score/category, cutoff; (2) biểu đồ hoạt động đơn giản có thời gian; (3) tối đa 2–3 tín hiệu nổi bật và trạng thái thiếu/không chắc chắn; (4) source/citation link mở Evidence Drawer (giá trị, nguồn, khoảng ngày, notes); (5) hiển thị lỗi bằng chứng không tồn tại/403; (6) tránh hiển thị raw SHAP output như xác suất/độ chắc chắn khoa học.
- **Phối hợp:** Hùng xác minh SHAP semantics, Đạt xác nhận citation format, Công Anh cấp Evidence API.
- **Bàn giao:** `/students/[id]`, reusable EvidenceDrawer/CitationLink, UI tests.
- **Kiểm thử/nghiệm thu:** mỗi citation mở đúng evidence; không trộn students; loading/empty/error; giao diện vẫn hiểu được nếu thiếu 1 feature.

### F04 — Advisor Review và Case Decision UI [P0]

- **Cách làm:** (1) hiển thị brief ba phần summary/evidence/action; (2) riêng Approve/Edit/Reject brief (có editor/confirmation); (3) riêng Intervene/Monitor/Dismiss; (4) gửi mutation qua Backend API; (5) cập nhật UI khi server xác nhận; (6) xử lý conflict/persistence error và reload state; (7) bảo đảm không có auto intervention chỉ vì brief approved.
- **Phối hợp:** Công Anh chốt status lifecycle, API và audit; Đạt chốt schema brief/limitations.
- **Bàn giao:** BriefReviewEditor, CaseDecisionControls, mutation tests và screen flow.
- **Kiểm thử/nghiệm thu:** khi API lưu thất bại không hiện success; reload giữ trạng thái từ DB; hai workflow không bị lẫn.

### F05 — AI Chat UI và Citation Interaction [P1]

- **Cách làm:** (1) thiết kế chat theo một student/enrollment trước; (2) hỗ trợ user/assistant messages, input, submit, suggested questions; (3) hiển thị citations/click to evidence; (4) loading, timeout, 429/503, invalid brief/chat status, fallback; (5) chuyển sinh viên thì chat context không bị lẫn; (6) không nhúng LLM API key ở frontend; (7) streaming chỉ là nâng cấp.
- **Phối hợp:** Đạt chốt answer/citations/limitations; Công Anh chat endpoints/auth/session; Hùng hỗ trợ mẫu facts.
- **Bàn giao:** AI Chat page/panel, citation support, mock tests và real API integration khi sẵn sàng.
- **Kiểm thử/nghiệm thu:** lời khẳng định dữ liệu có citation link, trạng thái AI unavailable rõ; thay student không rò dữ liệu chat cũ; mock UI không được gọi là live AI.

### F06 — Frontend Unit/Component Testing Harness [P0]

- **Cách làm:** (1) audit test tooling; (2) bổ sung tối thiểu Vitest + React Testing Library + jsdom, typed mock fixtures; (3) cấu hình `test:unit`; (4) viết test Dashboard summary, StudentTable filtering, Profile values, EvidenceDrawer, Chat state, Review errors; (5) test keyboard/focus cơ bản; (6) khóa dependencies trong lockfile, lệnh `npm ci` từ clean checkout.
- **Phối hợp:** Công Anh cung cấp stable contracts/mock API responses; Đạt cung cấp fallback/citation error states.
- **Bàn giao:** `tests/unit` hoặc cấu trúc hiện có, fixture typed, lệnh `npm run test:unit` và report.
- **Kiểm thử/nghiệm thu:** test pass không cần Backend thật; logic P0 được test; không khẳng định pass nếu chỉ có config mà chưa chạy.

### F07 — Playwright Mock E2E, Accessibility, Responsive và Performance [P0/P1]

- **Cách làm:** (1) thiết lập Playwright Chromium + `test:e2e:mock`; (2) mock API ở đúng layer (client requests hoặc server-side route handlers); (3) test Dashboard → Profile → Citation → Review; (4) mô phỏng 404/403/503/timeout/empty; (5) kiểm tra desktop/tablet/mobile, keyboard/focus, accessible labels, contrast; (6) đo bundle/load/rendering, tránh over-optimization; (7) tạo screenshots/test reports.
- **Phối hợp:** Công Anh review API semantics; Đạt xác định AI failure states; Frontend CI do Quý sở hữu.
- **Bàn giao:** Playwright suite, mock server/fixtures, UX QA findings, CI artifacts.
- **Kiểm thử/nghiệm thu:** critical Mock E2E pass trên máy sạch; ghi rõ chỉ kiểm tra browser UI trong mock mode, chưa phải System E2E.

### F08 — Real API Integration, Frontend CI, System E2E và Release [P1]

- **Cách làm:** (1) chuyển từng page sang API thật bằng feature config rõ; (2) kiểm tra contract compatibility, auth redirects, server errors; (3) GitHub Actions chạy lint/typecheck/build/unit/mock E2E; (4) cùng Công Anh chuẩn bị staging URL hoặc Compose; (5) Playwright System E2E chạy login → Dashboard → Profile → Evidence → Brief Review → DB persisted; (6) validate LLM unavailable UI/incident; (7) chuẩn bị manual demo smoke/runbook.
- **Phối hợp:** Công Anh phụ trách Backend/DB/deploy, Đạt AI live/fallback, Hùng prediction/evidence thực.
- **Bàn giao:** Frontend CI workflow, staging frontend, System E2E suite/report và release notes.
- **Kiểm thử/nghiệm thu:** user journey qua Browser/Flask/DB thực pass; mock tests pass riêng; không dùng dữ liệu hardcode trong màn hình demo tích hợp.

---
# PHẦN V — LỘ TRÌNH VÀ QUẢN LÝ PHỤ THUỘC

## 23. Thứ tự triển khai đúng theo dependency

```mermaid
flowchart TD
    A["Audit hiện trạng + chốt contract"] --> B["Hùng: ML inference + SHAP có test"]
    A --> C["Công Anh: Flask/DB/API skeleton"]
    A --> D["Quý: Next.js + typed mocks + unit tests"]
    A --> E["Đạt: Context + brief bằng mock evidence"]
    B --> F["ML ↔ Backend integration"]
    C --> F
    F --> G["Backend prediction/evidence API thật"]
    G --> H["Đạt: validated brief / fallback"]
    G --> I["Quý: Profile/Evidence API thật"]
    H --> J["Brief API + Review persistence"]
    I --> K["Browser System E2E"]
    J --> K
    K --> L["Observability / incident / release"]
```

**Được làm song song:** khi schema đã thống nhất, Quý có thể làm UI bằng mock; Đạt có thể test Context/Brief với verified fixture; Công Anh tạo DB/API contract; Hùng hoàn thiện ML/SHAP. **Không được gắn `INTEGRATED` cho các chức năng cho đến khi các luồng thật đã được kiểm thử.**

## 24. Checkpoint gần nhất: 48 giờ đầu (tham chiếu kế hoạch 48 giờ riêng)

Mốc 48 giờ **không thay thế kế hoạch toàn dự án**. Nó là vertical slice đầu tiên để giảm rủi ro tích hợp.

| Thời điểm | Kết quả tối thiểu phải nỗ lực bàn giao |
|---|---|
| **Ngày 1 — đầu buổi** | Audit repo thực tế; Hùng/Công Anh/Đạt thống nhất Prediction/SHAP/Evidence schemas; Quý có typed mock; mỗi module có lệnh test tối thiểu |
| **Ngày 1 — cuối buổi** | Ít nhất một prediction OULAD hợp lệ + SHAP từ Hùng được lưu/đọc qua Backend; Next.js có Dashboard/Profile hiển thị data API hoặc trạng thái blocker minh bạch; CI/component tests chạy được |
| **Ngày 2 — đầu buổi** | Đạt tạo brief từ evidence hợp lệ + citation/validator/fallback; Công Anh tích hợp Brief API; Quý làm Review UI/Evidence Drawer, mock E2E |
| **Ngày 2 — cuối buổi** | Demo Prediction → Evidence → Brief → Human Review → Audit; ML/AI/Backend/Frontend tests pass theo phạm vi đã triển khai; một integrated smoke, AI outage demonstration và log lỗi; ghi rõ phần chưa đạt |

**Nguyên tắc khi 48 giờ không đủ:** không làm giả output ML/LLM thành kết quả thật; ưu tiên prediction/evidence/review có kiểm thử và demo tách bạch mock với live. Các phần có thể hoãn gồm chat nhiều lượt, streaming, tính năng biểu đồ nâng cao và pipeline retrain tự động.

## 25. Roadmap toàn dự án theo các chặng (phù hợp tiến độ môn 10 tuần)

`Group-projects.pdf` gợi ý chu kỳ 10 tuần của môn học. Vì đã có thiết kế và pipeline ML cơ bản, nhóm nên quản lý theo **các chặng tiếp theo**, không áp lại lịch từ đầu hoặc khẳng định đã hoàn tất những tuần không có evidence.

| Chặng | Công việc có thể đạt | Cổng nghiệm thu |
|---|---|---|
| **S0 — Audit + 48h checkpoint** | Đối chiếu code với tài liệu; contract freeze tạm; vertical slice; test harness | Có evidence README/test/PR, xác định rõ mock và thật |
| **S1 — ML/Backend Foundation** | Cutoff, label, baseline/LightGBM/SHAP; DB/API; real prediction | Feature leakage tests + ML/Backend integration pass |
| **S2 — AI Advisor + Human Review** | Prompt/Context/Citation/Brief/Chat tối thiểu; review/audit | AI tests + citation checks + review persistence pass |
| **S3 — System Quality & MLOps** | CI, E2E, auth, monitoring, drift/error/rollback demo, deployment | Critical E2E + security/failure tests pass; repeatable setup |
| **S4 — Final Evaluation & Documentation** | Báo cáo ML/LLM/system, fairness, trade-offs, demo và engineering review | Báo cáo có số liệu thật, limitations rõ, đủ 3 demo của môn |

**Đề xuất nhịp quản lý:** mỗi chặng có một đầu ra tích hợp, không chỉ merge các nhánh độc lập. Độ dài chặng điều chỉnh theo lịch học và hiện trạng repository thực tế.

## 26. Dependency matrix quan trọng nhất

| Hạng mục bị phụ thuộc | Cần nhận trước | Owner cung cấp → Người dùng |
|---|---|---|
| Context Builder | Prediction/Evidence schema, feature glossary | Hùng/Công Anh → Đạt |
| Dashboard/Profile thật | Students/Prediction/Evidence API + seed DB | Công Anh (+ Hùng) → Quý |
| AI Brief API thật | Brief/Validator interface + status mapping | Đạt → Công Anh |
| Citation Drawer thật | Stable evidence_id, source payload và quyền | Công Anh/Đạt → Quý |
| Model serving | Artifact, feature order/schema, threshold | Hùng → Công Anh |
| Browser System E2E | Staging Backend, DB seed, review endpoints, API contracts | Công Anh → Quý |
| AI quality report | Verified fixtures, groundedness rubric | Hùng/Công Anh → Đạt |
| Release/recovery demo | Logs, health checks, test fixtures, runbook | Công Anh + Quý; Hùng/Đạt hỗ trợ |

**Blocker policy:** nếu một contract thiếu, người dùng contract phát triển với fixture và lập issue yêu cầu cụ thể (`field`, `type`, `example`, `expected date`); không tự suy đoán schema rồi để đến lúc tích hợp mới sửa.

---

# PHẦN VI — KIỂM THỬ TỰ ĐỘNG, CI/CD VÀ DEMO TOÀN HỆ THỐNG

## 27. Testing pyramid và phân công

```mermaid
flowchart TB
    U["Component/Unit Tests — từng owner"] --> I["Contract + Integration Tests — Công Anh chủ trì"]
    I --> E["Mock E2E — Quý"]
    E --> S["System E2E với Backend/DB thực — Công Anh + Quý"]
    S --> R["Failure/Recovery + Release Checks — cả nhóm"]
```

| Test suite | Owner | Test tối thiểu |
|---|---|---|
| **ML tests** | Hùng | Cutoff, cohort eligibility, features, score range, threshold, artifact load, SHAP additivity/provenance |
| **AI tests** | Đạt | Context isolation, brief schema, citation membership/facts, no score mutation, fallback, prompt injection cases |
| **Backend tests** | Công Anh | API contracts, DB CRUD/migrations, auth denial, idempotency, review persistence, audit, ML/AI adapters |
| **Frontend tests** | Quý | Components, filtering, profile values, citation click, review error states, chat state, responsive/a11y |
| **Contract tests** | Công Anh | ML output → stored prediction, Evidence → AI context, Brief → API/Frontend; schema breaking changes |
| **Mock browser E2E** | Quý | Dashboard → Profile → Evidence → Review trên mocked API; API 503/404/empty |
| **System E2E** | Quý + Công Anh | Frontend → Flask → DB → real stored prediction → validated brief → review persisted |
| **Failure/recovery tests** | Công Anh + Quý, chuyên môn hỗ trợ | LLM outage; incompatible model; Backend/container failure + recovery |

**Không train lại LightGBM trên toàn bộ dữ liệu hoặc gọi LLM trả phí trong mọi PR.** Fast CI dùng fixtures, mocked provider, model artifact nhỏ; ML evaluation/LLM quality jobs chạy riêng khi model/prompt thay đổi hoặc trước release.

## 28. Các test quan trọng theo dữ liệu và workflow

| ID | Trigger | Kết quả mong đợi |
|---|---|---|
| ML-T01 | Thêm sự kiện ngày 28 vào input | Feature snapshot cutoff 27 không đổi hoặc input bị chặn |
| ML-T02 | Sinh viên rút học ngày ≤ 27 | Không nằm trong eligible prediction cohort |
| ML-T03 | Mất feature/trật tự feature | Model adapter từ chối với lỗi schema rõ |
| SHAP-T01 | Giải thích prediction mẫu | Số SHAP values khớp features, finite, đúng output space/class |
| AI-T01 | LLM trả citation bịa | Brief không được status `validated` |
| AI-T02 | LLM trả số liệu khác record | Validator phát hiện sai lệch hoặc gắn cần human review |
| AI-T03 | Provider timeout/503 | Fallback rõ trạng thái, không mất prediction |
| BE-T01 | Import prediction cùng key hai lần | Không nhân đôi bản ghi hoặc audit sai |
| BE-T02 | Cố vấn yêu cầu evidence sinh viên ngoài quyền | Backend trả 403, không trả payload |
| BE-T03 | Approve rồi Edit Brief | Lưu version/review history, không tự tạo Case Decision |
| FE-T01 | Mock citation click | Evidence Drawer mở đúng `evidence_id` |
| FE-T02 | Review API trả lỗi | UI không báo thành công và không tạo trạng thái giả |
| SYS-T01 | Trình duyệt duyệt một brief thật | DB ghi review, reload trạng thái vẫn đúng |
| OPS-T01 | Tắt API demo rồi khôi phục | Health báo lỗi, UI thể hiện lỗi, hệ thống phục hồi và smoke pass |

## 29. Lệnh chạy kiểm thử và quality gates

**Tên script là hợp đồng nhóm đề xuất, cần đồng bộ với repo hiện có trước khi chốt.**

```bash
# Hùng — ML fast tests
python -m pytest ml/tests -q -m "not slow"

# Đạt — AI fast tests
python -m pytest ai/tests -q

# Công Anh — Backend + contract tests
python -m pytest backend/tests -q

# Quý — Frontend component, mock browser E2E
npm ci --prefix frontend
npm --prefix frontend run lint
npm --prefix frontend run test:unit
npm --prefix frontend run test:e2e:mock
npm --prefix frontend run build
```

| Cổng kiểm soát | Chính sách đề xuất |
|---|---|
| **Mỗi PR** | Lint/typecheck + component tests của module được đổi + contract tests bị ảnh hưởng; phải pass mới merge |
| **PR liên quan API/Review/ML contract** | Có integration tests, fixtures và người dùng contract review |
| **Staging / trước release** | Critical browser System E2E + health + auth smoke + schema/data migration verification |
| **Thay model/prompt** | Chạy evaluation/regression suite tương ứng, lưu report và quyết định promote |
| **Final demo** | Normal case, AI failure/uncertainty, production incident/recovery; mô tả rõ môi trường demo/mô phỏng |

CI phải hiển thị được kết quả từng suite và lưu test artifacts (JUnit/Playwright report/log/screenshot khi phù hợp). **Coverage cao không thay thế được test đúng nghiệp vụ:** cutoff/citation/authorization/review persistence phải có test âm tính cụ thể.

## 30. System E2E — kịch bản chuẩn

**Case S-E2E-01: Normal (đầu vào OULAD đã chuẩn hóa)**

1. Công Anh khởi động Backend/DB seed với ít nhất một `StoredPrediction` từ model artifact đã xác minh; `model_version` và cutoff 27 tồn tại.
2. Quý mở Next.js, đăng nhập tài khoản demo được phép (nếu auth đã triển khai) và thấy Dashboard/Students đúng số liệu.
3. Chọn một enrollment, mở Profile, thấy score và 1–3 evidence; click citation resolve đúng source.
4. Đạt tạo Advisor Brief `validated` có citation qua API; Quý hiển thị cả hạn chế/uncertainty.
5. Quý thao tác Approve hoặc Edit/Reject; Công Anh lưu record và audit; reload vẫn đúng.
6. Test kiểm tra **không có case decision tự động** chỉ vì review brief.

**Case S-E2E-02: AI failure/uncertainty**

1. Giả lập LLM timeout hoặc trả citation không tồn tại.
2. Đạt validator/fallback trả status chính xác; Công Anh ghi log/audit.
3. Quý hiển thị fallback summary hoặc “AI chưa khả dụng”; prediction gốc vẫn đọc được.
4. Assert không có `validated_llm_brief` giả, không có can thiệp tự động.

**Case S-E2E-03: Production incident simulation**

1. Công Anh cố ý dừng container Backend hoặc đưa artifact model không tương thích lên staging thử nghiệm có kiểm soát.
2. Health/monitoring phát hiện lỗi; Quý kiểm tra UI thông báo rõ.
3. Công Anh rollback/restart; Hùng xác nhận model artifact hợp lệ (nếu lỗi ML); Quý chạy smoke test lại.
4. Ghi lại thời điểm phát hiện, triệu chứng, cách khôi phục và giới hạn của mô phỏng.

## 31. Ma trận bằng chứng cuối mỗi chặng

| Loại bằng chứng | Ai cung cấp | Định dạng/điểm kiểm tra |
|---|---|---|
| Kết quả ML & đánh giá | Hùng | Metrics, split manifest, feature/threshold/model version, SHAP examples |
| Báo cáo AI & citation | Đạt | Test cases, quality rubric, validated/fallback examples, provider status |
| API/DB/logs | Công Anh | OpenAPI, migration, sample responses, pytest reports, audit snapshots |
| UI/UX/E2E | Quý | URL/recording/screenshots, Playwright reports, component tests, accessibility findings |
| CI & Release | Công Anh + Quý | CI run logs, build artifact, environment config template, smoke/rollback steps |

**Không có evidence → `NOT VERIFIED`, không mặc định `DONE`.**

---

# PHẦN VII — QUẢN LÝ RỦI RO, CHECKLIST BÀN GIAO VÀ PHỤ LỤC

## 32. Rủi ro quan trọng và cách kiểm soát

| Rủi ro | Ảnh hưởng | Biện pháp chính / owner |
|---|---|---|
| Temporal leakage hoặc sai nhãn | ML benchmark không đáng tin | Hùng: timestamp-aware features, cutoff/cohort tests, validation protocol |
| SHAP diễn giải sai output space | Cố vấn hiểu sai “nguyên nhân” | Hùng + Đạt: class/output space metadata; glossary; claim review |
| Schema chênh giữa các module | Tích hợp mất thời gian, citation sai | Công Anh: contract repo, fixtures, versioning; cả nhóm review |
| Citation có ID đúng nhưng diễn giải sai | AI phát biểu không có căn cứ | Đạt: semantic validation + manual evaluation; Quý hiển thị nguồn |
| LLM không khả dụng | Mất Advisor Brief/Chat | Đạt + Công Anh: fallback, timeout, retry giới hạn; Quý error UI |
| Xem sai dữ liệu sinh viên | Vi phạm quyền riêng tư | Công Anh: per-resource auth; Quý: không lẫn context; security tests |
| Review bị mất sau reload | Không thể truy vết quyết định | Công Anh + Quý: DB persistence, audit, System E2E |
| Model/Deployment không tái lập | Không demo/review được | Hùng artifact manifest; Công Anh/Quý CI, README, staging |
| Một người bị quá tải (Backend/Ops) | Block toàn nhóm | Công Anh chỉ phụ trách orchestration/DB/API; Hùng/Đạt tự test module; Quý sở hữu frontend CI/E2E |

### 32.1. Rủi ro số một: temporal leakage

- **Prevention:** Hùng xác định thời điểm *khả dụng* của từng feature, lọc tới ngày 27, loại target và future assessments, ghi provenance.
- **Detection:** automated tests với future-dated fixtures và audit feature schema; cross-check split/evaluation.
- **Response:** chặn pipeline/model promotion, đánh dấu các kết quả liên quan là không hợp lệ; thông báo Công Anh/Đạt.
- **Recovery:** sửa pipeline, tính lại snapshots và evaluation, tạo artifact version mới; Công Anh cập nhật prediction có provenance, Quý chỉ hiển thị kết quả hợp lệ.
- **Owner:** Hùng; người kiểm tra tích hợp: Công Anh.

## 33. Những quyết định vẫn phải được nhóm xác nhận (Decision Log)

| Quyết định | Gợi ý | Người chốt / thời điểm cần |
|---|---|---|
| Database thực tế | Giữ stack đang dùng; PostgreSQL nếu đã có, SQLite cho demo nhỏ có kiểm thử | Công Anh, trước B01 migration |
| API base path/version | `/api/v1` nhất quán với mocks | Công Anh + Quý, trước B02 |
| Risk level definitions | Không suy ra high/medium/low nếu chưa định nghĩa thresholds | Hùng + Công Anh, trước API output |
| Prediction/evidence IDs | Stable IDs và uniqueness theo enrollment/cutoff/model/data snapshot | Công Anh + Hùng, trước B03 |
| SHAP output space/class | `raw`/`probability` và class at-risk rõ, thống nhất explainer | Hùng + Đạt, trước A01/A04 |
| LLM provider, budget, context retention | Provider adapter với giới hạn chi phí/timeout/privacy | Đạt + Công Anh, trước A03 live |
| Advisor authentication | Demo role tối thiểu và phạm vi truy cập; không mạo nhận production ready | Công Anh + Quý, trước System E2E |
| Release target | Local Compose/staging host hiện có, không tự chọn platform mới khi chưa cần | Công Anh + Quý, trước S3 |

## 34. Checklist nghiệm thu tổng thể trước final demo

- [ ] Nguồn dữ liệu OULAD và data manifest được lưu; cohort day 27/target đúng, leakage tests pass.
- [ ] Logistic Regression baseline và LightGBM candidate được đánh giá cùng split; có threshold/workload report.
- [ ] SHAP values đúng class/output space, có feature values và nguồn; ML output contract ổn định.
- [ ] Backend import/chạy prediction thật, DB lưu version/cutoff/evidence; API expose đúng phạm vi quyền.
- [ ] Advisor Brief thực từ LLM được validate, có citation trỏ đúng source; fallback hoạt động khi lỗi.
- [ ] Human Review Approve/Edit/Reject và Case Decision tách biệt, được persist/audit đúng.
- [ ] Next.js Dashboard/Students/Profile/Evidence Drawer dễ dùng, số liệu không hardcode trong real mode.
- [ ] AI Chat tối thiểu theo một student có kiểm soát ngữ cảnh; nếu chưa có thì ghi rõ scope bị hoãn.
- [ ] Các suite ML/AI/Backend/Frontend độc lập pass; contract/integration và System E2E pass.
- [ ] CI tự động chạy trên PR; môi trường demo có hướng dẫn setup, secrets an toàn và health checks.
- [ ] Demo 3 case: normal, AI failure/uncertainty, production incident/recovery (mô phỏng có nhãn).
- [ ] Báo cáo system quality, model quality, limitations, privacy/fairness/trade-offs có kết quả thật.
- [ ] README, architecture mới có Next.js, API contracts, test reports và ownership/PR links được cập nhật.

## 35. Cấu trúc tài liệu và repository gợi ý

> Không bắt buộc tái cấu trúc repository hiện tại nếu đã có cấu trúc tốt; ưu tiên thêm tài liệu/hợp đồng vào vị trí dễ dùng chung.

```text
learnguard/
├── docs/
│   ├── PROJECT_HANDBOOK.md
│   ├── TEAM_WORKFLOW.md
│   ├── DECISIONS.md
│   ├── MODEL_CARD.md
│   └── reports/
├── contracts/
│   ├── ml_prediction_output.schema.json
│   ├── stored_prediction.schema.json
│   ├── evidence.schema.json
│   ├── advisor_brief.schema.json
│   └── examples/
├── ml/                    # Hùng: src, tests, artifacts references
├── ai/                    # Đạt: context, prompts, validator, tests
├── backend/               # Công Anh: Flask, migrations, API, tests
├── frontend/              # Quý: Next.js, components, tests, Playwright
├── .github/workflows/      # Công Anh + Quý: CI tests/build
└── README.md               # Cách chạy, test, demo, cấu hình và giới hạn
```

## 36. Template giao một GitHub Issue

```text
Title: [H03][P0] SHAP feature contributions & provenance
Owner: Hùng
Collaborators: Đạt (meaning/citations), Công Anh (storage/API)
Input: model artifact, feature schema, approved cutoff day 27
Steps: implement explainer, class/output-space metadata, provenance mapping
Deliverable: SHAP JSON + glossary + test fixtures
Acceptance: contributions finite and aligned with model; source refs resolvable
Tests: pytest ml/tests/test_shap.py (adjust to repo)
Blocked by: H02 artifact/version
Evidence: PR link, test log, sample JSON, commit SHA
Status: TODO / IN PROGRESS / IN REVIEW / COMPONENT TESTED / INTEGRATED / DONE
```

## 37. Template Pull Request và bàn giao

```text
Task: [ID] ...
Changed modules/files: ...
Contract changes: none / schema version + migration notes
How to run: ...
Tests actually run: ...  PASS/FAIL/SKIPPED (reason)
Screenshots / JSON examples / logs: ...
Mock or real: ...
Known limitations: ...
Collaborator/reviewer confirmed: ...
Next integration step: ...
```

## 38. Tài liệu cần cập nhật liên tục và trách nhiệm

| Tài liệu | Owner cập nhật | Thời điểm |
|---|---|---|
| Project Handbook (tài liệu này) | Cả nhóm; Công Anh giữ bản chung | Sau mỗi mốc thay đổi về scope/ownership |
| Contracts/JSON examples | Owner tạo contract + Công Anh review | Cùng PR có thay đổi schema |
| Model Card / ML Evaluation | Hùng | Khi thay features/model/threshold |
| AI Prompt/Quality Report | Đạt | Khi thay prompt/provider/evidence selector |
| API/OpenAPI/DB migrations | Công Anh | Cùng PR thay API hoặc bảng |
| UX/UI/E2E Test Report | Quý | Mỗi chặng/release và khi UI workflow thay |
| CI/Deployment/Incident Runbook | Công Anh + Quý | Mỗi khi pipeline/staging/recovery thay |
| Demo checklist và Known Issues | Công Anh + Quý, cả nhóm xác nhận | Trước và sau buổi demo |

---

## Kết luận và hành động bắt đầu ngay

**Hùng:** audit pipeline hiện tại và chốt `MLPredictionOutput + SHAP`, tạo test cutoff, score và SHAP có thể chạy trên CI.
**Đạt:** xây Context/Evidence/Advisor Brief/Citation từ schema chung, có validator, fallback và AI tests; không đợi chat nâng cao.
**Công Anh:** chốt `StoredPrediction/Evidence API`, dựng DB/Orchestrator, tích hợp real prediction và AI, lưu review/audit; phụ trách Backend CI và release coordination.
**Quý:** hoàn thiện Next.js Advisor Workspace theo luồng cố vấn, component tests và Mock E2E ngay; khi Backend sẵn sàng kiểm tra System E2E cùng Công Anh.

**Thước đo thành công toàn dự án:** không chỉ trình diễn model và giao diện, mà chứng minh được LearnGuard đưa ra cảnh báo **đúng thời điểm**, có **bằng chứng kiểm tra được**, có **con người quyết định**, có **kiểm thử tự động ở cả module lẫn hệ thống**, và **vận hành/khôi phục được khi gặp lỗi**.

*Tài liệu được tổng hợp từ các nguồn chỉ định và thông tin nhóm cung cấp. Kết luận về tình trạng triển khai cần được cập nhật bằng kiểm tra repository, CI runs và kết quả demo thực tế.*
