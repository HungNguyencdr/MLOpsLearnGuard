# **CHỦ ĐỀ 4**

**Project:** Student Success Early-Warning Assistant  
**Áp dụng:** Nhóm 3 và Nhóm 12

**1\. Product Definition & Scope**  
**1.1. Mục tiêu**  
Xây dựng một hệ thống **AI-assisted Student Early-Warning** hỗ trợ giảng viên/cố vấn học tập phát hiện sớm các sinh viên có nguy cơ không hoàn thành thành công học phần, từ đó ưu tiên xem xét và hỗ trợ kịp thời.  
Hệ thống kết hợp:

* **Non-generative ML:** phân tích dữ liệu học tập và tương tác LMS để dự báo nguy cơ.  
* **LLM:** tổng hợp các tín hiệu học tập, tạo Advisor Brief và gợi ý những phương án hỗ trợ phù hợp.  
* **Human oversight:** giảng viên/cố vấn xem xét, điều chỉnh và quyết định việc hỗ trợ sinh viên.

**Giá trị mong muốn:** Giúp giảng viên/cố vấn ưu tiên các trường hợp cần quan tâm, giảm thời gian tổng hợp thông tin và hỗ trợ sinh viên tốt hơn, đồng thời hạn chế những quyết định thiếu căn cứ từ AI.  
**1.2. Stakeholders**

* **Primary users:** Giảng viên và cố vấn học tập.  
* **Beneficiaries:** Sinh viên được hỗ trợ.  
* **Other stakeholders:** Đơn vị quản lý đào tạo, quản trị LMS và quản trị hệ thống.

**1.3. Scope**  
**In scope:**

* Thu thập và xử lý dữ liệu học tập, tương tác LMS từ OULAD.  
* Dự báo nguy cơ không hoàn thành thành công học phần tại một thời điểm xác định.  
* Hiển thị kết quả dự báo và các tín hiệu liên quan trên Dashboard.  
* Cho phép cố vấn xem xét, ưu tiên các trường hợp cần hỗ trợ.  
* Sử dụng LLM tạo Advisor Brief có căn cứ từ dữ liệu.  
* Đề xuất các hướng hỗ trợ để cố vấn cân nhắc.  
* Ghi nhận quyết định, phản hồi của cố vấn và thông tin phục vụ đánh giá hệ thống.  
* Theo dõi chất lượng dữ liệu, mô hình và hoạt động của hệ thống.

**Out of scope:**

* Tự động quyết định sinh viên phải tham gia các biện pháp can thiệp.  
* Tự động gửi cảnh báo hoặc nhận xét cá nhân cho sinh viên mà không có sự phê duyệt.  
* Thực hiện chấm điểm, xếp loại, kỷ luật hoặc đưa ra quyết định học vụ.  
* Đánh giá năng lực, động cơ, tâm lý hoặc phẩm chất cá nhân của sinh viên.  
* Sử dụng dữ liệu cá nhân nhạy cảm không cần thiết cho bài toán.  
* Tích hợp bắt buộc với LMS hoặc hệ thống quản lý đào tạo thực tế.  
* Chứng minh hệ thống thực sự làm giảm tỷ lệ bỏ học/thất bại trong môi trường đào tạo thực tế.

