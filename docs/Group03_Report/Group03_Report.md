# BÁO CÁO DỰ ÁN: MLOPSLEARNGUARD
> **Nhóm thực hiện:** Group 03  
> **Giảng viên hướng dẫn:** [Điền tên Giảng viên]  
> **Ngày cập nhật báo cáo:** 02/12/2026<br>
> **Mã nguồn:** [HungNguyencdr/MLOpsLearnGuard](https://github.com/HungNguyencdr/MLOpsLearnGuard), nhánh `FinalReport` tại `55e64ae` (mốc đối chiếu nội dung)
---

## Tóm tắt điều hành (Executive Summary)
LearnGuard hỗ trợ cố vấn học tập nhận diện sớm nguy cơ không hoàn thành học phần từ OULAD ở cuối tuần thứ tư (ngày 0–27). Pipeline ngoại tuyến tạo 33 đặc trưng, dùng artifact LightGBM và lưu score cùng bằng chứng SHAP; Next.js và Flask phục vụ hồ sơ, Advisor Brief và quyết định của cố vấn. Nhãn `Fail/Withdrawn` chỉ là proxy cho kết quả cuối kỳ. Hệ thống đã có CI, fallback và audit, nhưng thời điểm công bố điểm assessment, chất lượng của artifact đang phục vụ, đánh giá LLM bởi người dùng, phân quyền theo cohort và hiệu quả can thiệp thực địa chưa được xác minh đầy đủ. [Nguồn: PRD](../PRD.md), [hiện trạng](../operations/progress.md), [model card](../data-ml/model-card.md).

---

## 1. Problem & Requirements

### 1.1. Bối cảnh & Phát biểu bài toán
Trong các khóa học trực tuyến quy mô lớn, giảng viên và cố vấn học tập thường gặp khó khăn trong việc nhận diện sớm sinh viên có nguy cơ trượt hoặc bỏ học để can thiệp kịp thời. MLOpsLearnGuard giải quyết bài toán dự báo sớm rủi ro học tập theo kiến trúc Human-in-the-Loop:

Theo [PRD](../PRD.md), đơn vị dự báo là **một sinh viên trong một học phần ở một kỳ mở lớp**. Nhãn at-risk `1` là `Fail` hoặc `Withdrawn` **sau** mốc dự báo; `Pass` hoặc `Distinction` là `0`. Sinh viên đã rút môn vào hoặc trước ngày 27 không thuộc cohort cần dự báo. Nhãn này là đại diện cho kết quả cuối kỳ, không chẩn đoán nhu cầu hỗ trợ hay nguyên nhân của từng sinh viên.

- Đầu vào: hồ sơ sinh viên, đăng ký học phần, hoạt động VLE và bài nộp trong khoảng ngày 0–27 của OULAD. Điểm CMA chỉ được dùng theo quy tắc feature hiện tại; OULAD không cung cấp thời điểm công bố điểm nên còn rủi ro rò rỉ thời gian.

- Quá trình xử lý: Mô hình Machine Learning dự đoán xác suất rủi ro kèm các yếu tố giải thích; sau đó tầng LLM tổng hợp các tín hiệu dữ liệu này thành bản tóm tắt Advisor Brief có trích dẫn bằng chứng và kiểm soát ảo giác.

- Đầu ra: Danh sách ưu tiên trên Dashboard kèm gợi ý hướng hỗ trợ để giảng viên/cố vấn học tập (đối tượng sử dụng chính) xem xét, điều chỉnh và ra quyết định can thiệp cho sinh viên.

### 1.2. Mục tiêu & Phạm vi (Scope)
Đối tượng liên quan (Stakeholders):
- Người dùng chính: Giảng viên, cố vấn học tập.
- Đối tượng thụ hưởng: Sinh viên có nguy cơ gặp khó khăn học tập.
- Bên liên quan khác: Đơn vị quản lý đào tạo, quản trị LMS và quản trị hệ thống.

Trong phạm vi (In-Scope):
- Thu thập, làm sạch dữ liệu OULAD và trích xuất đặc trưng tại mốc thời gian cố định.
- Dự báo nguy cơ không hoàn thành học phần và hiển thị kết quả kèm tín hiệu giải thích trên Dashboard.
- Sử dụng LLM sinh bản tóm tắt Advisor Brief bám sát dữ liệu thực tế và đề xuất phương án hỗ trợ.
- Ghi nhận review brief, quyết định ca, can thiệp, follow-up và audit; tạo báo cáo drift PSI sau bước `prepare`.

Ngoài phạm vi (Out-of-Scope):
- Tự động quyết định biện pháp can thiệp, tự động gửi cảnh báo cho sinh viên khi chưa có phê duyệt của con người, hoặc thực hiện chấm điểm/kỷ luật học vụ.
- Đánh giá tâm lý, phẩm chất cá nhân hoặc thu thập dữ liệu nhạy cảm không cần thiết.
- Tích hợp bắt buộc vào hệ thống LMS thương mại thực tế hay chứng minh hiệu quả giảm tỷ lệ bỏ học dài hạn ngoài môi trường thực địa.

PRD yêu cầu baseline ML tự huấn luyện và một giải pháp so sánh trên **cùng** protocol train/validation/test, threshold chọn từ validation, cùng phân tích missed cases và số lượng cảnh báo. LLM phải bám dữ liệu và Common Advisor Guidelines do giảng viên thống nhất; RAG không bắt buộc. Những yêu cầu này là chuẩn đánh giá của dự án, không tự động được coi là hoàn thành khi code có model hoặc adapter. [Nguồn: PRD mục 2](../PRD.md).

### 1.3. Yêu cầu hệ thống
Các yêu cầu FR-01–09 lấy từ [PRD mục 3](../PRD.md), được triển khai chi tiết hơn trong [Technical Design Revised](../reference/LEARNGUARD_SYSTEM_ARCHITECTURE_TECHNICAL_DESIGN_REVISED.md). Cột cuối nêu tiêu chí có thể kiểm tra, không phải kết quả đã đạt.

| Mã YC | Mô tả yêu cầu | Tiêu chí kiểm chứng |
| :--- | :--- | :--- |
| FR-01 | Nhập OULAD và tạo snapshot tại cutoff. | Một bản ghi cho mỗi `(id_student, code_module, code_presentation)` hợp lệ; manifest có schema, cutoff, checksum và số hàng. |
| FR-02 | Ngăn nhãn và dữ liệu sau cutoff đi vào input suy luận. | Test schema/cutoff loại `final_result` khỏi 33 feature; kiểm tra riêng thời điểm khả dụng của điểm assessment trước khi tuyên bố không leakage. |
| FR-03 | Dự báo risk score, nhãn và phiên bản model. | Có artifact, schema phù hợp, prediction/evidence/model version truy được; artifact thiếu phải dừng thay vì tạo score giả. |
| FR-04 | Dashboard ưu tiên hồ sơ cần xem. | Xem cohort, danh sách, score và trạng thái hồ sơ qua Next.js/API. |
| FR-05 | Trình bày evidence và giới hạn dự báo. | Risk factors liên kết snapshot; UI không diễn giải SHAP như nguyên nhân hay score như kết luận học vụ. |
| FR-06 | Advisor Brief dựa trên evidence. | Claim có evidence ID hợp lệ, score/cutoff khớp prediction; output sai hoặc provider lỗi chuyển fallback có nhãn. |
| FR-07 | Human review và xử lý ca. | Lưu approve/edit/reject, case decision, intervention/follow-up và audit actor; không sửa score bằng thao tác review. |
| FR-08 | Xử lý lỗi an toàn. | Dữ liệu/schema/model không hợp lệ không sinh prediction; LLM lỗi không đưa nội dung chưa kiểm tra đến cố vấn. |
| FR-09 | Truy vết, kiểm soát truy cập và giám sát. | Prediction truy được dataset/model/snapshot; request có ID, audit có actor, role được kiểm tra; báo cáo drift và metrics vận hành có thể xem lại. |

PRD mục 4 đặt hai điều kiện định lượng cần kiểm riêng: **100% ca cố ý đưa dữ liệu tương lai/target vào feature trong bộ test phải bị chặn**, và **100% đề xuất can thiệp/trao đổi với sinh viên phải qua cố vấn trước khi thực hiện**. PRD còn yêu cầu đo Precision/Recall/F1/PR-AUC, false negatives, alert workload, slice/fairness, p50/p95 brief latency, chi phí LLM và thời gian cố vấn xử lý hồ sơ. Repository có checksum SHA-256, manifest, PSI và CI, nhưng các cơ chế đó không tự chứng minh hai điều kiện 100%, SLO hay giá trị người dùng đã đạt. [Nguồn: PRD mục 4](../PRD.md), [runbook](../operations/runbook.md), [CI](../../.github/workflows/ci.yml).

## 2. System Architecture & Design

### 2.1. Kiến trúc tổng thể (End-to-End Architecture)
Sơ đồ diễn tả **kiến trúc logic gốc gồm bốn lớp**: (1) giao diện và Human-in-the-Loop Review, (2) Core Orchestrator cùng Audit Logging, (3) ML không sinh nội dung theo chuỗi OULAD → cutoff → feature → LightGBM → SHAP, và (4) LLM Advisor gồm Prompt Engine, Context Builder, External LLM API, API Status và Rule-based Template. System DB nằm cạnh Core để lưu kết quả và audit. Bản vẽ gốc ghi *Streamlit Dashboard*; bản triển khai thay bằng Next.js/BFF theo [ADR 0001](../architecture/adr/0001-nextjs-web-bff.md). [Bản sơ đồ draw.io được lưu trong repository](../reference/architecture.drawio).

```mermaid
flowchart TB
  subgraph UI["1. User Interface Layer"]
    Web["Next.js Dashboard / hồ sơ / Assistant<br/>(thay Streamlit trong sơ đồ gốc)"]
    Review["Human-in-the-Loop Review<br/>approve / edit / reject; case decision"]
    Web --> Review
  end
  subgraph Core["2. Core Layer"]
    API["Flask API / Orchestrator<br/>business logic + fallback"]
    Audit["Audit Logging<br/>actor, model/prompt version, thao tác"]
  end
  subgraph ML["3. Non-generative ML Module — chạy batch"]
    Raw["OULAD"] --> Cutoff["Cutoff ngày 27"] --> Features["Feature Engineering"] --> Model["LightGBM artifact"] --> SHAP["SHAP evidence"]
  end
  subgraph LLM["4. LLM Advisor Module — theo yêu cầu"]
    Prompt["Prompt Engine<br/>guidelines"] --> Provider["External LLM API"]
    Context["Context Builder<br/>score + signals + missingness"] --> Provider
    Provider --> Status{"API/output hợp lệ?"}
    Status -->|không| Fallback["Rule-based Template"]
  end
  Store[("System DB: PostgreSQL<br/>SQLite khi phát triển local")]
  SHAP --> Store
  Store <--> API
  API --> Web
  Review --> API
  API --> Audit --> Store
  API --> Context
  Status -->|có| API
  Fallback --> API
```
*Hình 1: Ánh xạ bốn lớp của sơ đồ gốc sang các thành phần đang có trong repository. Mũi tên SHAP → DB biểu diễn batch lưu prediction/evidence trước khi có request xem hồ sơ.*

- **ML là đường ngoại tuyến:** CLI nhập OULAD, kiểm cutoff, tạo snapshot/manifest, chạy artifact và lưu score, SHAP evidence cùng provenance. Mũi tên Risk Model → SHAP → Orchestrator trong sơ đồ gốc được hiện thực bằng batch ghi DB rồi Flask đọc lại; request mở hồ sơ không gọi model.
- **Core giữ ranh giới nghiệp vụ:** Flask đọc/ghi System DB, xác thực role, tạo brief và ghi audit. Next.js trình bày risk/evidence/brief và gửi thao tác review, quyết định ca, intervention/follow-up qua API; score không bị sửa bởi LLM hoặc review.
- **LLM là đường theo yêu cầu:** Context Builder lấy prediction/evidence đã lưu, Prompt Engine áp hướng dẫn, provider chỉ được gọi khi cấu hình/approval hợp lệ. API/output không hợp lệ chuyển sang rule template có nhãn; cố vấn vẫn quyết định hành động cuối cùng.
- **Triển khai vật lý:** Compose có `postgres` → `migrate` → `backend` → `web`; đây là bốn service triển khai, khác bốn lớp logic của sơ đồ. SQLite chỉ dành cho local/dev. [Nguồn: thiết kế hệ thống](../architecture/system-design.md), [Compose](../../compose.yaml).

### 2.2. Phân rã thành phần (Component Breakdown)
| Khối trong sơ đồ gốc | Hiện thực trong mã nguồn và ranh giới |
| :--- | :--- |
| UI: Streamlit Dashboard, Human-in-the-Loop Review | `src/web/src/app/` và `components/` dùng Next.js 16/React 19 cho dashboard, hồ sơ, evidence, brief, case và assistant; BFF route handlers chuyển request tới Flask. Review brief và case decision là hai luồng riêng. |
| Core: Orchestrator Service, Audit Logging Engine | `src/learnguard/api.py` xử lý `/api/v1`, xác thực/role/workflow và fallback; `db.py` ghi trạng thái và audit cùng giao dịch nghiệp vụ; `contracts.py` định nghĩa payload. |
| Non-generative ML: OULAD, Cutoff, Feature Engineering, Risk Model, SHAP | CLI `import-oulad`/`prepare`/`batch-predict` cùng `postgres_data.py`, `data.py`, `ml_service.py`; snapshot 33 feature ngày 27 và `model_pipeline.joblib` sinh prediction/SHAP. Đây là module Python trong batch, **không** phải REST/gRPC ML service riêng. |
| LLM Advisor: Prompt Engine, Context Builder, External LLM API, API Status, Rule-based Template | `assistant_context.py` dựng context/prompt và kiểm claim/citation; `advisor.py` cấu hình adapter provider. Provider tắt mặc định; lỗi hoặc output không hợp lệ tạo fallback có nhãn. Không có RAG/index tài liệu trong bản hiện tại. |
| System DB dùng chung | PostgreSQL 17 trong Compose gồm dữ liệu OULAD và bảng hệ thống; Alembic migration trước backend. SQLite hỗ trợ local/dev. Manifest SHA-256, provenance, audit và `drift_report.json` bổ sung khả năng truy vết/giám sát; chúng không phải service mạng riêng. |

[Nguồn: ánh xạ module](../architecture/modules/README.md), [hợp đồng API](../contracts/api-contracts.md), [runbook](../operations/runbook.md).

### 2.3. Các quyết định thiết kế trọng tâm (Architectural Decisions)
| Quyết định | Liên hệ sơ đồ gốc và hiện thực | Hệ quả/đánh đổi |
| :--- | :--- | :--- |
| [ADR 0001: Next.js BFF](../architecture/adr/0001-nextjs-web-bff.md) | Thay nút Streamlit ở lớp UI; trình duyệt gọi Next.js, server Next.js gọi Flask. | UI có thể tổ chức nhiều màn hình/route; cần duy trì contract web–API và hoàn thiện ranh giới xác thực BFF. |
| [ADR 0002: snapshot ngày 27](../architecture/adr/0002-day27-prediction-contract.md) và [ADR 0003: batch artifact](../architecture/adr/0003-batch-inference-and-model-artifact.md) | Cụ thể hóa chuỗi OULAD → cutoff → feature → LightGBM → SHAP. CLI lưu kết quả trước, Core đọc DB thay vì gọi ML khi mở hồ sơ. | Truy vết được dataset/model/snapshot, độ trễ đọc hồ sơ tách khỏi inference; dữ liệu/model mới cần batch lại. Thời điểm công bố điểm assessment vẫn chưa xác minh. |
| [ADR 0004: PostgreSQL/SQLite](../architecture/adr/0004-postgres-and-local-sqlite.md) | System DB của sơ đồ là PostgreSQL trong Compose; SQLite là nhánh local/dev. | Migration, role và audit trên PostgreSQL; cần integration test để kiểm tra khác biệt với SQLite. |
| [ADR 0005: review/fallback](../architecture/adr/0005-human-review-and-llm-fallback.md) | Human Review, API Status và Rule-based Template trở thành brief review, case decision và fallback có status. | LLM không tự can thiệp; buffer/validate làm tăng độ trễ và reviewer vẫn phải kiểm nội dung. Hiện intervention chưa yêu cầu brief review làm tiền điều kiện. |
| [ADR 0006: identity](../architecture/adr/0006-identity-boundaries.md) | Core kiểm tra actor/role trước khi đọc hoặc ghi System DB; BFF là lớp chuyển request. | Backend có token/OIDC mode, nhưng BFF hiện còn token local mặc định và chưa thực thi same-origin gate; chưa có scope advisor theo cohort. |

Sơ đồ gốc thể hiện **quan hệ nghiệp vụ**, không ấn định số lượng service hay giao thức mạng. Phân quyền theo sinh viên/cohort, BFF session/origin, kiểm chứng LLM provider và vận hành nhiều worker là các khoảng cách còn mở; xem [audit frontend](../reports/phase-5-advisor-workflow-frontend-audit.md) và [thiết kế hệ thống](../architecture/system-design.md).

---

## 3. Implementation

### 3.1. Pipeline dữ liệu & Mô hình Machine Learning
Quá trình khám phá dữ liệu, trích xuất đặc trưng và huấn luyện mô hình được thực hiện trên nền tảng Kaggle Notebook. Bộ dữ liệu đầu vào là Open University Learning Analytics Dataset (OULAD) — kho dữ liệu mở ghi nhận thông tin nhân khẩu học, lịch sử tương tác trên hệ thống quản lý học tập (LMS/VLE) và kết quả đánh giá của sinh viên qua các khóa học trực tuyến.

Mục đích sử dụng bộ dữ liệu này là xây dựng tập đặc trưng phản ánh hành vi học tập của từng sinh viên trong 28 ngày đầu tiên (tính từ ngày 0 đến hết ngày 27), phục vụ bài toán dự báo sớm nguy cơ không hoàn thành học phần trước khi quá muộn để can thiệp.

Để thuận tiện và nhất quán trong việc trình bày xuyên suốt báo cáo, 6 bảng dữ liệu gốc được trích xuất từ OULAD sẽ được gọi theo các thuật ngữ đại diện sau:

| Thuật ngữ đại diện | Bảng gốc | Nội dung lưu trữ | Số lượng bản ghi |
| :--- | :--- | :--- | :---: |
| **`student_info`** | `studentInfo.csv` | Lưu trữ hồ sơ nhân khẩu học, thông tin đăng ký học phần và kết quả tổng kết cuối kỳ của sinh viên. | **32,593** |
| **`student_reg`** | `studentRegistration.csv` | Ghi nhận mốc thời gian đăng ký nhập học và thời điểm rút môn (nếu có). | **32,593** |
| **`student_vle`** | `studentVle.csv` | Nhật ký tương tác chi tiết (số lượt nhấp chuột theo từng ngày) của sinh viên trên môi trường học tập ảo. | **10,655,280** |
| **`vle`** | `vle.csv` | Danh mục phân loại các tài nguyên và hoạt động học tập trực tuyến trên hệ thống. | **6,364** |
| **`student_assessment`** | `studentAssessment.csv` | Lịch sử nộp bài và điểm số các bài kiểm tra của sinh viên. | **173,912** |
| **`assessments`** | `assessments.csv` | Thông tin mô tả cấu trúc, hạn nộp và hình thức chấm điểm của từng bài kiểm tra trong học phần. | **206** |

Ý tưởng của bước **tiền xử lý dữ liệu** và **trích chọn đặc trưng** là dùng thông tin được lọc đến hết ngày 27 (28 ngày tính từ ngày 0). Notebook hiện nằm tại [`scripts/ouladdataminer.ipynb`](../../scripts/ouladdataminer.ipynb). Bộ lọc ngày và việc loại nhãn khỏi input giảm leakage, nhưng **chưa chứng minh loại hết temporal leakage** vì OULAD không có ngày công bố điểm assessment. Quy trình gồm bốn bước:
- *Xác định đối tượng dự báo và gán nhãn mục tiêu*: Từ hồ sơ đăng ký `student_reg` và thông tin sinh viên `student_info`, hệ thống chỉ giữ lại những sinh viên vẫn còn theo học tại thời điểm ngày thứ 28 (loại bỏ các trường hợp đã rút môn sớm trước mốc này). Kết quả cuối kỳ được quy đổi thành nhãn nhị phân: Rủi ro (trượt hoặc bỏ học sau mốc dự báo) và An toàn (qua môn), đồng thời loại bỏ hoàn toàn cột kết quả gốc khỏi tập dữ liệu huấn luyện.
- *Khắc họa mức độ tương tác trên hệ thống học tập ảo* (`student_vle` và `vle`): Toàn bộ nhật ký truy cập của sinh viên trong 28 ngày đầu được tổng hợp thành hai nhóm tín hiệu hành vi: mức độ chuyên cần tổng quát (tổng số lượt nhấp chuột, số ngày thực tế có hoạt động, số lượng tài nguyên khác nhau đã mở) và mức độ tương tác phân tách theo từng loại hình hoạt động học tập cụ thể (như diễn đàn, bài giảng, trắc nghiệm, tài liệu tham khảo...).
- *Đánh giá kỷ luật và năng lực học tập sớm* (`student_assessment` và `assessments`): Hệ thống thống kê lịch sử nộp bài trong 4 tuần đầu qua số lượng bài đã nộp và mức độ trễ hạn trung bình. Đặc biệt, để tránh rò rỉ dữ liệu do độ trễ trong khâu chấm bài thủ công của giảng viên, điểm số đầu vào chỉ ghi nhận từ các bài kiểm tra chấm tự động bằng máy (CMA) và loại bỏ điểm của các bài chấm tay (TMA).
- *Hợp nhất và chuẩn hóa dữ liệu đầu ra*: Ba nhóm thông tin trên được ghép nối chặt chẽ theo từng sinh viên – học phần – kỳ mở lớp, điền giá trị mặc định cho những trường hợp chưa phát sinh tương tác hoặc chưa có bài nộp trong giai đoạn đầu, và kiểm tra tính duy nhất của từng bản ghi trước khi đưa vào huấn luyện.

Sau khi hoàn tất quy trình xử lý trên, tập dữ liệu thu được các thông số tổng hợp sau:
- Tổng số bản thể (số sinh viên theo học thực) hợp lệ đưa vào dự báo: 27553 bản ghi.
- Tỷ lệ phân bố nhãn mục tiêu: Nhóm An toàn (0) chiếm 55.8378% và nhóm Rủi ro (1) chiếm 44.1622%.
- Quy mô đặc trưng tương tác LMS: Tạo mới 21 đặc trưng hành vi từ dữ liệu của 27886 sinh viên có phát sinh tương tác trong 28 ngày đầu.
- Dữ liệu đánh giá bài tập sớm: Ghi nhận 20114 sinh viên có lịch sử nộp bài hợp lệ trong giai đoạn này.
- Kích thước tập dữ liệu hợp nhất được báo cáo: 27.553 dòng; hợp đồng suy luận hiện chỉ nhận **33 feature** theo allowlist trong `contracts.py`. Các cột định danh/nhãn/metadata của CSV không được tính là input mô hình.

Trong 33 feature đầu vào, nhóm khảo sát sâu 3 feature đại diện: `vle_total_clicks` (tổng lượt tương tác VLE), `vle_active_days` (số ngày có hoạt động), và `assess_cma_avg_score` (điểm trung bình bài CMA trong dữ liệu đã lọc). Đây là các tín hiệu mô tả hành vi và kết quả quan sát được; riêng feature điểm CMA cần kiểm chứng thời điểm khả dụng trước khi dùng cho quyết định thực tế.

![Phân phối đặc trưng hành vi trọng yếu](./feature_distributions.png)
*Hình 2: Phân phối xác suất của 3 đặc trưng hành vi trọng yếu xét theo nhãn mục tiêu (hàng trên) và theo niên khóa 2013–2014 (hàng dưới).*

Kết quả trực quan hóa trên Hình 2 cung cấp hai luận cứ thực nghiệm quan trọng cho việc thiết kế mô hình:
- Khả năng phân tách theo nhãn mục tiêu (Hàng trên): Phân phối giữa nhóm An toàn (0) và nhóm Rủi ro (1) thể hiện sự tách biệt rõ rệt ngay từ tuần thứ 4. Sinh viên thuộc nhóm rủi ro tập trung dày đặc ở vùng giá trị thấp (số ngày hoạt động ít, lượt tương tác thấp và điểm bài kiểm tra sớm bằng 0 hoặc thấp), khẳng định bộ dữ liệu sở hữu tín hiệu dự báo mạnh mẽ trước thời điểm chốt chặn.
- Hiện tượng dịch chuyển phân phối theo thời gian (Hàng dưới): Khi đối chiếu giữa khóa 2013 và khóa 2014, hình dạng phân phối của các đặc trưng hành vi có sự thay đổi đáng kể giữa hai niên khóa (hiện tượng Data Drift). Sự biến động này là cơ sở thực nghiệm giải thích cho mức độ suy giảm nhẹ của hiệu năng dự báo trong kịch bản kiểm thử theo thời gian (Temporal Split), đồng thời chứng minh tính cấp thiết của module giám sát độ trôi dữ liệu (PSI) khi đưa mô hình vào vận hành thực tế.

Vấn đề phương pháp luận tiếp theo đặt ra là: "Việc phân chia tập huấn luyện và kiểm thử (Train/Test) như thế nào là hợp lý để phản ánh trung thực năng lực vận hành thực tế của hệ thống?". Do mỗi dòng dữ liệu đại diện cho một lượt đăng ký học phần (`id_student`, `code_module`, `code_presentation`) trải dài qua nhiều học kỳ, nhóm nghiên cứu tiến hành thực nghiệm đối chiếu ba chiến lược phân chia dữ liệu:

| Chiến lược phân chia | Cách thức thực hiện | Điểm mạnh | Điểm yếu / Rủi ro phương pháp luận |
| :--- | :--- | :--- | :--- |
| **1. Stratified Random Split** *(Chia ngẫu nhiên phân tầng)* | Chia ngẫu nhiên toàn bộ bản ghi theo tỷ lệ **80% Train – 20% Test**, giữ nguyên tỷ lệ nhãn mục tiêu. | Dễ triển khai, tốc độ thực thi nhanh và đảm bảo cân bằng phân bố lớp giữa hai tập. | **Rò rỉ định danh sinh viên (*ID Leakage*):** Một sinh viên học nhiều môn hoặc học lại có thể xuất hiện ở cả tập Train lẫn Test, khiến mô hình ghi nhớ đặc điểm cá nhân và tạo điểm số lạc quan giả tạo. |
| **2. GroupKFold** *(Kiểm thử chéo gom nhóm)* | Chia thành 5 phần dựa trên khóa `id_student`, ép toàn bộ học phần của một sinh viên nằm trọn trong Train hoặc Test. | Triệt tiêu hoàn toàn rò rỉ dữ liệu cá nhân, phản ánh đúng năng lực tổng quát hóa trên sinh viên mới cùng khóa. | **Bỏ qua yếu tố thời gian:** Vẫn trộn lẫn dữ liệu giữa các niên khóa (dùng khóa sau dự đoán ngược khóa trước), không phản ánh tác động của hiện tượng trôi dữ liệu (*Data Drift*). |
| **3. Temporal Split** *(Phân chia theo thời gian)* | Dùng toàn bộ **khóa 2013** làm tập Train (trích **15%** làm Validation nội bộ để chọn ngưỡng và dùng `GroupKFold` 3-fold khi tìm tham số), đánh giá độc lập trên **khóa 2014** (Test). | **Tôn trọng tính nhân quả** và chống rò rỉ định danh sinh viên; mô phỏng sát nhất bài toán triển khai thực tế. | Quy trình triển khai phức tạp hơn, model có ít dữ liệu huấn luyện hơn do chỉ khai thác được dữ liệu của khóa cũ (năm 2013). |

Từ phân tích đối chiếu trên, nhóm lựa chọn **Temporal Split** cho phép đánh giá chính nhằm mô phỏng việc dùng khóa trước dự báo khóa sau. Cách chia này giảm rò rỉ do trộn niên khóa và danh tính, nhưng không giải quyết được nguy cơ điểm assessment chưa khả dụng tại cutoff.
### 3.2. Thành phần LLM & Tích hợp Guardrails
Backend lấy prediction đã lưu theo đúng bộ ba sinh viên–học phần–kỳ, kiểm tra snapshot 33 feature và đối chiếu risk factors với evidence trong DB trước khi dựng context. LLM **không** nhận quyền sửa score, threshold hay trạng thái can thiệp. Context/prompt chỉ đưa các tín hiệu đã được xác minh, giới hạn dữ liệu và lựa chọn hỗ trợ cho cố vấn; phiên bản Chat Prompt và Advisor Brief Prompt được ghi riêng. Provider ngoài mặc định tắt, chỉ được cấu hình sau khi duyệt provider, guidelines và quyền chia sẻ dữ liệu. [Nguồn: hợp đồng LLM](../contracts/assistant-llm-contract.md), [module Advisor](../architecture/modules/advisor-llm.md).

Advisor Brief yêu cầu nội dung có cấu trúc, quan sát gắn `evidence_refs` hợp lệ và trạng thái `BRIEF_FALLBACK` khi provider lỗi, timeout hoặc output sai. Chat dùng `[evidence:<id>]` trong output provider; validator so scope sinh viên/prediction/snapshot, số liệu, topic, score/cutoff và một số mẫu không an toàn, rồi loại token nội bộ trước khi hiển thị. Streaming SSE buffer nội dung, validate và persist **trước** khi phát event `token`; lịch sử hội thoại tối đa sáu message được giới hạn theo ngân sách token ước lượng và coi là dữ liệu không đáng tin. Guardrail này là kiểm tra bằng quy tắc, **không** chứng minh mọi diễn giải ngôn ngữ tự nhiên đều đúng. Không có kho tri thức RAG trong bản triển khai hiện tại.

Khi provider không khả dụng hoặc output không đạt, hệ thống dùng rule template có nhãn thay vì công bố nội dung LLM lỗi. Brief vẫn phải được cố vấn review. Các adapter có mock test; report chưa có phép chấm định lượng trên provider thật với bộ rubric đã được người dùng duyệt. [Nguồn: đánh giá LLM](../assistant/llm-evaluation.md), [báo cáo Phase 4](../reports/backend-phase-4-integration-review.md), [Phase 5](../reports/backend-phase-5-ai-02.md).

### 3.3. Tích hợp hệ thống
```mermaid
sequenceDiagram
  actor C as Cố vấn
  participant W as Next.js/BFF
  participant A as Flask API
  participant D as PostgreSQL
  participant L as LLM provider
  C->>W: Mở hồ sơ
  W->>A: GET prediction và evidence
  A->>D: Đọc prediction/snapshot/risk factors
  D-->>A: Dữ liệu đã lưu
  A-->>W: Score, evidence, limitations
  C->>W: Yêu cầu Advisor Brief
  W->>A: POST advisor-briefs
  A->>D: Kiểm tra prediction/evidence
  opt Provider được cấu hình và phê duyệt
    A->>L: Prompt với context tối thiểu
    L-->>A: Draft
  end
  A->>A: Validate hoặc rule fallback
  A->>D: Lưu brief và audit
  A-->>W: Brief có status và evidence refs
  C->>W: Review và ghi case decision
  W->>A: POST review / case decision
  A->>D: Lưu thao tác và audit
```
*Hình 3: Luồng đọc hồ sơ và tạo brief; prediction được tạo trước đó bằng batch CLI.*

Backend có endpoint cohort, prediction/evidence, brief/review, case decision, intervention/follow-up và assistant thread/message/feedback. Review brief và case decision là hai luồng ghi nhận riêng; intervention chỉ yêu cầu một case decision `intervene`, **hiện chưa bắt buộc có brief đã review**. Assistant thread có scope theo actor, còn cohort/prediction dùng chung cho advisor/admin theo contract hiện tại. Các giới hạn này quan trọng khi diễn giải mức độ hoàn thiện của Human-in-the-Loop và phân quyền. [Nguồn: API contract](../contracts/api-contracts.md), [audit workflow](../reports/phase-5-advisor-workflow-frontend-audit.md).

---

## 4. Evaluation & Testing

Mục 4.1 giữ nguyên số liệu thực nghiệm ML do nhóm cung cấp. Các mục 4.2–4.3 phân biệt kết quả unit/mock, báo cáo audit theo thời điểm và những phép đo chưa thực hiện; không suy ra hiệu năng production từ test fixture.
Số liệu ML ở 4.1 là kết quả do nhóm đưa vào bản report này. [Model card](../data-ml/model-card.md) ghi một bảng benchmark khác và lưu ý chưa tái chạy độc lập, chưa chứng minh các metric thuộc đúng `model_pipeline.joblib` đang phục vụ. Do thiếu run ID, dataset fingerprint, artifact hash và protocol đầy đủ của từng bảng, báo cáo **không gộp hoặc coi hai bộ số liệu là cùng một phép đo**. Đây là khoảng trống đối với yêu cầu dùng cùng evaluation protocol trong PRD.

### 4.1. Kết quả thực nghiệm mô hình ML
Quy trình huấn luyện và đánh giá thực nghiệm theo dòng thời gian (từ khóa 2013 dự báo cho khóa 2014) được thực hiện đồng bộ cho cả 4 mô hình qua 3 bước:
- Tinh chỉnh siêu tham số (Grid Search trên dữ liệu 2013): Sử dụng phương pháp tìm kiếm lưới kết hợp kiểm định chéo theo nhóm sinh viên (GroupKFold, $k=3$) hoàn toàn trên dữ liệu năm 2013 để tìm ra bộ cấu hình tối ưu nhất cho từng mô hình mà không gây rò rỉ dữ liệu.
- Tìm ngưỡng cảnh báo tối ưu (trên dữ liệu 2013): Tách riêng 15% dữ liệu năm 2013 để thử nghiệm và chọn ra mức ngưỡng xác suất mang lại sự cân bằng tốt nhất giữa độ phủ và độ chính xác (tối đa hóa chỉ số F1-Score), đảm bảo không làm lộ thông tin từ tập kiểm thử năm 2014.
- Huấn luyện chính thức và kiểm thử (2013 $\rightarrow$ 2014): Huấn luyện lại mô hình trên toàn bộ dữ liệu năm 2013 để tận dụng tối đa thông tin quá khứ, sau đó áp dụng mức ngưỡng vừa tìm được để đánh giá hiệu năng dự báo thực tế trên dữ liệu sinh viên năm 2014.

Bảng dưới đây trình bày lại kết quả của việc huấn luyện trên.
| Mô hình | PR-AUC | ROC-AUC | Precision | Recall | F1 | Alert_Rate | Độ trễ suy luận (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Logistic Regression | 0.663592 | 0.716457 | 0.574427 | 0.739451 | 0.646576 | 0.566126 | Chưa đo |
| Random Forest | 0.703617 | 0.744601 | 0.516621 | **0.900578** | 0.656587 | 0.766635 | Chưa đo |
| XGBoost | 0.709697 | 0.748422 | 0.557796 | 0.823555 | 0.665111 | 0.649317 | Chưa đo |
| **LightGBM** | **0.707931** | **0.748081** | **0.558493** | **0.833382** | **0.668793** | **0.656244** | **Chưa đo** |

Tập dữ liệu kiểm thử năm 2014 được dùng để đánh giá và lập ma trận nhầm lẫn cho cả 4 mô hình:

<p align="center">
  <img src="./confusion_matrices_2014.png" alt="Ma trận nhầm lẫn" width="85%"><br>
  <em>Hình 4: Ma trận nhầm lẫn trên tập kiểm thử.</em>
</p>

Để đánh giá năng lực xếp hạng rủi ro một cách toàn diện mà không bị phụ thuộc vào một ngưỡng quyết định cố định, nghiên cứu sử dụng hai chỉ số diện tích dưới đường cong:
- ROC-AUC: Đo lường khả năng phân tách tổng quát giữa hai nhóm sinh viên An toàn và Rủi ro trên toàn bộ các ngưỡng xác suất (giá trị càng gần $1.0$ cho thấy năng lực phân loại tổng thể càng tốt).
- PR-AUC (Chỉ số ưu tiên): Đo lường sự đánh đổi giữa độ chính xác cảnh báo (Precision) và tỷ lệ phát hiện đúng sinh viên gặp khó khăn (Recall). Chỉ số này được đặt làm thước đo cốt lõi vì tập trung trực tiếp vào lớp thiểu số mang rủi ro học tập, phản ánh sát thực tế bài toán cảnh báo sớm hơn so với ROC-AUC vốn dễ bị lạc quan hóa bởi lượng lớn sinh viên học tập bình thường.
<p align="center">
  <img src="./pr_roc_curves_2014.png" alt="Đường cong PR và ROC" width="85%"><br>
  <em>Hình 5: Đường cong PR và ROC trên tập kiểm thử 2014.</em>
</p>

Nhóm đã chọn LightGBM làm artifact phục vụ; bảng trên cho thấy F1 của LightGBM cao nhất trong bốn hàng và Random Forest có recall cao nhất nhưng alert rate cũng cao. **Chưa có phép đo độ trễ suy luận** trong bảng nên không thể dùng tốc độ để chứng minh lựa chọn này. Alert rate 0,656244 của LightGBM tương đương khoảng 65,6% hồ sơ bị gắn cờ ở ngưỡng của phép đo này; đó là tín hiệu nguy cơ quá tải review cần kiểm với năng lực cố vấn, không phải threshold đã được phê duyệt cho vận hành.

### 4.2. Đánh giá thành phần LLM
Chưa có bộ kết quả chấm **provider thật** theo rubric bởi cố vấn hoặc người đánh giá độc lập. Vì vậy không thể báo tỷ lệ Format Compliance, Faithfulness/Groundedness hay Guardrail Pass Rate theo phần trăm. [Rubric dự kiến](../assistant/llm-evaluation.md) yêu cầu kiểm đúng score/cutoff, đối chiếu từng quan sát với evidence, không suy đoán nguyên nhân cá nhân và có review của con người; fallback rule template phải được thống kê riêng với output provider.

| Nội dung đã kiểm bằng mock/unit ở báo cáo 26/11/2026 | Kết quả và phạm vi |
| :--- | :--- |
| Provider lỗi/timeout, JSON sai schema, evidence ID giả, claim sai số hoặc sai scope | Backend từ chối output không hợp lệ và tạo safe fallback trong các ca kiểm thử mục tiêu; không phải phép đo tỷ lệ lỗi ngoài thực tế. |
| Streaming Chat | Buffer → validate → persist → SSE `token`; nội dung LLM bị từ chối không được phát trong các ca test. Đổi lại, người dùng có thể chờ tới khi generation hoàn tất mới thấy nội dung. |
| Hội thoại nhiều lượt | Báo cáo Phase 5 ghi nhận history, student scope cố định, idempotency key và frontend hydration qua test SQLite/mock; khóa thread chỉ trong một process, chưa được kiểm chứng đồng thời nhiều worker/PostgreSQL. |

Nguồn kiểm thử theo thời điểm: [Phase 4](../reports/backend-phase-4-integration-review.md), [Phase 5 AI-02](../reports/backend-phase-5-ai-02.md). Các báo cáo đó không thay thế một đợt đánh giá LLM trực tiếp trên dữ liệu và guidelines được phê duyệt.

Kiểm tra lại ngày 02/12/2026 trên workspace này: `test_assistant_llm.py` **43/43**, `test_assistant_api.py` **52/52**, `test_assistant_streaming.py` **9/9** đều đạt bằng `unittest` với mock/SQLite. Những con số này chỉ chứng minh các ca đã viết trong bộ test, không phải tỷ lệ groundedness của provider thật.

### 4.3. Kiểm thử tích hợp & Xử lý ngoại lệ
| ID | Kịch bản và bằng chứng | Hành vi hiện có | Trạng thái kiểm chứng |
| :--- | :--- | :--- | :--- |
| TC-01 | JSON lỗi, trường bắt buộc thiếu/sai kiểu, body quá lớn | API trả `400 malformed_json`, `422 invalid_request` hoặc `413 payload_too_large` theo loại lỗi, kèm `X-Request-ID`/`request_id`; không tạo side effect cho request bị từ chối. | Có contract và unit tests; không gộp mọi lỗi thành 422. |
| TC-02 | Provider timeout/HTTP error/output sai | Brief/Chat dùng rule template fallback có nhãn; provider request có timeout 30 giây, **không retry tự động**. | PASS trong mock tests ở báo cáo Phase 4; chưa chạy provider thật. |
| TC-03 | DB không khả dụng | `/ready` và `/health` trả 503; request nghiệp vụ báo `database_unavailable`, không trả dữ liệu giả. | Có ca hồi phục local trong [nhật ký tiến độ](../operations/progress.md); chưa diễn tập restore production. |
| TC-04 | Brief review → case decision → intervention → follow-up | Có API/UI và audit; intervention đòi disposition `intervene` nhưng không đòi brief review trước. | Happy path PASS trên SQLite/mock; acceptance “review trước intervention” **chưa đạt** theo [audit Phase 5](../reports/phase-5-advisor-workflow-frontend-audit.md). |
| TC-05 | PostgreSQL, IdP thật, provider thật và kiểm thử tải nhiều request/worker | CI cấu hình PostgreSQL test service; chưa có bằng chứng đo throughput/RAM hay đồng bộ assistant giữa nhiều worker tại mốc báo cáo. | **Chưa nghiệm thu**, không báo PASS. |

CI trong repository chạy Ruff, Python suite với PostgreSQL service và frontend lint/typecheck/unit/build/E2E Playwright dùng mock API. [Audit Phase 5](../reports/phase-5-advisor-workflow-frontend-audit.md) ngày 26/11 ghi backend `164 passed, 6 failed, 8 skipped` và frontend unit `47 passed`, nhưng build/E2E không hoàn tất trong môi trường audit đó. Cấu hình CI hiện tại không tự chứng minh trạng thái của một run mới; cần đính kèm run ID và kết quả sạch trước khi gọi đây là nghiệm thu toàn hệ thống. [Nguồn CI](../../.github/workflows/ci.yml).

Kiểm tra lại ngày 02/12/2026: `test_api.py` **10/10** đạt; frontend `npm run test:unit` **47/47** đạt. Chưa chạy lại toàn bộ CI, PostgreSQL integration, Playwright E2E hoặc load test trong lượt viết báo cáo này. Các log lỗi provider/validator trong `test_assistant_streaming.py` là tình huống cố ý tiêm lỗi và cả bộ test vẫn đạt.

### 4.4. Đối chiếu tiêu chí thành công của PRD

| Tiêu chí PRD | Bằng chứng hiện có | Kết luận ở mốc báo cáo |
| :--- | :--- | :--- |
| Temporal correctness: 100% ca tiêm future/target bị chặn | Có cutoff/schema validation và test dữ liệu; feature `assess_cma_avg_score` vẫn thiếu thời điểm công bố điểm trong OULAD. | **Chưa chứng minh đạt 100%** hoặc đáp ứng ASM-02 về availability; cần bộ ca tiêm lỗi hoàn chỉnh và chính sách loại feature chưa xác minh. |
| ML quality và robustness trên cùng protocol | Mục 4.1 và model card có số liệu bốn model, nhưng khác nhau và chưa gắn chắc với artifact phục vụ. | **Cần đối soát run/dataset/artifact** trước khi kết luận so sánh baseline, slice theo học phần/kỳ và khả năng tổng quát hóa. |
| Alert workload và false negatives | Bảng 4.1 có recall, precision, alert rate; API có danh sách ưu tiên. | **Chưa có** Precision@K/Recall@K, phân tích missed cases và khảo sát năng lực review của cố vấn. |
| LLM groundedness và tính hữu ích | Mock/unit kiểm schema, citation và fallback; rubric trong `docs/assistant/llm-evaluation.md`. | **Chưa có** đánh giá provider thật/brief bởi người chấm theo Common Advisor Guidelines đã chốt. |
| Human oversight: 100% đề xuất trước khi thực hiện | Code không tự gửi thông báo/can thiệp; case decision và intervention là thao tác API của advisor. | **Chưa nghiệm thu 100% end-to-end**; workflow chưa buộc brief review trước `intervene`, và chưa có thử nghiệm với cố vấn thật. |
| Privacy/fairness và phân quyền | Backend có role/audit, nhưng prediction/cohort dùng chung cho advisor; BFF còn token local và thiếu same-origin gate. | **Chưa đạt ranh giới production**; cần scope advisor, kiểm quyền truy cập chéo và báo cáo sai lệch hiệu năng theo nhóm phù hợp. |
| Reliability, performance, product value | Có health/fallback, CI và unit/mock tests; runbook đề xuất SLO/backup. | **Chưa đo** p50/p95 brief với provider thật, chi phí token, throughput, thời gian cố vấn có/không có AI hoặc hiệu quả can thiệp thực tế. |

Kết luận này đối chiếu [PRD mục 4–6](../PRD.md), [model card](../data-ml/model-card.md), [audit frontend](../reports/phase-5-advisor-workflow-frontend-audit.md) và [runbook](../operations/runbook.md); “chưa có bằng chứng” không đồng nghĩa đã thử và thất bại.

---

## 5. Deployment & Operations

### 5.1. Kiến trúc triển khai
`compose.yaml` định nghĩa bốn service: PostgreSQL 17 (`postgres`), job bootstrap/Alembic (`migrate`), Flask API (`backend`) và Next.js (`web`). `migrate` đợi DB healthy; backend đợi migration hoàn tất; web đợi backend `/ready`. Host local mở cổng 3000, 5000 và PostgreSQL 5433 trên `127.0.0.1`; service giao tiếp nội bộ qua mạng Compose. Dữ liệu PostgreSQL nằm trong named volume; thư mục `data/` và `artifacts/` được mount vào backend. Đây là cấu hình **local/pilot một host**, chưa có đặc tả máy/cloud, sizing tải hoặc môi trường production đã nghiệm thu. [Nguồn: Compose](../../compose.yaml), [runbook](../operations/runbook.md).

`.env.example` là mẫu cấu hình; `.env` và secret thật không đưa vào Git. Compose yêu cầu tên DB, mật khẩu migration/runtime độc lập, môi trường, auth mode và `AUTH_URL`. Token mode chỉ dùng local/dev; OIDC cần issuer, audience, JWKS, client credentials, HTTPS và provision subject. LLM mặc định `none`; muốn gọi provider cần API key/model và các cờ phê duyệt. Runtime DB dùng role giới hạn, migration chạy bằng role riêng. Chưa có secret manager, TLS ingress hay IdP thật được xác minh cho production. Flask development server trong Compose không phù hợp nhiều người dùng; assistant còn dùng khóa thread trong một process. [Nguồn: hướng dẫn vận hành](../operations/runbook.md), [trạng thái](../operations/progress.md).

### 5.2. Khả năng tái lập (Reproducibility)
* **Mã nguồn và môi trường:** Git giữ code, `pyproject.toml` khai báo dependency Python, `src/web/package-lock.json` khóa gói npm và hai Dockerfile đóng gói backend/web. CI dùng Python 3.10, Node 20 và PostgreSQL 17. Repository không có `requirements.txt` làm nguồn cài đặt chính; không khẳng định mọi môi trường/ảnh Docker đã được khóa theo digest.
* **Dữ liệu và prediction:** `import-oulad` ghi fingerprint/version, checksum và số hàng; `prepare` tạo CSV/manifest ngày 27; `batch-predict` kiểm manifest/schema và lưu run, snapshot, model version, prediction, evidence cùng liên kết nguồn. Chạy lại cùng model/dataset được thiết kế idempotent. Báo cáo `drift_report.json` được tạo cùng snapshot. [Nguồn: rà soát ingestion](../data-ml/data-ingestion-review.md), [runbook](../operations/runbook.md).
* **Artifact và kết quả nghiên cứu:** Đường phục vụ chỉ dùng `src/learnguard/model_pipeline.joblib`; các `.pkl` trong `artifacts/models/legacy/` là artifact nghiên cứu, không được CLI tự tải hoặc tự promote. `model-card.md` lưu metric do nhóm cung cấp và nói rõ chưa tái chạy độc lập hoặc gắn chắc metric đó với `.joblib`. Seed 42 trong notebook/đánh giá không đồng nghĩa mọi bước vận hành có một global seed. [Nguồn: artifact](../data-ml/pretrained-models.md), [model card](../data-ml/model-card.md).

### 5.3. Giám sát & Xử lý sự cố (Monitoring & Incident Handling)
* **Quan sát hiện có:** `/live` kiểm tra process; `/ready` và `/health` kiểm tra DB/schema; admin `/api/v1/metrics` trả số tổng hợp, fallback rate và p50/p95 latency. Log request dùng request ID và metadata tối thiểu. `prepare` ghi `drift_report.json` với `OK`/`WARN`/`INVESTIGATE` hoặc trạng thái chưa đủ mẫu. Metrics hiện không phải time series/alert tự động; Compose không cấu hình Prometheus/Grafana hay giám sát CPU/RAM chuyên dụng. [Nguồn: runbook](../operations/runbook.md), [Ops plan](../operations/LEARNGUARD_OPS_PLAN_V2.md).
* **Xử lý lỗi:** DB lỗi làm readiness 503; batch lỗi schema/artifact dừng thay vì tạo score mới. Provider LLM lỗi chuyển rule template có nhãn, không chuyển sang một mô hình ML nhẹ khác. `restart: unless-stopped` áp dụng cho backend/web trong Compose nhưng không thay thế khôi phục dữ liệu. Drift `INVESTIGATE` cần người phụ trách xét trước khi công bố score mới; không tự retrain/promote. [Nguồn: runbook](../operations/runbook.md).
* **Backup và phục hồi:** Runbook có lệnh backup/restore SQLite local và phương án `pg_dump`/`pg_restore` PostgreSQL, kiểm revision/counts/FK và smoke test. Chưa có lịch backup, retention, bản sao off-host, cảnh báo hay diễn tập restore trên đích production được xác minh. RPO 24 giờ/RTO 4 giờ trong runbook là **đề xuất pilot**, chưa phải SLO đã đạt.

---

## 6. Discussion

### 6.1. Kết quả đạt được
- Hệ thống đã có đường batch OULAD tại ngày 27 với **33 feature**, manifest/checksum, một artifact LightGBM và API truy prediction/evidence. Nhật ký cũ ghi một lần tạo **27.553** hồ sơ từ OULAD thật; con số này thuộc mốc dữ liệu/kiểm chứng đó, không phải số lượng dữ liệu luôn có ở mọi lần triển khai. [Nguồn: tiến độ](../operations/progress.md), [data dictionary](../data-ml/data-dictionary.md).
- Đường cố vấn có Dashboard, brief/review, case decision, intervention/follow-up và assistant nhiều lượt. Kiểm tra mục tiêu ngày 02/12/2026 đạt **43/43** test LLM, **52/52** assistant API, **9/9** streaming, **10/10** API và **47/47** frontend unit; đây là kết quả mock/SQLite/unit, chưa phải nghiệm thu end-to-end trên production.
- Compose gồm **4 service** (`postgres`, `migrate`, `backend`, `web`) và CI kiểm Python, PostgreSQL test service, frontend build/E2E mock theo cấu hình. Trạng thái chạy ổn định, backup/restore, IdP và LLM provider thật trên môi trường đích vẫn cần bằng chứng riêng. [Nguồn: Compose](../../compose.yaml), [CI](../../.github/workflows/ci.yml), [runbook](../operations/runbook.md).

### 6.2. Hạn chế & Các đánh đổi kỹ thuật (Trade-offs)
* **Cảnh báo sớm vs. tải review:** điểm và threshold có thể đưa nhiều hồ sơ vào danh sách ưu tiên. Alert rate trong bảng 4.1 cao, trong khi PRD yêu cầu phân tích false negatives, Precision@K/Recall@K và thời gian cố vấn xử lý; chưa có phép đo để chốt ngưỡng vận hành. Feature điểm CMA còn nguy cơ được công bố sau cutoff dù bài nộp trước ngày 27.
* **Grounding vs. độ trễ/chi phí:** backend buffer, kiểm tra và lưu phản hồi trước khi phát SSE nên giảm nguy cơ lộ output chưa được kiểm, nhưng tăng thời gian chờ thấy câu trả lời. History được giới hạn theo token ước lượng; prompt/rule validator không chứng minh mọi claim ngôn ngữ tự nhiên. Không có đo p50/p95 hay chi phí provider thật theo rubric của PRD.
* **Phát triển nhanh vs. ranh giới production:** SQLite và shared token thuận tiện cho local/test, PostgreSQL và OIDC đã có đường cấu hình. BFF session/origin chưa bảo đảm trong code, advisor chưa được scope theo cohort, khóa assistant chỉ trong một process. Do đó không thể suy từ demo local ra an toàn và tính nhất quán của triển khai nhiều người dùng.

### 6.3. Hướng cải thiện tiếp theo
1. **Chốt dữ liệu và đánh giá ML:** xác minh thời điểm công bố điểm hoặc loại feature không chứng minh được availability; chạy bộ test future/target injection theo tiêu chí 100% của PRD. Tái lập baseline và candidate trên cùng dataset/split/artifact hash, báo confusion matrix, false negatives, Precision@K/Recall@K, slice/fairness và workload theo threshold. Chỉ promote artifact sau khi review, không tự retrain khi PSI báo drift.
2. **Hoàn thiện Human-in-the-Loop và quyền truy cập:** xác định có bắt buộc review brief trước case decision hay không, cưỡng chế quy tắc ở backend nếu được chốt; thêm scope advisor→cohort/enrollment và session/origin gate ở BFF. Kiểm thử hai advisor truy cập chéo và toàn bộ đường từ đề xuất đến thao tác thực hiện.
3. **Đánh giá LLM và giá trị người dùng:** chốt Common Advisor Guidelines, chạy provider thật trên bộ ca synthetic/được phép chia sẻ, chấm format/grounding/safety/usefulness bằng rubric và tách kết quả fallback. Đo p50/p95, token/cost và thời gian cố vấn đánh giá cùng tập hồ sơ khi có/không có AI.
4. **Diễn tập vận hành:** chạy full CI với PostgreSQL và Playwright, đo tải nhiều worker, bổ sung đồng bộ assistant liên process, thử `pg_dump`/restore, cảnh báo và rollback trên môi trường staging trước pilot.
