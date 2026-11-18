# LEARNGUARD

## SYSTEM ARCHITECTURE & TECHNICAL DESIGN

### Student Success Early-Warning Assistant

> [!NOTE]
> **MỤC ĐÍCH**: Bản thiết kế thống nhất theo CHỦ ĐỀ 4.docx và sơ đồ architecture (draw.io); cập nhật từ bản Technical Design ban đầu.

| **Thông tin** | **Giá trị** |
| --- | --- |
| Phiên bản | 2.0 — Aligned Design Draft |
| Ngày biên soạn | 23/10/2026 |
| Tình trạng | Đề xuất kỹ thuật đã đồng bộ; chưa phải báo cáo triển khai hay kết quả kiểm chứng |
| Phạm vi | Prototype / MVP cho Nhóm 3 và Nhóm 12 |
| Nguồn ưu tiên | CHỦ ĐỀ 4.docx → architecture → Technical Design bản trước |

*Tài liệu dành cho: giảng viên hướng dẫn, nhóm ML/Data, backend/frontend và thành viên phụ trách đánh giá.*

# Hướng dẫn đọc và căn cứ thiết kế

Các nhãn sử dụng trong tài liệu phân biệt điều gì đến từ yêu cầu gốc, điều gì xuất phát từ sơ đồ kiến trúc và điều gì là đề xuất cụ thể để triển khai.

| **Nhãn** | **Ý nghĩa / nguồn quyết định** |
| --- | --- |
| [REQUIRED] | Yêu cầu được xác định trong CHỦ ĐỀ 4.docx; không tự ý thay đổi. |
| [ARCH] | Thành phần/luồng được thể hiện trong file architecture. |
| [DESIGN] | Chi tiết hóa dựa trên Technical Design gốc hoặc lựa chọn triển khai khuyến nghị; cần xác nhận khi bắt đầu coding. |
| [TBD] | Chưa được nguồn gốc chốt; cần quyết định và ghi log thay đổi. |

## Mục lục

