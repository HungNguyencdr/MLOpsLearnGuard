# BÁO CÁO DỰ ÁN: MLOPSLEARNGUARD
> **Nhóm thực hiện:** Group 03  
> **Giảng viên hướng dẫn:** [Điền tên Giảng viên]  
> **Ngày hoàn thành:** Tháng 11/2026  
> **Đường dẫn tới dự án:** (... link ...)
---

## Tóm tắt điều hành (Executive Summary)
<!-- AI_PROMPT: Viết 1 đoạn văn ngắn (tối đa 120 từ) tóm tắt bài toán cốt lõi của MLOpsLearnGuard, kiến trúc kết hợp ML + LLM, kết quả thực nghiệm nổi bật nhất và trạng thái triển khai. Không dùng từ ngữ quảng cáo sáo rỗng. -->

[CẦN DUYỆT] *Nội dung tóm tắt dự án sẽ được điền tại đây...*

---

## 1. Problem & Requirements

### 1.1. Bối cảnh & Phát biểu bài toán
Trong các khóa học trực tuyến quy mô lớn, giảng viên và cố vấn học tập thường gặp khó khăn trong việc nhận diện sớm sinh viên có nguy cơ trượt hoặc bỏ học để can thiệp kịp thời. MLOpsLearnGuard giải quyết bài toán dự báo sớm rủi ro học tập theo kiến trúc Human-in-the-Loop:

- Đầu vào: Dữ liệu nhân khẩu học tĩnh, lịch sử tương tác học liệu (VLE clicks) và kết quả các bài kiểm thu thập trong 28 ngày đầu tiên từ bộ dữ liệu OULAD.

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
- Ghi nhận quyết định, phản hồi của cố vấn và theo dõi chất lượng dữ liệu, mô hình và hệ thống.

Ngoài phạm vi (Out-of-Scope):
- Tự động quyết định biện pháp can thiệp, tự động gửi cảnh báo cho sinh viên khi chưa có phê duyệt của con người, hoặc thực hiện chấm điểm/kỷ luật học vụ.
- Đánh giá tâm lý, phẩm chất cá nhân hoặc thu thập dữ liệu nhạy cảm không cần thiết.
- Tích hợp bắt buộc vào hệ thống LMS thương mại thực tế hay chứng minh hiệu quả giảm tỷ lệ bỏ học dài hạn ngoài môi trường thực địa.

### 1.3. Yêu cầu hệ thống
<!-- AI_PROMPT: Điền các chỉ số cụ thể từ tài liệu thiết kế dự án vào bảng dưới đây. -->

| Mã YC | Mô tả yêu cầu | Chỉ tiêu đo lường (Target) |
| :--- | :--- | :--- |
| FR&#8209;01 | Tiếp nhận dữ liệu OULAD, tích hợp đa bảng và trích xuất đặc trưng tại mốc thời gian xác định. | [...] |
| FR-02 | Data pipeline phải kiểm soát thời điểm xuất hiện của features và ngăn dữ liệu tương lai hoặc thông tin nhãn lọt vào input của mô hình. | [...] |
| FR-03 | Sử dụng mô hình ML tự huấn luyện để dự báo nguy cơ, cung cấp risk score và thông tin phiên bản mô hình. | [...] |
| FR-04 | Cung cấp Dashboard hiển thị danh sách sinh viên, kết quả dự báo, các chỉ số học tập quan trọng và hỗ trợ ưu tiên trường hợp cần xem xét. | [...] |
| FR-05 | Hiển thị những tín hiệu liên quan đến dự đoán và mức độ không chắc chắn phù hợp; không trình bày dự đoán như kết luận chắc chắn về sinh viên. | [...] |
| FR-06 | Sử dụng LLM để tạo Advisor Brief dựa trên dữ liệu học tập và hướng dẫn hỗ trợ, có khả năng đối chiếu các nhận định với dữ liệu nguồn. | [...] |
| FR-07 | Cố vấn có thể xem, chỉnh sửa, chấp nhận hoặc từ chối Advisor Brief/đề xuất hỗ trợ; hệ thống ghi nhận quyết định và phản hồi. | [...] |
| FR-08 | Xử lý các tình huống dữ liệu không đủ, dự báo không đáng tin cậy hoặc LLM/API không khả dụng mà không tự đưa ra kết luận hay hành động bất lợi cho sinh viên. | [...] |
| FR-09 | Ghi nhận dữ liệu/phiên bản model/cấu hình liên quan, kết quả dự báo, các thao tác của cố vấn và trạng thái lỗi để phục vụ kiểm thử, truy vết và giám sát; có cơ chế kiểm soát truy cập. | [...] |

