# BÁO CÁO DỰ ÁN: MLOPSLEARNGUARD
> **Nhóm thực hiện:** Group 03  
> **Giảng viên hướng dẫn:** [Điền tên Giảng viên]  
> **Ngày cập nhật báo cáo:** 02/12/2026<br>
> **Mã nguồn:** [HungNguyencdr/MLOpsLearnGuard](https://github.com/HungNguyencdr/MLOpsLearnGuard), nhánh `FinalReport` tại `55e64ae` (mốc đối chiếu nội dung)
---

## Tóm tắt điều hành (Executive Summary)
LearnGuard hỗ trợ cố vấn học tập nhận diện sớm nguy cơ không hoàn thành học phần từ OULAD tại mốc ngày 27. Pipeline ngoại tuyến tạo snapshot 33 đặc trưng, chạy một artifact LightGBM và lưu điểm cùng bằng chứng SHAP; Flask API và Next.js trình bày hồ sơ, hỗ trợ Advisor Brief, hội thoại và quyết định của cố vấn. PostgreSQL là kho dữ liệu trong Docker Compose, SQLite phục vụ phát triển cục bộ. Báo cáo thực nghiệm ML nằm ở mục 4.1 nhưng chưa chứng minh chất lượng của artifact `.joblib` đang phục vụ. CI đã được cấu hình; chưa có bằng chứng nghiệm thu triển khai nhiều người dùng, provider LLM thật hay hiệu quả can thiệp ngoài thực địa. [Nguồn: kiến trúc](../architecture/system-design.md), [trạng thái](../operations/progress.md), [model card](../data-ml/model-card.md).

---

## 1. Problem & Requirements

### 1.1. Bối cảnh & Phát biểu bài toán
Trong các khóa học trực tuyến quy mô lớn, giảng viên và cố vấn học tập thường gặp khó khăn trong việc nhận diện sớm sinh viên có nguy cơ trượt hoặc bỏ học để can thiệp kịp thời. MLOpsLearnGuard giải quyết bài toán dự báo sớm rủi ro học tập theo kiến trúc Human-in-the-Loop:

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

### 1.3. Yêu cầu hệ thống
Các yêu cầu FR-01–09 được giữ theo [Technical Design Revised](../reference/LEARNGUARD_SYSTEM_ARCHITECTURE_TECHNICAL_DESIGN_REVISED.md#21-functional-requirements-fr-01--fr-09). Tài liệu thiết kế không ấn định tỷ lệ pass hay SLO số học cho từng FR; cột cuối nêu tiêu chí có thể kiểm tra, không phải kết quả đã đạt.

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

Yêu cầu phi chức năng gồm khả năng tái lập, an toàn dữ liệu và kiểm thử lỗi. Repository có checksum SHA-256, dataset/model manifest, báo cáo PSI và CI cho Python/Next.js. Đây là **cơ chế đã có trong code**, không phải bằng chứng CI luôn đạt 100% hay SLO đã được đo. [Nguồn: runbook](../operations/runbook.md), [CI](../../.github/workflows/ci.yml).

## 2. System Architecture & Design

### 2.1. Kiến trúc tổng thể (End-to-End Architecture)
```mermaid
flowchart LR
  Raw[OULAD CSV] --> CLI[CLI: import-oulad / prepare / batch-predict]
  CLI --> Artifact[model_pipeline.joblib]
  CLI --> DB[(PostgreSQL: oulad + system)]
  Advisor[Cố vấn] --> Web[Next.js: Dashboard / hồ sơ / Assistant]
  Web --> API[Flask API: xác thực / workflow / audit]
  API <--> DB
  API --> Provider[LLM provider khi được phê duyệt]
  API --> Fallback[Rule template fallback]
```
*Hình 1: Hai đường xử lý của bản triển khai trong repository.*

- Đường ngoại tuyến nhập OULAD, tạo snapshot ngày 27 và manifest, chạy artifact đóng gói rồi lưu prediction, evidence và provenance vào PostgreSQL. Mở hồ sơ qua HTTP **không** chạy lại suy luận ML.
- Đường trực tuyến đi từ trình duyệt qua Next.js/BFF đến Flask; Flask đọc kết quả đã lưu, kiểm tra role và ghi review, quyết định ca, follow-up cùng audit.
- Advisor Brief và assistant chỉ gọi provider ngoài khi cấu hình/approval hợp lệ; lỗi hoặc output không đạt guardrail chuyển sang rule template có nhãn. Cố vấn là người quyết định can thiệp.
- Compose khởi động `postgres` → `migrate` → `backend` → `web`. SQLite là đường phát triển cục bộ. [Nguồn: thiết kế hệ thống](../architecture/system-design.md), [Compose](../../compose.yaml).

### 2.2. Phân rã thành phần (Component Breakdown)
| Thành phần | Vai trò và hiện trạng |
| :--- | :--- |
| Data & Feature Pipeline | Python CLI `import-oulad`/`prepare`; `postgres_data.py` và `data.py` tạo 33 feature ngày 27, `features_day27.csv`, `data_manifest.json` và `drift_report.json`. |
| ML batch serving | `ml_service.py` nạp một `model_pipeline.joblib` để chấm batch và tạo SHAP evidence; **không** có REST/gRPC ML service riêng. Flask chỉ đọc prediction đã lưu. |
| Web và Core API | Next.js 16/React 19 trình bày Dashboard, hồ sơ và assistant; Flask xử lý hợp đồng `/api/v1`, phân quyền, workflow và audit. |
| LLM orchestration | `assistant_context.py` dựng context/prompt từ prediction/evidence đã xác minh; `advisor.py` điều phối provider OpenAI, Gemini, Claude hoặc endpoint tương thích. Guardrail kiểm tra một tập claim, citation và output; không có RAG/index tìm kiếm tài liệu. |
| Storage & monitoring | PostgreSQL 17 trong Compose, SQLite local; Alembic quản lý schema. Manifest/checksum SHA-256 và bảng provenance hỗ trợ truy vết; `prepare` ghi PSI drift report; `/live`, `/ready`, `/health` và admin `/api/v1/metrics` hỗ trợ quan sát tối thiểu. |

[Nguồn: ánh xạ module](../architecture/modules/README.md), [hợp đồng API](../contracts/api-contracts.md), [runbook](../operations/runbook.md).

### 2.3. Các quyết định thiết kế trọng tâm (Architectural Decisions)
| Hạng mục | Phương án lựa chọn | Phương án thay thế | Lý do đánh đổi (Trade-off) |
| :--- | :--- | :--- | :--- |
| ML ngoại tuyến + LLM theo yêu cầu | Batch inference có thể truy vết; LLM chỉ diễn đạt evidence và hỗ trợ cố vấn. | LLM tự tạo score hoặc suy luận ML mỗi lần mở trang. | Phân tách score khỏi văn bản sinh, tránh điểm dự báo thay đổi theo provider; đổi lại dữ liệu mới cần chạy batch. |
| Next.js BFF + Flask API | Giao diện web tách khỏi API nghiệp vụ; PostgreSQL là kho dùng chung. | Streamlit trong sơ đồ thiết kế ban đầu. | Dễ tổ chức UI và API theo vai trò; cần duy trì contract hai phía và kiểm soát xác thực BFF. |
| PostgreSQL cho Compose, SQLite cho local | Migration/role/audit cho đường triển khai; SQLite giúp test/dev nhanh. | Một DB duy nhất cho mọi môi trường. | Có đường thử cục bộ, nhưng parity giữa SQLite và PostgreSQL phải kiểm bằng integration test. |
| Rule fallback và human review | Khi provider lỗi hoặc output không hợp lệ, lưu trạng thái fallback; cố vấn review trước khi sử dụng. | Tự động dùng nguyên văn LLM output. | Giảm nguy cơ claim sai; tăng độ trễ do phải buffer/validate và vẫn cần đánh giá thủ công. |

Các quyết định và giới hạn được ghi trong [ADR](../architecture/adr/README.md). Hiện backend kiểm tra role nhưng các tài nguyên prediction/cohort dùng chung cho advisor; chưa có phân quyền theo assignment sinh viên. BFF vẫn dùng token cấu hình ở server và chưa chứng minh session/origin gate trong code. Đây là khoảng cách cần giải quyết trước môi trường nhiều người dùng, theo [audit frontend](../reports/phase-5-advisor-workflow-frontend-audit.md) và `src/web/src/auth.ts`.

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

![Phân phối đặc trưng hành vi trọng yếu](/docs/Group03_Report/feature_distributions.png)
*Hình X: Phân phối xác suất của 3 đặc trưng hành vi trọng yếu xét theo nhãn mục tiêu (hàng trên) và theo niên khóa 2013–2014 (hàng dưới).*

Kết quả trực quan hóa trên Hình X cung cấp hai luận cứ thực nghiệm quan trọng cho việc thiết kế mô hình:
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
*Hình 2: Luồng đọc hồ sơ và tạo brief; prediction được tạo trước đó bằng batch CLI.*

Backend có endpoint cohort, prediction/evidence, brief/review, case decision, intervention/follow-up và assistant thread/message/feedback. Review brief và case decision là hai luồng ghi nhận riêng; intervention chỉ yêu cầu một case decision `intervene`, **hiện chưa bắt buộc có brief đã review**. Assistant thread có scope theo actor, còn cohort/prediction dùng chung cho advisor/admin theo contract hiện tại. Các giới hạn này quan trọng khi diễn giải mức độ hoàn thiện của Human-in-the-Loop và phân quyền. [Nguồn: API contract](../contracts/api-contracts.md), [audit workflow](../reports/phase-5-advisor-workflow-frontend-audit.md).

---

## 4. Evaluation & Testing

Mục 4.1 giữ nguyên số liệu thực nghiệm ML do nhóm cung cấp. Các mục 4.2–4.3 phân biệt kết quả unit/mock, báo cáo audit theo thời điểm và những phép đo chưa thực hiện; không suy ra hiệu năng production từ test fixture.

### 4.1. Kết quả thực nghiệm mô hình ML
Quy trình huấn luyện và đánh giá thực nghiệm theo dòng thời gian (từ khóa 2013 dự báo cho khóa 2014) được thực hiện đồng bộ cho cả 4 mô hình qua 3 bước:
- Tinh chỉnh siêu tham số (Grid Search trên dữ liệu 2013): Sử dụng phương pháp tìm kiếm lưới kết hợp kiểm định chéo theo nhóm sinh viên (GroupKFold, $k=3$) hoàn toàn trên dữ liệu năm 2013 để tìm ra bộ cấu hình tối ưu nhất cho từng mô hình mà không gây rò rỉ dữ liệu.
- Tìm ngưỡng cảnh báo tối ưu (trên dữ liệu 2013): Tách riêng 15% dữ liệu năm 2013 để thử nghiệm và chọn ra mức ngưỡng xác suất mang lại sự cân bằng tốt nhất giữa độ phủ và độ chính xác (tối đa hóa chỉ số F1-Score), đảm bảo không làm lộ thông tin từ tập kiểm thử năm 2014.
- Huấn luyện chính thức và kiểm thử (2013 $\rightarrow$ 2014): Huấn luyện lại mô hình trên toàn bộ dữ liệu năm 2013 để tận dụng tối đa thông tin quá khứ, sau đó áp dụng mức ngưỡng vừa tìm được để đánh giá hiệu năng dự báo thực tế trên dữ liệu sinh viên năm 2014.

Bảng dưới đây trình bày lại kết quả của việc huấn luyện trên.
| Mô hình | PR-AUC | ROC-AUC | Precision | Recall | F1 | Alert_Rate | Độ trễ suy luận (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Logistic Regression | 0.663592 | 0.716457 | 0.574427 | 0.739451 | 0.646576 | 0.566126 | [xx] |
| Random Forest | 0.703617 | 0.744601 | 0.516621 | **0.900578** | 0.656587 | 0.766635 | [xx] |
| XGBoost | 0.709697 | 0.748422 | 0.557796 | 0.823555 | 0.665111 | 0.649317 | [xx] |
| **LightGBM** | **0.707931** | **0.748081** | **0.558493** | **0.833382** | **0.668793** | **0.656244** | **[xx]** |

Tập dữ liệu kiểm thử năm 2014 được dùng để đánh giá và lập ma trận nhầm lẫn cho cả 4 mô hình:

<p align="center">
  <img src="./confusion_matrices_2014.png" alt="Ma trận nhầm lẫn" width="85%"><br>
  <em>Hình 3: Ma trận nhầm lẫn trên tập kiểm thử.</em>
</p>

Để đánh giá năng lực xếp hạng rủi ro một cách toàn diện mà không bị phụ thuộc vào một ngưỡng quyết định cố định, nghiên cứu sử dụng hai chỉ số diện tích dưới đường cong:
- ROC-AUC: Đo lường khả năng phân tách tổng quát giữa hai nhóm sinh viên An toàn và Rủi ro trên toàn bộ các ngưỡng xác suất (giá trị càng gần $1.0$ cho thấy năng lực phân loại tổng thể càng tốt).
- PR-AUC (Chỉ số ưu tiên): Đo lường sự đánh đổi giữa độ chính xác cảnh báo (Precision) và tỷ lệ phát hiện đúng sinh viên gặp khó khăn (Recall). Chỉ số này được đặt làm thước đo cốt lõi vì tập trung trực tiếp vào lớp thiểu số mang rủi ro học tập, phản ánh sát thực tế bài toán cảnh báo sớm hơn so với ROC-AUC vốn dễ bị lạc quan hóa bởi lượng lớn sinh viên học tập bình thường.
<p align="center">
  <img src="/docs/Group03_Report/pr_roc_curves_2014.png" alt="Đường cong PR và ROC" width="85%"><br>
  <em>Hình 4: Đường cong PR và ROC trên tập kiểm thử 2014.</em>
</p>

Từ các kết quả thực nghiệm kết hợp với yêu cầu vận hành thực tế, nhóm thống nhất lựa chọn LightGBM làm mô hình lõi nhờ tốc độ suy luận nhanh chóng cùng các chỉ số đánh giá cân bằng. Dù Random Forest cũng là một ứng viên đáng chú ý với tỷ lệ phát hiện rủi ro (Recall) đạt mức cao nhất (~0.90), mô hình này không được ưu tiên triển khai do tốc độ phản hồi chậm hơn LightGBM và tỷ lệ gắn cờ (Alert Rate) quá cao, dễ gây quá tải thông tin cho giảng viên khi sử dụng hệ thống.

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
<!-- AI_PROMPT: Đối chiếu ngắn gọn kết quả thực tế với các mục tiêu ở Mục 1 trong 3 gạch đầu dòng kèm con số cụ thể. -->

### 6.2. Hạn chế & Các đánh đổi kỹ thuật (Trade-offs)
* **Độ chính xác vs. Độ trễ:** [Phân tích sự đánh đổi khi kết hợp nhiều tầng kiểm tra]
* **Chất lượng suy luận LLM vs. Chi phí vận hành:** [Phân tích giới hạn token và chi phí API]

### 6.3. Hướng cải thiện tiếp theo
1. **Tối ưu hóa mô hình:** [Ví dụ: Quantization / Distillation để giảm độ trễ]
2. **Tự động hóa MLOps:** [Ví dụ: Bổ sung pipeline CI/CD tự động huấn luyện lại khi phát hiện Data Drift]