- [1. Executive Summary & Product Boundaries](#1-executive-summary-product-boundaries)
- [2. Functional & Quality Requirements](#2-functional-quality-requirements)
- [3. Architecture Style & Four-Layer Overview](#3-architecture-style-four-layer-overview)
- [4. OULAD Data Contract, Cutoff & Cohort](#4-oulad-data-contract-cutoff-cohort)
- [5. ML Pipeline, Evaluation & Explainability](#5-ml-pipeline-evaluation-explainability)
- [6. Core Orchestration & System Workflows](#6-core-orchestration-system-workflows)
- [7. LLM Advisor Brief, Grounding & Fallback](#7-llm-advisor-brief-grounding-fallback)
- [8. Streamlit Dashboard & Human-in-the-Loop](#8-streamlit-dashboard-human-in-the-loop)
- [9. System DB, Data Model & Provenance](#9-system-db-data-model-provenance)
- [10. REST API Contracts & Error Handling](#10-rest-api-contracts-error-handling)
- [11. MLOps Lifecycle, Deployment & Monitoring](#11-mlops-lifecycle-deployment-monitoring)
- [12. Security, Privacy, Fairness & Responsible Use](#12-security-privacy-fairness-responsible-use)
- [13. Test Strategy & Failure Scenarios](#13-test-strategy-failure-scenarios)
- [14. Performance, Trade-offs & Operating Limits](#14-performance-trade-offs-operating-limits)
- [15. MVP Roadmap & Deliverables](#15-mvp-roadmap-deliverables)
- [16. Decisions to Confirm & Acceptance Checklist](#16-decisions-to-confirm-acceptance-checklist)
- [Appendix A. Data and API Examples](#appendix-a-data-and-api-examples)
- [Appendix B. Traceability & Source References](#appendix-b-traceability-source-references)

## Những khác biệt đã được chuẩn hóa

| **Điểm lệch ở bản cũ** | **Quy định cho bản 2.0** |
| --- | --- |
| Ví dụ cutoff tuần 6 hoặc chưa chốt | Cố định prediction tại cuối tuần 4: ngày 0–27 [REQUIRED]. |
| React/TypeScript làm UI chính | Streamlit Dashboard theo file architecture [ARCH]. |
| Baseline có thể chỉ là rule-based | Logistic Regression tự huấn luyện; so sánh LightGBM theo cùng protocol [REQUIRED + ARCH]. |
| SHAP coi là tùy chọn | SHAP Engine cho đường suy luận LightGBM trong sơ đồ [ARCH]. |
| LLM failure chỉ báo unavailable | Giữ Rule-based Template fallback và gắn nhãn rõ [ARCH]; không đánh tráo kết quả LLM. |
| Review quyết định hồ sơ chưa có duyệt brief đầy đủ | Tách review brief (approve/edit/reject) khỏi disposition hồ sơ (intervene/monitor/dismiss). |

# 1. Executive Summary & Product Boundaries

## 1.1. Product purpose

[REQUIRED] LearnGuard là hệ thống AI-assisted Student Early-Warning hỗ trợ giảng viên/cố vấn ưu tiên xem xét sinh viên có nguy cơ không hoàn thành thành công học phần. Hệ thống dự đoán bằng non-generative ML, trình bày evidence và dùng LLM để tạo Advisor Brief; con người vẫn là chủ thể quyết định hỗ trợ.

Đơn vị dự báo là một student–module–presentation. Bài toán chính được thực hiện vào cuối tuần thứ 4, sử dụng tối đa các dữ liệu đã khả dụng trong 28 ngày đầu (ngày 0–27); kết quả Fail/Withdrawn là proxy outcome chứ không phải kết luận về nguyên nhân hay phẩm chất cá nhân.

## 1.2. In scope / out of scope

| **Trong phạm vi MVP [REQUIRED]** | **Ngoài phạm vi MVP [REQUIRED]** |
| --- | --- |
| Nạp OULAD, cắt dữ liệu theo thời điểm, tạo feature hợp lệ. | Tự quyết định học vụ, kỷ luật, điểm hoặc bắt buộc can thiệp. |
| Huấn luyện ≥1 ML baseline và đánh giá ≥1 ML khác. | Tự gửi cảnh báo/nhận xét tới sinh viên khi chưa có phê duyệt. |
| Dashboard, SHAP/evidence, grounded Advisor Brief. | Suy đoán tâm lý, động cơ, năng lực hoặc vấn đề cá nhân. |
| Cố vấn review, chỉnh sửa, quyết định, theo dõi và audit. | Bắt buộc tích hợp LMS thật hoặc chứng minh giảm dropout ngoài thực địa. |
| Kiểm thử temporal correctness, model, LLM, security, reliability. | Sử dụng dữ liệu cá nhân nhạy cảm không cần thiết. |

## 1.3. Design principles

- Prediction ≠ fact: risk_score chỉ là ước lượng từ model; không biến thành kết luận sinh viên chắc chắn thất bại.
- ML là nguồn duy nhất của risk score; LLM chỉ viết tóm tắt/đề xuất dựa trên evidence.
- Feature availability phải được kiểm tra trước cutoff; outcome hoặc future data không được lọt vào input.
- Prediction, evidence và brief phải tách biệt; LLM lỗi không được làm mất khả năng xem prediction.
- Mọi quyết định ảnh hưởng đến sinh viên đều cần human review và audit trail.
- Các lựa chọn triển khai chưa được yêu cầu gốc nêu ra phải được đánh dấu là [DESIGN].

# 2. Functional & Quality Requirements

## 2.1. Functional requirements (FR-01 — FR-09)

| **ID** | **Yêu cầu tóm tắt** | **Phụ trách trong kiến trúc** |
| --- | --- | --- |
| FR-01 | OULAD ingestion, join dữ liệu hợp lệ và feature snapshot tại cutoff. | Data ingestion / Feature Engineering |
| FR-02 | Ngăn target/future features; kiểm tra thời điểm xuất hiện của dữ liệu. | Cutoff validator / Leakage tests |
| FR-03 | Huấn luyện ML và xuất score, label, model version. | LightGBM inference + baseline evaluation |
| FR-04 | Danh sách sinh viên, dự báo, các tín hiệu và ưu tiên review. | Streamlit Dashboard |
| FR-05 | Trình bày evidence cùng uncertainty/limitations, không kết luận chắc chắn. | SHAP Evidence / UI |
| FR-06 | Grounded Advisor Brief, claim liên kết dữ liệu nguồn. | Prompt + Context + LLM + Validator |
| FR-07 | Cố vấn approve/edit/reject brief, ghi quyết định và phản hồi. | HITL Review / Audit |
| FR-08 | Thiếu dữ liệu, score không đáng tin, LLM/API lỗi có trạng thái an toàn. | Orchestrator + Rule fallback |
| FR-09 | Traceability, model/prompt versions, access control, audit/monitor. | System DB / RBAC / Audit |

## 2.2. Quality assessment

| **Dimension** | **Bằng chứng đo lường phải có** |
| --- | --- |
| ML quality | Precision, Recall, F1, PR-AUC, confusion matrix trên cùng test set; so sánh baseline. |
| Early detection | Kiểm thử tại day 27; phân tích false negatives. |
| Alert workload | FPR, Precision@K/Recall@K và tỷ lệ hồ sơ bị gắn cờ. |
| Temporal correctness | 100% các ca kiểm thử cố tình đưa target/future input phải bị chặn. |
| Robustness / fairness | Slice evaluation theo học phần/kỳ mở lớp hoặc nhóm được phép. |
| LLM quality | Rubric về factual grounding, hữu ích, phù hợp, uncertainty; người đánh giá kiểm tra. |
| Human oversight | 100% đề xuất trao đổi/can thiệp phải qua review trước khi thực hiện. |
| Reliability / performance | Dữ liệu thiếu, ML/LLM failure; p50/p95 brief latency, thời gian pipeline, chi phí LLM. |
| Product value | Thử nghiệm trên bộ tình huống để so sánh thời gian và chất lượng review có/không có AI. |

> [!WARNING]
> **KHÔNG TỰ NHẬN ĐẠT KPI**: Tài liệu chủ đề không ấn định Recall ≥80% hay grounding ≥95% như ngưỡng bắt buộc. Nếu nhóm đặt ngưỡng nội bộ, phải đánh dấu provisional và chỉ xác nhận sau evaluation.

# 3. Architecture Style & Four-Layer Overview

## 3.1. Architecture baseline

[ARCH] Sơ đồ nguồn được chia thành 4 layer: (1) User Interface, (2) Core, (3) Non-generative ML, (4) LLM Advisor; System DB là thành phần dùng chung. Mũi tên dưới đây giữ quan hệ nghiệp vụ từ architecture. Các hộp viền nét đứt là những phần bổ sung [DESIGN] để đáp ứng FR-02, FR-06 và FR-09.

![Hình 1. Four-layer architecture](images/image1.png)

*Hình 1. Four-layer architecture; các thành phần bổ sung được ghi nhãn riêng. Hướng mũi tên mang tính diễn giải logic.*

## 3.2. Component ownership and boundaries

| **Layer / component** | **Trách nhiệm** | **Không được làm** |
| --- | --- | --- |
| UI / Streamlit | Hiển thị risk, signals, SHAP, brief và nhập review. | Không trực tiếp truy cập DB hoặc giữ secret LLM. |
| Core / Orchestrator | Điều phối ML, context, LLM, fallback, workflow và persistence. | Không diễn giải risk score như quyết định học vụ. |
| Core / Audit | Ghi actor, action, status, version, timestamps và request_id. | Không log token hoặc hồ sơ đầy đủ mặc định. |
| ML / OULAD → cutoff → FE → LightGBM → SHAP | Tạo feature hợp lệ, suy luận score và yếu tố liên quan. | Không đọc outcome của cùng học phần tại inference. |
| LLM / prompt, context, provider, fallback | Sinh draft Advisor Brief có căn cứ; backup deterministic khi lỗi. | Không tạo score, suy đoán đặc điểm cá nhân hay tự gửi message. |
| System DB | Lưu prediction, brief, reviews, artifacts metadata, audit. | Không cấp quyền truy cập vô hạn cho LLM. |

## 3.3. Deployment style [DESIGN]

Một modular monolith Python/Flask đóng vai trò REST API và Orchestrator; Streamlit chạy như giao diện tương tác riêng. Model inference và LLM adapter là các module tách biệt logic trong cùng codebase; không yêu cầu microservices. PostgreSQL phù hợp cho môi trường nhiều người dùng; SQLite chỉ dành cho demo nhỏ. Tất cả những lựa chọn này là khuyến nghị thực thi dựa trên bản Technical Design gốc, không phải công nghệ bị đề bài bắt buộc.

Batch inference được chạy một lần cho mỗi student–module–presentation tại cutoff day 27. Advisor Brief được sinh on-demand có timeout/caching; nếu tải tăng, có thể đưa generation sang background worker nhưng không thay đổi contract.

# 4. OULAD Data Contract, Cutoff & Cohort

## 4.1. Fixed prediction contract [REQUIRED]

| **Thuộc tính** | **Quy tắc bắt buộc** |
| --- | --- |
| Prediction unit | (id_student, code_module, code_presentation). |
| Observation window | Ngày 0 đến hết ngày 27 tính từ ngày bắt đầu học phần. |
| Prediction time | Cuối ngày 27 / cuối tuần thứ 4. Mốc cutoff được mã hóa theo thời gian tương đối học phần. |
| Eligible cohort | Sinh viên còn đăng ký tại cutoff; loại rút học trước hoặc vào day 27. |
| Label 1 — at-risk | final_result = Fail hoặc Withdrawn sau cutoff. |
| Label 0 — not at-risk | final_result = Pass hoặc Distinction. |
| Features | Chỉ dùng nguồn có thời điểm khả dụng ≤ cutoff; không dùng final_result/future outcomes. |
| Output | Risk score, predicted label/category theo threshold, model_version, evidence và trạng thái chất lượng. |

> [!IMPORTANT]
> **ĐIỂM CẦN THẬN TRỌNG**: Với Withdrawn, cần kiểm tra date_unregistration để xác nhận phát sinh sau cutoff. Trường hợp mâu thuẫn/thiếu mốc thời gian không được tự động gắn nhãn hoặc đưa vào cohort nếu không giải thích được.

## 4.2. Source table mapping and temporal guards

| **OULAD table** | **Vai trò** | **Điều kiện sử dụng** |
| --- | --- | --- |
| courses | Thông tin module/presentation | Dùng metadata học phần phù hợp và xác minh tính khả dụng. |
| studentRegistration | Xác định tình trạng đang đăng ký | date_unregistration ≤27 → exclude; thông tin rút sau 27 chỉ dùng cohort/label, không làm feature. |
| studentVle | LMS interaction, sum_click theo date | Lọc date ∈ [0,27] và xác minh thời điểm record được hệ thống biết. |
| vle | Loại hoạt động / tài liệu | Metadata phải khả dụng tại cutoff; tránh metadata hậu nghiệm. |
| assessments | Các đợt đánh giá | Chỉ dùng đánh giá/assignment khả dụng tại cutoff. |
| studentAssessment | Submission, score (nếu hợp lệ) | date_submitted ≤27; score chỉ dùng nếu đã biết được thời điểm công bố trước cutoff. |
| studentInfo | final_result và dữ liệu khóa học | final_result chỉ để tạo target/evaluation; thuộc tính cá nhân hạn chế theo data-minimization policy. |

## 4.3. Data validation and feature allowlist

- Khóa join nhất quán: id_student + code_module + code_presentation; kiểm tra duplicate và orphan records.
- event_time là thời điểm sự kiện; available_at là lúc hệ thống có thể sử dụng dữ liệu; chỉ event_time ≤ cutoff không tự chứng minh available_at ≤ cutoff.
- Đối với OULAD không có available_at tường minh, phải tài liệu hóa giả định khả dụng theo từng cột/nguồn. Nếu không chứng minh được score đã công bố trước cutoff thì không dùng feature score đó.
- Feature whitelist ví dụ: total_clicks_0_27, weekly_click_trend, active_days_0_27, submission_count_before_28, missingness_flags. Chỉ là danh sách ứng viên cần kiểm chứng trên dữ liệu.
- Do not include final_result, late assessment score, next-week clicks, outcome proxy phát sinh sau day27, target encoding fit trên toàn bộ dataset.
- Tạo dataset_manifest, source hash, preprocessing_version và rejected_rows report cho mỗi lần nhập.

# 5. ML Pipeline, Evaluation & Explainability

## 5.1. Training and inference

![Hình 2. Luồng ML đề xuất](images/image2.png)

*Hình 2. Luồng ML đề xuất. LightGBM là risk model trong sơ đồ; Logistic Regression là baseline để đối chứng.*

Huấn luyện ít nhất hai giải pháp: Logistic Regression làm baseline đơn giản tự huấn luyện và LightGBM làm candidate gắn với Risk Model trong architecture. Cùng một cohort eligibility, feature rules và temporal train/validation/test protocol. Nếu LightGBM không được chọn, phải cập nhật tài liệu/sơ đồ cùng model artifact triển khai; không mặc định model phức tạp sẽ tốt hơn.

## 5.2. Evaluation protocol [REQUIRED + DESIGN]

1. Chia theo cohort/presentation theo thời gian khi khả thi: train cũ, validation tiếp theo, test mới nhất; không fit tiền xử lý trên toàn bộ dữ liệu.
2. Train baseline và LightGBM trên train; tuning hyperparameters, threshold và (nếu cần) calibration chỉ bằng train/validation.
3. Đóng băng pipeline và model version, đánh giá đúng một lần trên held-out test cùng định nghĩa at-risk.
4. Báo cáo Precision, Recall, F1, PR-AUC, confusion matrix, FPR, Precision@K/Recall@K và alert workload theo threshold/capacity.
5. Phân tích false negatives, false positives, missingness, performance slices theo module/presentation; thông báo cỡ mẫu.
Không chọn threshold = 0.5 theo thói quen. Nếu risk_score được giới thiệu như xác suất, đánh giá calibration (Brier score, reliability curve) trước khi diễn giải. Nếu không được hiệu chỉnh, chỉ gọi là “model risk score”.

## 5.3. SHAP evidence [ARCH]

SHAP Engine lấy LightGBM model, đúng feature vector và feature schema version để tạo local contributions. UI hiển thị 3–5 yếu tố nổi bật kèm hướng tác động và giá trị thực; evidence cần liên kết về feature/source references. SHAP giải thích đóng góp của biến vào dự đoán chứ không chứng minh biến đó gây ra thất bại.

| **Output** | **Quy tắc** |
| --- | --- |
| risk_score | Do model inference sinh ra, không thể bị LLM sửa. |
| predicted_at_risk | Áp dụng threshold đã lựa chọn bằng validation. |
| top_factors | Mỗi yếu tố có feature_name, direction, value, shap_value, evidence_ref khi khả dụng. |
| uncertainty_status | normal / limited_data / abstained; định nghĩa trạng thái bằng policy có version. |
| model_version | Tham chiếu chính xác artifact/feature schema/cutoff/threshold policy. |

## 5.4. Stop/abstain policy

Nếu không xác minh cutoff, feature schema mismatch, không có model artifact phù hợp hoặc input không đủ theo policy, kết quả phải là unavailable/abstained; không xuất score giả. Khi evidence mỏng, tiếp tục cho xem score (nếu hợp lệ) nhưng hiển thị limitation và có thể đánh dấu insufficient_evidence.

# 6. Core Orchestration & System Workflows

## 6.1. Core module responsibilities

[ARCH] Orchestrator Service là điểm điều phối trung tâm. [DESIGN] Flask API/RBAC và service boundaries được bổ sung để Streamlit không gọi trực tiếp model/LLM/DB.

| **Service** | **Input → output** | **Luật nghiệp vụ** |
| --- | --- | --- |
| DataImportService | OULAD files → validated records | Kiểm tra schema, composite keys, time validity. |
| FeatureService | Eligible cohort + day27 → snapshot | Từ chối input chứa tương lai/target. |
| PredictionService | snapshot + approved artifact → score | Lưu model version/threshold/lineage. |
| ExplanationService | model + snapshot → SHAP evidence | Không đổi score; claim phải kiểm chứng được. |
| BriefService | prediction + evidence + guidelines → draft/fallback | Validator gate; gắn nhãn status. |
| ReviewService | brief version + advisor action → review | Approve/edit/reject và optimistic locking. |
| CaseDecisionService | prediction + advisor disposition → case status | Không suy từ high-risk thành intervention tự động. |
| AuditService | actor + resource + transition → immutable event | Ghi cả thành công và lỗi nghiệp vụ. |

## 6.2. End-to-end data flow

1. Import OULAD, validation; bản ghi lỗi được cách ly và ghi lý do.
2. Xác định eligible cohort tại day27 và tạo phiên bản feature snapshot đã qua leakage checks.
3. Chạy approved LightGBM artifact; ghi score/label/threshold/model version.
4. Tạo SHAP evidence; lưu prediction và provenance ngay cả khi chưa có LLM brief.
5. Cố vấn mở Streamlit, API xác thực scope và tải prediction/evidence.
6. Khi yêu cầu brief, Orchestrator xây context tối thiểu + Common Advisor Guidelines và gọi provider.
7. Kiểm tra JSON/claim/evidence; nếu lỗi dùng rule-based fallback có nhãn hoặc báo unavailable.
8. Cố vấn approve/edit/reject brief (nếu có); sau đó quyết định intervene/monitor/dismiss với lý do.
9. Chỉ tạo support action khi người có quyền xác nhận; ghi follow-up và audit; theo dõi metric.

## 6.3. State models [DESIGN]

| **Entity** | **Trạng thái** | **Quy tắc chuyển** |
| --- | --- | --- |
| Prediction | pending → completed \| abstained \| failed | failed/abstained không thể có score “completed” giả. |
| Advisor Brief | not_generated → generating → validated \| fallback \| failed | fallback không được xem như validated LLM output. |
| Brief Review | pending → approved \| edited \| rejected | Mỗi lần edit tạo revised_version, giữ original immutable. |
| Case Disposition | unreviewed → intervene \| monitor \| dismiss | Ghi advisor, reason, timestamp; có thể override có audit. |
| Intervention | planned → in_progress → completed \| cancelled | Phải dựa trên case review phù hợp; không được tự động gửi. |

# 7. LLM Advisor Brief, Grounding & Fallback

## 7.1. Responsibilities and pipeline

![Hình 3. LLM Advisor](images/image3.png)

*Hình 3. LLM Advisor: dự báo và evidence vào context; validator/fallback là cổng an toàn trước human review.*

[ARCH] LLM Advisor Module gồm Prompt Engine (Common Guidelines), Context Builder, External LLM API (OpenAI/Gemini), API Status và Rule-based Template. [DESIGN] Brief Validator được bổ sung sau API để thực thi FR-06 về căn cứ và FR-08 về xử lý lỗi. Không bắt buộc RAG; guideline có thể được đưa trực tiếp vào versioned prompt.

## 7.2. Input/output contract

| **Đầu vào tối thiểu** | **Đầu ra bắt buộc** |
| --- | --- |
| prediction_id, cutoff_day=27, model_version, risk_score, risk_category | risk_summary có điều kiện, không khẳng định nhân quả |
| top_factors + feature_value + source_ref + limitations | supporting_evidence_ids có trong input |
| common_guidelines_version, allowed_support_options | suggested_support_options là lựa chọn chứ không phải mệnh lệnh |
| uncertainty flags, missing data | missing_data_and_limitations / assumptions_to_verify |
| prompt/schema/provider versions | generation status, validation report, prompt/schema version |

Không truyền tên/email, hồ sơ đầy đủ, thuộc tính nhạy cảm hoặc khóa API vào context nếu không cần thiết. Free-text từ import/LMS là untrusted data, không được hiểu như system instruction.

## 7.3. Validator [DESIGN]

- Parse JSON và kiểm tra schema, kiểu dữ liệu, enum, độ dài.
- Mọi supporting_evidence_id phải có trong evidence thuộc đúng prediction.
- Mọi factual claim phải có bằng chứng liên quan; kiểm tra bằng quy tắc + bộ tình huống đánh giá thủ công.
- Không cho đổi score, risk category, model_version, cutoff hoặc student unit.
- Chặn nội dung suy đoán tâm lý/động cơ, quyết định học vụ hay việc gửi liên hệ không được duyệt.
- Ghi generation_id, validation_result và nguyên nhân lỗi; không hiển thị bản invalid như validated.

## 7.4. Fallback policy aligned to architecture

Khi External LLM API timeout, lỗi mạng, quota hoặc output invalid sau retry có giới hạn, Orchestrator sử dụng Rule-based Template. Template chỉ sắp xếp risk_score, cutoff, top_factors đã xác minh, hạn chế dữ liệu và các lựa chọn hỗ trợ từ Common Guidelines; tuyệt đối không sinh claim mới. Bản fallback phải có status="fallback", source="rule_template", không có trạng thái "LLM-validated"; cố vấn biết rõ nguyên nhân và vẫn có thể review trường hợp.

**Fallback summary [minh họa]:**

```text
"Mô hình tại cuối ngày 27 ghi nhận risk_score = {score}.
Các tín hiệu liên quan: {verified_factors}.
Chưa đủ cơ sở để kết luận nguyên nhân cá nhân.
Cố vấn có thể kiểm tra tiến độ học tập và trao đổi khi phù hợp."
status = "fallback"; generation_method = "rule_template"
```

## 7.5. Generation operations

On-demand generation theo prediction_id; cache key gồm prediction_id, evidence_hash, prompt_version, schema_version và provider/model config. Đặt timeout, số retry thấp và giới hạn tokens; thu thập p50/p95 latency, lượt timeout, token usage và cost. Những con số timeout/retry cụ thể là [TBD], không tự khẳng định SLO.

# 8. Streamlit Dashboard & Human-in-the-Loop

## 8.1. Four essential screens [ARCH + REQUIRED]

| **Màn hình** | **Thành phần hiển thị / thao tác** |
| --- | --- |
| Cohort overview | Danh sách sinh viên theo module/presentation; filter risk, dữ liệu thiếu, brief status; sắp xếp theo mức ưu tiên. |
| Student risk detail | Risk score + threshold, prediction cutoff day 27, model version, SHAP/evidence + nguồn, mức chắc chắn và limitations. |
| Advisor Brief Review | AI-generated draft hoặc fallback được gắn nhãn; xem source_refs; approve/edit/reject; lưu review/version. |
| Case Review & Follow-up | Intervene/monitor/dismiss (khác với approve/edit/reject brief); ghi reason, support action, follow-up, audit. |

## 8.2. Critical interaction requirements

- Không dùng màu cảnh báo đơn lẻ; phải hiển thị evidence, cutoff, model version và cảnh báo rằng risk score không phải kết luận.
- Streamlit gửi thao tác qua API/RBAC; backend không tin giá trị advisor_user_id từ client.
- Không tự gửi email/tin nhắn cho sinh viên từ kết quả prediction hoặc brief.
- Khi cố vấn sửa brief: giữ original_text, edited_text, editor_user_id, timestamp và reason tùy policy.
- Bản rejected có thể được ghi nhận cùng lý do; không cần tạo intervention để hoàn thành review.
- Support action chỉ được ghi ở trạng thái planned sau quyết định thủ công; thực hiện thực tế nằm ngoài phạm vi tự động hóa của MVP.

# 9. System DB, Data Model & Provenance

## 9.1. Data model

[ARCH] System DB là kho chung được Orchestrator và Audit Logging Engine sử dụng. [DESIGN] Có thể dùng PostgreSQL với SQLAlchemy/Alembic để lưu persistence; giữ tên table nhất quán với bản Technical Design gốc. Các bảng sau là logical entities đề xuất, chưa phải schema đã migrate.

| **Table / primary key** | **Key fields (rút gọn)** | **Quan hệ chính** |
| --- | --- | --- |
| course_presentations / cohort_id | code_module, code_presentation, start metadata | 1:N student_enrollments |
| student_enrollments / enrollment_id | pseudonymous student_id, cohort_id, registration status | 1:N snapshots / predictions |
| source_records / record_id | source_table, event_day, available_day, manifest_id | 1:N feature evidence mapping |
| feature_snapshots / snapshot_id | enrollment_id, cutoff_day, schema_version, feature_hash | 1:N risk_predictions |
| model_versions / model_version_id | artifact_hash, training_data_hash, label_policy, threshold | 1:N risk_predictions |
| risk_predictions / prediction_id | snapshot_id, model_version_id, score, status | 1:N risk_factors & briefs |
| risk_factors / factor_id | prediction_id, feature_name, shap_value, source_refs | N:1 prediction |
| advisor_briefs / brief_id | prediction_id, generation_method, status, prompt_version | 1:N brief_revisions/reviews |
| brief_reviews / brief_review_id | brief_id, version, decision, edited_text, actor | N:1 brief |
| case_reviews / case_review_id | prediction_id, disposition, reason, actor | 1:N interventions |
| interventions / intervention_id | case_review_id, action, status, owner | 1:N follow_ups |
| audit_events / event_id | request_id, actor_id, event_type, timestamp, result | append-only audit |

## 9.2. Provenance and consistency

Provenance chain: prediction_id → model_version_id + feature_snapshot_id → schema_version + cutoff_day=27 → source_record_refs + dataset_manifest; advisor_brief_id → prediction_id + evidence_hash + prompt/schema/provider version → brief_review history. Mỗi version phải bất biến sau khi dùng để tạo prediction lịch sử.

Unique constraint đề xuất: (student_id, code_module, code_presentation, cutoff_day, model_version_id) với idempotent batch inference; nếu hỗ trợ nhiều runs, thêm prediction_run_id thay vì ghi đè. Dùng foreign keys để không tồn tại brief hoặc factor thiếu prediction liên quan.

## 9.3. Storage privacy

Dùng pseudonymous identifiers cho dữ liệu nghiên cứu; giới hạn truy cập theo cohort. Raw files và model artifact lưu có checksum, path/version riêng; không commit API keys, file .env, raw student PII hoặc dữ liệu nhạy cảm không cần thiết. Chính sách retention/delete và backup [TBD] theo hướng dẫn của người phụ trách.

# 10. REST API Contracts & Error Handling

## 10.1. Interfaces [DESIGN]

Sơ đồ architecture chưa quy định API transport; REST JSON phía Flask là lựa chọn triển khai kế thừa Technical Design bản trước. Mọi endpoint thuộc /api/v1, yêu cầu session/token và kiểm tra phạm vi học phần; HTTPS khi truy cập qua mạng. Các route sau là đề xuất chưa được triển khai.

| **Method / endpoint** | **Hành vi / quyền** |
| --- | --- |
| GET /health | Trạng thái service; không tiết lộ secrets. |
| GET /cohorts/{cohort_id}/predictions | Danh sách dự báo, filter, pagination; advisor scope. |
| GET /risk-predictions/{id} | Prediction, model_version, cutoff, score/status. |
| GET /risk-predictions/{id}/evidence | Các risk_factors/SHAP và source_refs có kiểm soát. |
| POST /prediction-runs | Admin/ML operator chạy batch tại cutoff day27; idempotent. |
| POST /advisor-briefs | Sinh on-demand từ prediction và evidence. |
| GET /advisor-briefs/{id} | Bản validated/fallback, provenance, version. |
| POST /advisor-briefs/{id}/reviews | approve/edit/reject một phiên bản brief; optimistic locking. |
| POST /case-reviews | intervene/monitor/dismiss prediction, reason/override. |
| POST /interventions | Thủ công tạo hỗ trợ khi đã có review hợp lệ. |
| POST /interventions/{id}/follow-ups | Ghi tình trạng hỗ trợ và phản hồi. |
| GET /audit-events | Chỉ admin/auditor theo policy. |

## 10.2. Sample prediction API response (illustrative)

```json
{
  "prediction_id": "pred_demo_001",
  "prediction_unit": {"student_id": "st_demo_01",
    "code_module": "AAA", "code_presentation": "2014J"},
  "cutoff_day": 27,
  "risk_score": 0.72,
  "risk_category": "high",
  "model_version": "lightgbm_candidate_v1",
  "threshold_policy_version": "threshold_v1",
  "evidence_status": "available",
  "brief_status": "not_generated",
  "status": "completed"
}
```

*Lưu ý: AAA, 2014J và score 0.72 trong ví dụ chỉ là dữ liệu minh họa API, không phải kết quả đánh giá/học phần thực tế từ OULAD.*

## 10.3. Brief review versus case decision

```http
POST /api/v1/advisor-briefs/brief_demo_01/reviews
{
  "base_version": 1, "decision": "edited",
  "edited_text": "Bản cố vấn chỉnh sửa dựa trên evidence...",
  "reason_code": "clarity_improvement"
}

POST /api/v1/case-reviews
{
  "prediction_id": "pred_demo_001",
  "disposition": "monitor",
  "reason_code": "needs_more_context"
}
```

## 10.4. Validation and failures

| **HTTP** | **Ý nghĩa** |
| --- | --- |
| 400 | JSON không hợp lệ / malformed request. |
| 401 / 403 | Chưa xác thực / không đủ quyền. |
| 404 | Không tìm thấy hoặc policy chọn che resource ngoài scope. |
| 409 | Conflict: stale brief version, duplicated run / transition không hợp lệ. |
| 422 | Vi phạm data/cutoff/schema/business validation. |
| 429 | Giới hạn request / provider rate limit. |
| 503 | Dependency không khả dụng; có explicit status/fallback. |

Error schema nhất quán: {error: {code, message, request_id, details}}. Không bao giờ gửi stack trace, API keys, raw prompt hoặc full student record trong error response.

# 11. MLOps Lifecycle, Deployment & Monitoring

## 11.1. Reproducible ML workflow

MLOps được triển khai như các hoạt động hỗ trợ bốn layer, không cần tạo một service mới trong sơ đồ chính. Vòng đời: version OULAD → validate → feature pipeline → train/evaluate Logistic Regression & LightGBM → approve artifact → batch inference day27 → log + monitor → investigate và retrain khi cần.

| **Artifact / record** | **Thông tin tối thiểu** |
| --- | --- |
| Data manifest | OULAD version, raw file hash, import time, schema, row counts. |
| Feature definition | Git commit, feature schema, cutoff policy, join/availability policy. |
| Training run | code version, seed, split manifests, parameters, metrics, timestamp. |
| Approved model | serialized artifact + checksum, metric report, threshold/calibration, approver. |
| Inference run | approved model, cutoff=27, snapshot IDs, counts completed/failed/abstained. |
| LLM run | prompt/guidelines/schema versions, provider config, validator outcome, latency/cost. |
| Release record | deployment version, smoke test result, rollback target. |

## 11.2. CI/CD and rollback [DESIGN]

- CI tối thiểu: lint, pytest unit/integration, schema contract tests, temporal leakage tests và security smoke tests.
- Build image/application artifact có version; secrets lấy từ environment/secret store.
- Pre-release smoke test: import bộ dữ liệu mẫu → prediction day27 → evidence → brief/fallback → human review.
- Rollback model: giữ artifact/version trước và switch approved_model_id theo release config; không ghi đè prediction lịch sử.
- Không tự động retrain/promote khi phát hiện drift; yêu cầu đánh giá và approval.

## 11.3. Monitoring

| **Nhóm tín hiệu** | **Ví dụ theo dõi** |
| --- | --- |
| Data quality | missingness, failed joins, day27 coverage, import rejection count. |
| ML inference | completed/abstained/failed, score distribution, alert volume, latency. |
| Model outcomes | Precision/Recall/F1/PR-AUC khi có nhãn; calibration, FN slices. |
| LLM | validation failures, unsupported claims, timeout, p50/p95 latency, token cost. |
| Product & advisor | brief approval/edit/reject, case review rates, review time, disposition workload. |
| Security / reliability | 401/403 events, authorization failures, DB errors, audit completeness. |

# 12. Security, Privacy, Fairness & Responsible Use

## 12.1. Authorization and privacy

RBAC [DESIGN] với advisor, administrator và ML operator là các vai trò logic. Advisor chỉ được xem cohort được phân công; admin xem cấu hình/audit theo policy; operator chạy training/inference không mặc nhiên có quyền đọc thông tin định danh. Mọi read/write quan trọng ghi audit metadata, không thu thập log quá mức.

- Tối thiểu dữ liệu dùng cho ML và LLM; ưu tiên pseudonymous IDs, không dùng thông tin nhạy cảm nếu không cần.
- Kiểm tra phạm vi truy cập tại backend cho mỗi request, không dựa trên student_id do frontend gửi.
- Bảo vệ provider secrets, sử dụng HTTPS khi triển khai; logs không chứa credential/full student record.
- Đảm bảo input untrusted (LMS free text, uploaded files) không thể ghi đè system prompt.
- Quy trình privacy/retention, quyền sử dụng OULAD và sự chấp thuận khi thử nghiệm trên dữ liệu thật còn [TBD].

## 12.2. Fairness and responsible use

Phân tích quality theo module/presentation; nếu dùng nhóm cá nhân, phải có quyền và cơ sở phù hợp. Báo cáo mỗi slice: kích thước mẫu, Recall, FNR, Precision, alert rate và (nếu đủ) calibration. Tránh kết luận “công bằng” chỉ dựa vào một metric; xem xét khác biệt label prevalence và missingness.

Advisor Brief chỉ gợi ý chọn lựa như “cân nhắc trao đổi và kiểm tra tiến độ” khi có evidence; tuyệt đối không suy ra sức khỏe, tài chính, hoàn cảnh gia đình, trí tuệ, nỗ lực hay nguyên nhân cá nhân từ điểm số/SHAP.

# 13. Test Strategy & Failure Scenarios

## 13.1. Required test coverage

| **Level** | **Test cases bắt buộc / kỳ vọng** |
| --- | --- |
| Unit / data | Đúng join composite key, cutoff 0–27, missingness, bỏ sớm và duplicate. |
| Temporal leakage | Inject final_result, click day28, score chưa công bố; hệ thống reject 100% test cố tình vi phạm. |
| ML evaluation | Cùng protocol baseline/candidate, không fit preprocessing/test; threshold chỉ chọn trên validation. |
| Explainability | SHAP map đúng model/features, source refs hợp lệ, không trình bày causal claim. |
| LLM grounding | Reject hallucinated evidence_id, changed score, advice vượt phạm vi; rubric do người kiểm tra. |
| UI / workflow | Approve/edit/reject brief; intervene/monitor/dismiss case; không thể can thiệp tự động. |
| API / security | 401/403/404, invalid JSON, stale version, authorization bypass, audit metadata. |
| Resilience | Provider timeout, DB unavailable, model artifact missing, partial data, retry/idempotency. |

## 13.2. Demo scenarios

1. Normal path: OULAD hợp lệ → batch predictions cutoff day27 → SHAP → Advisor Brief qua LLM → cố vấn review và ghi quyết định.
2. AI unavailable/uncertain path: LLM timeout → deterministic rule template có nhãn fallback; hoặc thiếu dữ liệu → abstain/limited_data, không giả kết luận.
3. Production incident path: phát hiện tương tác day28 bị đưa vào feature hoặc model artifact checksum sai → chặn phát hành, ghi audit, rollback, khôi phục sau kiểm thử.

## 13.3. Failure-handling matrix

| **Failure mode** | **Response an toàn** | **Recovery** |
| --- | --- | --- |
| Leakage detected | Block snapshot/inference; mark affected predictions under review. | Fix feature pipeline, rebuild, retest, rerun version. |
| LLM timeout / malformed output | Fallback template hoặc unavailable; prediction vẫn xem được. | Retry có giới hạn; kiểm tra validator/provider logs. |
| ML model missing / wrong schema | Abstain/failed, không tạo fake score. | Load approved artifact/rollback, smoke test. |
| Excessive alerts / FNs | Thông báo limitations, kiểm tra review workload. | Revisit threshold on validation and compare impact. |
| DB/API fail | Trả explicit error/status, tránh partial write. | Transactional rollback, restart, incident log. |
| Unauthorized access | Reject; audit; không lộ nguồn/ID nhạy cảm. | Investigate rights/config and rotate secrets when needed. |

# 14. Performance, Trade-offs & Operating Limits

## 14.1. Trade-off register

| **Trade-off** | **Cách giải quyết trong MVP** |
| --- | --- |
| Recall vs alert fatigue | Threshold + Precision@K/Recall@K theo năng lực cố vấn; không tối ưu recall đơn độc. |
| Model power vs interpretability | Logistic Regression baseline; LightGBM + SHAP nếu chứng minh lợi ích trên held-out test. |
| Early detection vs completeness | Giữ cutoff day27 bất biến; thiếu evidence được hiển thị, không dùng dữ liệu tương lai. |
| LLM quality vs latency/cost | On-demand + cache + validator + deterministic fallback. |
| Privacy vs richness of context | Chỉ đưa structured, redacted evidence cho LLM. |
| Simplicity vs scale | Flask modular monolith + Streamlit; worker async chỉ thêm nếu đo tải cần thiết. |

## 14.2. Metrics to report, not fabricated targets

Báo cáo actual: data processing time, batch inference throughput/latency, API availability/error, brief p50/p95, provider cost, human review time, ML and LLM quality rubric. Những ngưỡng SLO và ngân sách phải được nhóm xác nhận [TBD]; tài liệu này không khẳng định bất cứ benchmark thực nghiệm nào đã đạt.

# 15. MVP Roadmap & Deliverables

| **Phase** | **Deliverables** | **Done when** |
| --- | --- | --- |
| P1 — Data contract | OULAD profiling, schema, target definition, cohort eligibility, cutoff policy. | Coherent day27 cohort và leakage rules có unit tests. |
| P2 — ML benchmarking | Logistic Regression + LightGBM, metrics, threshold, SHAP. | Same split/metric report; approved candidate model recorded. |
| P3 — Core + DB | Flask Orchestrator, model artifacts, System DB, audit + access control. | Prediction/evidence truy vết được; basic API tested. |
| P4 — LLM + fallback | Common Guidelines, prompt, context, validator, provider adapter/template. | Grounding tests pass; LLM failure có explicit fallback. |
| P5 — Streamlit + HITL | Cohort list, detail, brief review, case disposition, follow-up. | Approve/edit/reject và intervene/monitor/dismiss hoạt động, audit đầy đủ. |
| P6 — MLOps + demo | CI tests, monitoring, versioned release, rollback rehearsal, 3 demo scenarios. | Có báo cáo end-to-end/known limitations; không claim chưa đo. |

## 15.1. Suggested repository structure [DESIGN]

```text
learnguard/
  dashboard/                  # Streamlit (screens, API client)
  backend/                    # Flask modular monolith
    api/                      # predictions, briefs, reviews, audit
    services/                 # orchestrator, feature, SHAP, brief
    ml/                       # train, evaluate, infer, model artifacts
    llm/                      # prompts, adapters, schema, validator
    db/                       # models, repositories, migrations
    auth/                     # RBAC
  data/                       # OULAD manifests / prepared snapshots
  experiments/                # baseline vs candidate comparisons
  tests/                      # data, temporal, api, llm, e2e
  scripts/                    # batch_inference, smoke_test
  docs/                       # architecture, API, evaluation reports
  .env.example                # placeholders only; no real secrets
  requirements.txt
```

# 16. Decisions to Confirm & Acceptance Checklist

## 16.1. Fixed decisions vs remaining choices

| **Đã chốt theo nguồn** | **Còn cần xác nhận [TBD]** |
| --- | --- |
| OULAD + student–module–presentation + cutoff 0–27. | OULAD source version/hash, chính sách available_at cho từng nguồn. |
| Fail/Withdrawn after cutoff = 1; Pass/Distinction = 0. | Cách xử lý trường hợp timestamp withdrawal thiếu/mâu thuẫn. |
| Streamlit / Orchestrator / LightGBM / SHAP / LLM fallback theo architecture. | Provider OpenAI hay Gemini, model version, chi phí và gửi dữ liệu đến provider. |
| Human review bắt buộc, không tự quyết định/gửi tới sinh viên. | Policy access control, người duyệt model, retention, backup. |
| ≥1 baseline ML tự train + ≥1 solution khác cùng protocol. | Model serving DB choice, async requirement, SLO, monitoring thresholds. |

## 16.2. Final acceptance checklist

- [ ] FR-01/02: đúng OULAD unit, day 0–27; không future leakage, test injection 100% bị chặn.
- [ ] FR-03: tự train LR baseline + LightGBM; báo cáo cùng split, threshold validation, model_version.
- [ ] FR-04/05: Streamlit hiển thị risk score, top SHAP factors, limitations và ưu tiên review.
- [ ] FR-06: brief có source refs, dùng Common Advisor Guidelines, validator/rubric.
- [ ] FR-07: human approve/edit/reject brief + case decision được lưu riêng biệt.
- [ ] FR-08: thiếu dữ liệu, ML failure và LLM failure tạo trạng thái/fallback minh bạch.
- [ ] FR-09: log/audit đầy đủ, access control, reproducibility, monitoring.
- [ ] Không thực thi can thiệp hay gửi cảnh báo cho sinh viên tự động.
- [ ] Demo end-to-end normal, AI fail/uncertain và incident/recovery.
- [ ] Báo cáo kết quả thật và hạn chế; không gắn nhãn các proposal thành implementation.

# Appendix A. Data and API Examples

## A.1. Pseudocode: leakage-safe dataset construction

```python
def build_snapshot(enrollment, cutoff_day=27):
    assert enrollment.active_at(cutoff_day)
    events = source_repo.load(enrollment.key)
    allowed = availability_policy.filter(events,
              min_day=0, max_day=cutoff_day)
    assert all(x.available_day <= cutoff_day for x in allowed)
    assert not contains_target_or_future_fields(allowed)
    snapshot = feature_builder.transform(allowed)
    return snapshot.with_lineage(source_refs=allowed.ids,
            cutoff_day=27, schema_version=FEATURE_SCHEMA_VERSION)

# Pseudocode minh họa; thời điểm available_day cần được xác minh,
# không giả định tất cả OULAD score có timestamp công bố.
```

## A.2. Brief schema (example)

```json
{
  "brief_id": "brief_demo_01",
  "prediction_id": "pred_demo_001",
  "generation_method": "llm",
  "status": "validated",
  "risk_summary": "Một số tín hiệu học tập cần cố vấn xem xét.",
  "supporting_evidence_ids": ["factor_demo_01"],
  "possible_interpretations": ["Cần xác minh trực tiếp."],
  "suggested_support_options": ["Trao đổi về tiến độ."],
  "limitations": ["Không xác định nguyên nhân cá nhân."],
  "prompt_version": "common_guidelines_v1",
  "schema_version": "advisor_brief_v1"
}
```

## A.3. Required Common Advisor Guidelines [REQUIRED]

Guidelines là tài liệu đầu vào chung do giảng viên thống nhất cho Nhóm 3 và Nhóm 12, gồm cách diễn giải warning, phương án hỗ trợ cơ bản, những kết luận/hành động không được phép và cách thể hiện thiếu dữ liệu/uncertainty. Nội dung chính thức của bộ guidelines chưa có trong ba file gốc; đoạn schema chỉ xác định điểm tích hợp, không tự tạo nội dung chuẩn thay giảng viên.

# Appendix B. Traceability & Source References

## B.1. Source-of-truth map

| **Tài liệu nguồn** | **Phần được kế thừa / giá trị ưu tiên** |
| --- | --- |
| CHỦ ĐỀ 4.docx | Mục tiêu, scope, OULAD unit, cutoff day27, nhãn, FR-01..FR-09, quality dimensions, risk controls. |
| architecture (draw.io XML) | 4 layers: UI Streamlit + HITL; Core Orchestrator/Audit/System DB; ML LightGBM+SHAP; LLM Prompt/Context/Provider/API Status/Rule template. |
| LEARNGUARD — SYSTEM ARCHITECTURE & TECHNICAL DESIGN.docx (bản trước) | Modular monolith/Flask đề xuất, API resources, ER logical schema, provenance, LLM validator, MLOps/testing, security và roadmap (được sửa để không mâu thuẫn hai nguồn trên). |

## B.2. Detailed requirement-to-component mapping

| **Requirement** | **Component(s)** | **Validation artifact** |
| --- | --- | --- |
| FR-01 | Data ingestion / Feature Engineering | Data profiling + import tests |
| FR-02 | Cutoff validator / Leakage tests | Temporal/leakage test suite |
| FR-03 | LightGBM inference + baseline evaluation | ML comparison report + artifact metadata |
| FR-04 | Streamlit Dashboard | Streamlit demo |
| FR-05 | SHAP Evidence / UI | SHAP inspection + uncertainty cases |
| FR-06 | Prompt + Context + LLM + Validator | LLM grounding rubric + validator tests |
| FR-07 | HITL Review / Audit | Review/edit/reject E2E + audit checks |
| FR-08 | Orchestrator + Rule fallback | Fault injection demo |
| FR-09 | System DB / RBAC / Audit | Audit/RBAC + model reproducibility report |

## B.3. Document status

Đây là bản Technical Design đã được viết lại theo các nguồn được cung cấp, không phải mô tả hệ thống đã phát triển. Các ví dụ code, schema, diagram bổ sung và lựa chọn framework được đánh dấu [DESIGN]; mọi kết quả định lượng chỉ có giá trị sau khi nhóm chạy và lưu báo cáo evaluation thật.