Bên cạnh các yêu cầu chức năng cốt lõi trên, hệ thống được thiết kế để đảm bảo các tiêu chuẩn kỹ thuật (phi chức năng) về tính tái lập (Reproducibility) thông qua khóa phiên bản dữ liệu, cố định hạt giống ngẫu nhiên (seed = 42), kiểm tra toàn vẹn bằng mã băm SHA-256, giám sát độ trôi dữ liệu tự động (PSI) và kiểm thử tích hợp liên tục (CI đạt 100% test pass).

## 2. System Architecture & Design

### 2.1. Kiến trúc tổng thể (End-to-End Architecture)
<!-- AI_PROMPT: Mô tả luồng dữ liệu qua sơ đồ bên dưới trong 3-4 gạch đầu dòng ngắn gọn. -->

![Kiến trúc tổng thể hệ thống](./images/system_architecture.png)
*Hình 1: Kiến trúc tổng thể và luồng xử lý dữ liệu của MLOpsLearnGuard.*

### 2.2. Phân rã thành phần (Component Breakdown)
* **Data & Feature Pipeline:** [Vai trò & công nghệ]
* **ML Inference Service:** [Vai trò & giao thức giao tiếp REST/gRPC]
* **LLM Orchestration Layer:** [Vai trò, cơ chế RAG/Prompt/Guardrails]
* **Storage & Monitoring:** [Database, PostgreSQL, JSON Manifests (SHA-256), Automated PSI Drift Report]

### 2.3. Các quyết định thiết kế trọng tâm (Architectural Decisions)
| Hạng mục | Phương án lựa chọn | Phương án thay thế | Lý do đánh đổi (Trade-off) |
| :--- | :--- | :--- | :--- |
| **Kiến trúc mô hình** | [Ví dụ: Kết hợp ML nhẹ + LLM] | [Chỉ dùng LLM lớn] | [Giảm chi phí token, tăng tốc độ phản hồi] |
| **Triển khai dịch vụ** | [Ví dụ: FastAPI + Docker] | [Monolithic script] | [Dễ mở rộng, cô lập môi trường] |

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