**2\. Data & AI Tasks**  
**2.1. Non-generative ML**  
**Task bắt buộc:** Early Prediction of Unsuccessful Course Completion.  
**Dataset chung:** [Open University Learning Analytics Dataset (OULAD)](https://research.stem.open.ac.uk/ouanalyse/dataset/).  
**Đơn vị dự báo:** Một sinh viên tham gia một học phần trong một kỳ mở lớp (*student–module–presentation*).  
**Prediction time:** Cuối tuần thứ 4 của học phần (28 ngày đầu, ngày 0–27).  
**Input:** Các thông tin đã có tại thời điểm dự báo, có thể bao gồm:

* Tương tác với tài liệu và hoạt động trên LMS.  
* Tần suất, mức độ và xu hướng tương tác.  
* Lịch sử nộp bài trước thời điểm dự báo.  
* Thông tin học phần và một số đặc trưng học tập phù hợp.

**Target:** Nguy cơ không hoàn thành thành công học phần, được xác định từ final\_result:

* **At-risk (1):** Fail hoặc Withdrawn sau thời điểm dự báo.  
* **Not at-risk (0):** Pass hoặc Distinction.

Chỉ đánh giá các sinh viên còn đăng ký học tại thời điểm dự báo. Sinh viên đã rút học trước hoặc tại thời điểm này không thuộc tập cần dự báo nguy cơ rút học trong tương lai.  
Đây là **nhãn đại diện (proxy)** cho kết quả học phần cuối kỳ, không phải nhãn xác nhận sinh viên đang gặp khó khăn tại thời điểm dự báo.  
**Output:** Risk score, nhãn dự báo, model version và các tín hiệu học tập có liên quan.  
**Yêu cầu:**

* Tự huấn luyện ít nhất một baseline ML đơn giản (ví dụ Logistic Regression/Decision Tree).  
* Xây dựng và đánh giá ít nhất một giải pháp ML khác.  
* Sử dụng chung train/validation/test protocol.  
* Chỉ sử dụng những features có sẵn tại prediction time.  
* Không sử dụng final\_result, dữ liệu tương tác tương lai hoặc kết quả đánh giá chưa khả dụng tại thời điểm dự báo làm input.  
* Lựa chọn threshold dựa trên validation set và đánh giá tác động đến số lượng sinh viên được gắn cờ.

**2.2. LLM Task**  
LLM được sử dụng để tạo **Advisor Brief**, bao gồm:

* Tóm tắt tình hình học tập dựa trên những dữ liệu được phép sử dụng.  
* Trình bày các tín hiệu liên quan đến dự báo nguy cơ.  
* Làm rõ những dữ liệu còn thiếu hoặc chưa đủ chắc chắn.  
* Gợi ý những hành động hỗ trợ mà cố vấn có thể xem xét.  
* Hỗ trợ chuẩn bị nội dung trao đổi với sinh viên nếu cần.

**Ràng buộc:**

* Không được suy diễn thông tin cá nhân không có trong dữ liệu.  
* Không biến feature importance hoặc kết quả dự báo thành kết luận nhân quả.  
* Không đưa ra nhận định về động cơ, năng lực, tâm lý hoặc phẩm chất sinh viên.  
* Không tự quyết định biện pháp can thiệp hoặc gửi thông báo cho sinh viên.  
* Khi thiếu dữ liệu, phải nêu rõ giới hạn thay vì tự tạo thông tin.

LLM có thể sử dụng tài liệu hướng dẫn hỗ trợ học tập hoặc quy trình tư vấn do giảng viên cung cấp. **Không bắt buộc triển khai RAG** nếu giải pháp grounding khác đáp ứng được yêu cầu.  
**2.3. Common Advisor Guidelines**  
Hai nhóm sử dụng cùng một bộ hướng dẫn hỗ trợ sinh viên giả lập, gồm:

* Các nguyên tắc diễn giải cảnh báo nguy cơ.  
* Một số phương án hỗ trợ thông thường, như liên hệ trao đổi, kiểm tra khó khăn trong học tập, giới thiệu tài nguyên học tập.  
* Những điều AI/cố vấn không được tự suy diễn hoặc quyết định.  
* Cách xử lý trường hợp dữ liệu không đầy đủ hoặc dự báo không chắc chắn.

Bộ hướng dẫn chung được giảng viên thống nhất để đánh giá tính phù hợp của các đề xuất do LLM tạo ra.

**3\. Functional Requirements**

| ID | Requirement |
| :---- | :---- |
| **FR-01** | Hệ thống tiếp nhận dữ liệu OULAD, tích hợp các nguồn dữ liệu cần thiết và tạo features phục vụ dự báo tại thời điểm xác định. |
| **FR-02** | Data pipeline phải kiểm soát thời điểm xuất hiện của features và ngăn dữ liệu tương lai hoặc thông tin nhãn lọt vào input của mô hình. |
| **FR-03** | Sử dụng mô hình ML tự huấn luyện để dự báo nguy cơ, cung cấp risk score và thông tin phiên bản mô hình. |
| **FR-04** | Cung cấp Dashboard hiển thị danh sách sinh viên, kết quả dự báo, các chỉ số học tập quan trọng và hỗ trợ ưu tiên trường hợp cần xem xét. |
| **FR-05** | Hiển thị những tín hiệu liên quan đến dự đoán và mức độ không chắc chắn phù hợp; không trình bày dự đoán như kết luận chắc chắn về sinh viên. |
| **FR-06** | Sử dụng LLM để tạo Advisor Brief dựa trên dữ liệu học tập và hướng dẫn hỗ trợ, có khả năng đối chiếu các nhận định với dữ liệu nguồn. |
| **FR-07** | Cố vấn có thể xem, chỉnh sửa, chấp nhận hoặc từ chối Advisor Brief/đề xuất hỗ trợ; hệ thống ghi nhận quyết định và phản hồi. |
| **FR-08** | Xử lý các tình huống dữ liệu không đủ, dự báo không đáng tin cậy hoặc LLM/API không khả dụng mà không tự đưa ra kết luận hay hành động bất lợi cho sinh viên. |
| **FR-09** | Ghi nhận dữ liệu/phiên bản model/cấu hình liên quan, kết quả dự báo, các thao tác của cố vấn và trạng thái lỗi để phục vụ kiểm thử, truy vết và giám sát; có cơ chế kiểm soát truy cập. |

**4\. Quality Requirements & Success Criteria**  
Các chỉ số được phân biệt giữa **điều kiện bắt buộc** và **mục tiêu chất lượng cần đo, tối ưu**.

| Dimension | Yêu cầu / tiêu chí đánh giá |
| :---- | :---- |
| **ML quality** | Báo cáo Precision, Recall, F1, PR-AUC và confusion matrix cho lớp At-risk trên cùng test set; so sánh với baseline. |
| **Early detection** | Đánh giá khả năng phát hiện sinh viên at-risk tại cuối tuần 4; phân tích các trường hợp false negatives. |
| **Alert workload** | Báo cáo False Positive Rate, Precision@K/Recall@K và tỷ lệ sinh viên cần cố vấn xem xét; đánh giá sự cân bằng giữa detection và review workload. |
| **Temporal correctness** | 100% trường hợp cố ý đưa dữ liệu tương lai hoặc target vào features trong bộ kiểm thử phải bị phát hiện/chặn. |
| **ML robustness** | Đánh giá chất lượng trên các học phần/kỳ học hoặc những nhóm dữ liệu có phân bố khác nhau; phân tích giới hạn tổng quát hóa. |
| **LLM quality** | Các nhận định thực tế trong Advisor Brief phải dựa trên dữ liệu được cung cấp. Đánh giá mức độ đúng, có căn cứ, hữu ích và phù hợp qua rubric với người kiểm tra. |
| **Human oversight** | 100% đề xuất can thiệp/trao đổi với sinh viên phải qua cố vấn xem xét trước khi thực hiện. |
| **Privacy & fairness** | Chỉ sử dụng dữ liệu cần thiết, kiểm soát quyền truy cập và đánh giá sai lệch hiệu năng giữa các nhóm học phần/đối tượng phù hợp. |
| **System reliability** | Hệ thống phải xử lý được các tình huống thiếu dữ liệu, ML failure và LLM unavailable mà không tạo kết luận sai lệch hoặc mất dữ liệu. |
| **System performance** | Đo và báo cáo thời gian xử lý dữ liệu, thời gian dự báo và p50/p95 latency khi tạo Advisor Brief; ghi nhận chi phí sử dụng LLM. |
| **Product/User value** | So sánh thời gian cố vấn tổng hợp, đánh giá một hồ sơ và chất lượng nhận định khi có/không có AI hỗ trợ trên cùng tập tình huống. |

**5\. Assumptions & Constraints**  
**5.1. Assumptions**

* **ASM-01 – Data:** OULAD có dữ liệu phù hợp để phát triển và đánh giá prototype; kết quả không mặc nhiên khái quát được sang học phần hoặc cơ sở đào tạo khác.  
* **ASM-02 – Temporal Availability:** Có thể xác định được những thông tin khả dụng trước thời điểm dự báo. Những features không xác minh được thời điểm khả dụng sẽ bị loại khỏi benchmark chung.  
* **ASM-03 – Outcome Proxy:** Kết quả Fail hoặc Withdrawn được dùng làm proxy cho nguy cơ không hoàn thành thành công học phần, nhưng không phản ánh đầy đủ nguyên nhân hoặc nhu cầu hỗ trợ của sinh viên.  
* **ASM-04 – Human Oversight:** Cố vấn có đủ thông tin, quyền hạn và khả năng xem xét các trường hợp được hệ thống ưu tiên. Năng lực xử lý cần được đánh giá trong thử nghiệm.  
* **ASM-05 – Infrastructure:** Hạ tầng và dịch vụ ML/LLM đủ tài nguyên cho môi trường kiểm thử và có phương án fallback khi không khả dụng.

**5.2. Constraints**

* Bắt buộc có **non-generative ML tự huấn luyện \+ LLM**.  
* Sử dụng cùng phiên bản OULAD và cùng evaluation protocol.  
* Bài toán chính sử dụng một prediction time chung: cuối tuần 4\.  
* Không bắt buộc tích hợp LMS thực tế.  
* Không sử dụng dữ liệu tương lai, nhãn kết quả hoặc những features chưa khả dụng tại prediction time.  
* Giới hạn compute/API budget và điều kiện đánh giá áp dụng thống nhất cho hai nhóm.  
* Không yêu cầu chứng minh kết quả can thiệp học tập thực tế.  
* Có thể triển khai, kiểm thử và demo hệ thống end-to-end.

**6\. Initial Risks & Required Controls**

| Failure mode | Consequence | Required control |
| :---- | :---- | :---- |
| **Temporal/Data Leakage** | Kết quả offline cao giả tạo, dự báo thực tế không đáng tin cậy | Feature cutoff, validation theo thời gian, kiểm thử leakage và kiểm soát dữ liệu đầu vào |
| **False Negative** | Sinh viên có nguy cơ không được ưu tiên xem xét | Đánh giá recall, phân tích missed cases và kết hợp các cơ chế theo dõi thủ công |
| **False Positive / Alert Overload** | Cố vấn phải xem quá nhiều hồ sơ không cần thiết | Threshold tuning, ưu tiên cảnh báo và đánh giá review workload |
| **Domain Shift / Bias** | Mô hình dự báo kém hoặc không đồng đều giữa các học phần/nhóm sinh viên | Slice evaluation, monitoring và đánh giá lại trước khi áp dụng cho dữ liệu mới |
| **LLM Hallucination / Unsupported Advice** | Cố vấn có thể nhận định sai về sinh viên hoặc đưa ra gợi ý không phù hợp | Grounding vào dữ liệu, kiểm tra nguồn, human review và hạn chế suy diễn |
| **Privacy / Security Failure** | Thông tin học tập hoặc dữ liệu cá nhân bị truy cập ngoài thẩm quyền | Data minimization, access control, hạn chế thông tin gửi tới LLM và bảo vệ logs |
| **Human/Workflow Failure** | Cố vấn quá tin tưởng hoặc bỏ qua cảnh báo của AI | Giao diện hỗ trợ kiểm chứng, review/feedback workflow và lưu quyết định |
| **ML/LLM/API Failure** | Không có dự báo hoặc Advisor Brief, quy trình bị gián đoạn | Error handling, explicit failure states, fallback và monitoring |

