# BÁO CÁO DỰ ÁN: MLOPSLEARNGUARD
> **Nhóm thực hiện:** Group 03  
> **Giảng viên hướng dẫn:** [Điền tên Giảng viên]  
> **Ngày hoàn thành:** Tháng 11/2026  

---

## Tóm tắt điều hành (Executive Summary)
<!-- AI_PROMPT: Viết 1 đoạn văn ngắn (tối đa 120 từ) tóm tắt bài toán cốt lõi của MLOpsLearnGuard, kiến trúc kết hợp ML + LLM, kết quả thực nghiệm nổi bật nhất và trạng thái triển khai. Không dùng từ ngữ quảng cáo sáo rỗng. -->

[CẦN DUYỆT] *Nội dung tóm tắt dự án sẽ được điền tại đây...*

---

## 1. Problem & Requirements

### 1.1. Bối cảnh & Phát biểu bài toán
Trong các khóa học trực tuyến quy mô lớn, giảng viên và cố vấn học tập thường gặp khó khăn trong việc nhận diện sớm sinh viên có nguy cơ trượt hoặc bỏ học để can thiệp kịp thời. MLOpsLearnGuard giải quyết bài toán dự báo sớm rủi ro học tập theo kiến trúc Human-in-the-Loop:

- Đầu vào (Input): Dữ liệu nhân khẩu học tĩnh, lịch sử tương tác học liệu (VLE clicks) và kết quả các bài kiểm thu thập trong 28 ngày đầu tiên từ bộ dữ liệu OULAD.

- Quá trình xử lý (Process): Mô hình Machine Learning dự đoán xác suất rủi ro kèm các yếu tố giải thích; sau đó tầng LLM tổng hợp các tín hiệu dữ liệu này thành bản tóm tắt Advisor Brief có trích dẫn bằng chứng và kiểm soát ảo giác.

- Đầu ra (Output): Danh sách ưu tiên trên Dashboard kèm gợi ý hướng hỗ trợ để giảng viên/cố vấn học tập (đối tượng sử dụng chính) xem xét, điều chỉnh và ra quyết định can thiệp cho sinh viên.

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

| Phân loại | Mã YC | Mô tả yêu cầu | Chỉ tiêu đo lường (Target) |
| :--- | :--- | :--- | :--- |
| **Chức năng (Functional)** | FR-01 | [Ví dụ: Phân loại/Dự đoán rủi ro bằng ML] | [Đầu ra chuẩn xác theo schema] |
| **Chức năng (Functional)** | FR-02 | [Ví dụ: Giải thích & tư vấn qua LLM] | [Không ảo giác ngữ cảnh] |
| **Phi chức năng (Non-Functional)** | NFR-01 | Độ trễ phản hồi toàn hệ thống | $P95 < \text{[X]} \text{ giây}$ |
| **Phi chức năng (Non-Functional)** | NFR-02 | Tính sẵn sàng & Khả năng tái lập | Reproducible 100% qua Docker/Seed |

---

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
<!-- AI_PROMPT: Tóm tắt quy trình xử lý dữ liệu, trích xuất đặc trưng và huấn luyện mô hình từ notebook Kaggle. LƯU Ý BẢO MẬT: Chỉ trình bày kiến trúc pipeline chuẩn và tham số chính, KHÔNG phơi bày công thức heuristic/tinh chỉnh lõi độc quyền. -->

* **Dữ liệu huấn luyện:** [Nguồn, kích thước mẫu, tỷ lệ chia Train/Val/Test]
* **Tiền xử lý & Đặc trưng:** [Các bước làm sạch và chọn lọc đặc trưng chính]
* **Mô hình & Siêu tham số:** [Tên thuật toán, tham số tối ưu]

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