Ý tưởng cốt lõi của bước **tiền xử lý dữ liệu** và **trích chọn đặc trưng** là tái hiện lại bức tranh toàn cảnh về hành vi và mức độ sẵn sàng học tập của từng sinh viên chỉ dựa trên những dữ liệu hợp lệ tính đến hết tuần thứ 4 (28 ngày đầu tiên của học phần), tuyệt đối ngăn chặn tình trạng rò rỉ thông tin từ tương lai (chi tiết cách xử lý đang nằm trong /kaggle/ouladdataminer.ipynb). Quy trình được tổ chức thành bốn bước mạch lạc:
- *Xác định đối tượng dự báo và gán nhãn mục tiêu*: Từ hồ sơ đăng ký `student_reg` và thông tin sinh viên `student_info`, hệ thống chỉ giữ lại những sinh viên vẫn còn theo học tại thời điểm ngày thứ 28 (loại bỏ các trường hợp đã rút môn sớm trước mốc này). Kết quả cuối kỳ được quy đổi thành nhãn nhị phân: Rủi ro (trượt hoặc bỏ học sau mốc dự báo) và An toàn (qua môn), đồng thời loại bỏ hoàn toàn cột kết quả gốc khỏi tập dữ liệu huấn luyện.
- *Khắc họa mức độ tương tác trên hệ thống học tập ảo* (`student_vle` và `vle`): Toàn bộ nhật ký truy cập của sinh viên trong 28 ngày đầu được tổng hợp thành hai nhóm tín hiệu hành vi: mức độ chuyên cần tổng quát (tổng số lượt nhấp chuột, số ngày thực tế có hoạt động, số lượng tài nguyên khác nhau đã mở) và mức độ tương tác phân tách theo từng loại hình hoạt động học tập cụ thể (như diễn đàn, bài giảng, trắc nghiệm, tài liệu tham khảo...).
- *Đánh giá kỷ luật và năng lực học tập sớm* (`student_assessment` và `assessments`): Hệ thống thống kê lịch sử nộp bài trong 4 tuần đầu qua số lượng bài đã nộp và mức độ trễ hạn trung bình. Đặc biệt, để tránh rò rỉ dữ liệu do độ trễ trong khâu chấm bài thủ công của giảng viên, điểm số đầu vào chỉ ghi nhận từ các bài kiểm tra chấm tự động bằng máy (CMA) và loại bỏ điểm của các bài chấm tay (TMA).
- *Hợp nhất và chuẩn hóa dữ liệu đầu ra*: Ba nhóm thông tin trên được ghép nối chặt chẽ theo từng sinh viên – học phần – kỳ mở lớp, điền giá trị mặc định cho những trường hợp chưa phát sinh tương tác hoặc chưa có bài nộp trong giai đoạn đầu, và kiểm tra tính duy nhất của từng bản ghi trước khi đưa vào huấn luyện.

Sau khi hoàn tất quy trình xử lý trên, tập dữ liệu thu được các thông số tổng hợp sau:
- Tổng số bản thể (số sinh viên theo học thực) hợp lệ đưa vào dự báo: 27553 bản ghi.
- Tỷ lệ phân bố nhãn mục tiêu: Nhóm An toàn (0) chiếm 55.8378% và nhóm Rủi ro (1) chiếm 44.1622%.
- Quy mô đặc trưng tương tác LMS: Tạo mới 21 đặc trưng hành vi từ dữ liệu của 27886 sinh viên có phát sinh tương tác trong 28 ngày đầu.
- Dữ liệu đánh giá bài tập sớm: Ghi nhận 20114 sinh viên có lịch sử nộp bài hợp lệ trong giai đoạn này.
- Kích thước tập dữ liệu hợp nhất cuối cùng: Gồm 27553 dòng và 37 cột đặc trưng sẵn sàng cho bước huấn luyện mô hình.

Trong tổng số 37 đặc trưng sau bước tiền xử lý, nhóm nghiên cứu tập trung khảo sát sâu 3 đặc trưng đại diện cho các chiều cạnh hành vi học tập sớm của sinh viên trong 28 ngày đầu tiên, bao gồm: `vle_total_clicks` (phản ánh tổng cường độ tương tác trên hệ thống LMS), `vle_active_days` (đo lường tính chuyên cần và mức độ duy trì nhịp độ học tập), và `assess_cma_avg_score` (đánh giá năng lực tiếp thu thực tế thông qua điểm trung bình các bài kiểm tra chấm tự động). Đây là các tín hiệu động phản ánh trực tiếp nỗ lực và kết quả học tập hiện thời của người học, mang giá trị phân loại cao hơn so với các thuộc tính nhân khẩu học tĩnh.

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

Từ phân tích đối chiếu trên, nhóm quyết định lựa chọn chiến lược kết hợp **Temporal Split** và **GroupKFold** cho quá trình huấn luyện và kiểm thử chính thức nhằm ưu tiên tính trung thực thực tế và ngăn chặn triệt để rò rỉ dữ liệu.
### 3.2. Thành phần LLM & Tích hợp Guardrails
<!-- AI_PROMPT: Giải thích cách kết nối đầu ra của ML vào ngữ cảnh của LLM, kỹ thuật Prompting và cơ chế kiểm soát định dạng đầu ra (Structured Output / Guardrails). -->

### 3.3. Tích hợp hệ thống
![Biểu đồ tuần tự xử lý yêu cầu](./images/sequence_diagram.png)
*Hình 2: Luồng xử lý một yêu cầu từ Client đến khi trả kết quả.*

---

## 4. Evaluation & Testing

### 4.1. Kết quả thực nghiệm mô hình ML
<!-- AI_PROMPT: Trích xuất chính xác số liệu từ file log thực nghiệm vào bảng so sánh dưới đây. Không tự ước lượng số liệu. -->

| Mô hình | PR-AUC | Precision | Recall | F1-Score | Độ trễ suy luận (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Baseline ([Tên mô hình]) | [0.xx] | [0.xx] | [0.xx] | [0.xx] | [xx] |
| **Đề xuất ([Tên mô hình])** | **[0.xx]** | **[0.xx]** | **[0.xx]** | **[0.xx]** | **[xx]** |
| **Đề xuất ([Tên mô hình])** | **[0.xx]** | **[0.xx]** | **[0.xx]** | **[0.xx]** | **[xx]** |
| **Đề xuất ([Tên mô hình])** | **[0.xx]** | **[0.xx]** | **[0.xx]** | **[0.xx]** | **[xx]** |

![Biểu đồ đánh giá thực nghiệm](./images/ml_evaluation_chart.png)
*Hình 3: Ma trận nhầm lẫn / Đường cong ROC-AUC trên tập kiểm thử.*

### 4.2. Đánh giá thành phần LLM
* **Tỷ lệ tuân thủ định dạng (Format Compliance):** `[XX]%`
* **Độ trung thực ngữ cảnh (Faithfulness / Groundedness):** `[XX]%`
* **Tỷ lệ kiểm soát ảo giác / đầu vào độc hại (Guardrail Pass Rate):** `[XX]%`

### 4.3. Kiểm thử tích hợp & Xử lý ngoại lệ
| ID | Kịch bản kiểm thử | Đầu vào mô phỏng | Cơ chế xử lý lỗi (Fallback) | Kết quả |
| :--- | :--- | :--- | :--- | :---: |
| TC-01 | Dữ liệu đầu vào thiếu/nhiễu | Payload rỗng / sai kiểu dữ liệu | Trả về HTTP 422 kèm thông báo chuẩn | **PASS** |
| TC-02 | LLM API quá tải / Timeout | Giả lập độ trễ $> 10\text{s}$ | Kích hoạt Retry + trả về kết quả từ ML thuần | **PASS** |
| TC-03 | Kiểm thử tải (Load Testing) | [X] requests đồng thời | Queue xử lý ổn định, không tràn RAM | **PASS** |

---

## 5. Deployment & Operations

### 5.1. Kiến trúc triển khai
<!-- AI_PROMPT: Mô tả cách đóng gói ứng dụng (Docker/Compose), cấu hình phần cứng/cloud và quản lý biến môi trường (.env / Secrets). -->

### 5.2. Khả năng tái lập (Reproducibility)
* **Quản lý mã nguồn & Dữ liệu:** Git versioning kết hợp khóa phiên bản dataset cố định.
* **Khóa môi trường & Ngẫu nhiên:** Cố định `requirements.txt` / Docker image và thiết lập Global Random Seed (`seed=42`) xuyên suốt quá trình huấn luyện và đánh giá.
* **Lưu trữ Artifact:** Quản lý trọng số mô hình và log thực nghiệm tập trung.

### 5.3. Giám sát & Xử lý sự cố (Monitoring & Incident Handling)
* **Metrics theo dõi:** CPU/RAM, độ trễ API ($P50, P95$), Data Drift PSI (OK / WARN / INVESTIGATE), /health & serving_info telemetry, và cơ chế BRIEF_FALLBACK (rule_template)..
* **Quy trình ứng phó sự cố:** Tự động khởi động lại container, chuyển mạch dự phòng (Fallback) sang mô hình nhẹ khi dịch vụ chính gián đoạn.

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
