# BÁO CÁO DỰ ÁN: LEARNGUARD
> **Nhóm thực hiện:** Group 03    
> **Ngày hoàn thành:** Tháng 12/2026  
> **Đường dẫn Github tới dự án:** [(link)](https://github.com/HungNguyencdr/MLOpsLearnGuard)

## Thông tin thành viên & đóng góp
| Họ và tên | MSSV | Phân công công việc | Đóng góp |
| :--- | :--- | :--- | :---: |
| Nguyễn Thế Hùng | 23021568 | Xây dựng pipeline ML, xử lý dữ liệu OULAD | 25% |
| Trần Thị B | 2021xxxx | Phát triển Backend (Flask Core API, System DB, Audit Log) | 25% |
| Nguyễn Bích Đạt | 23021520 | Xây dựng mô-đun LLM Advisor, cơ chế Fallback | 25% |
| Phạm Thị D | 2021xxxx | Phát triển Giao diện (Next.js/BFF), Docker Compose | 25% |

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

Tiêu chí nghiệm thu sản phẩm:
- Có ít nhất một mô hình baseline ML tự huấn luyện và một giải pháp đối chứng được đánh giá trên cùng quy trình chia dữ liệu (train/validation/test); ngưỡng phân loại (threshold) phải được tối ưu từ tập validation, đi kèm phân tích chi tiết các trường hợp bỏ sót (missed cases) và tổng lượng cảnh báo phát sinh.
- Phản hồi của LLM phải bám sát dữ liệu thực tế của sinh viên và tuân thủ bộ hướng dẫn tư vấn chung (Common Advisor Guidelines) do giảng viên thống nhất (không bắt buộc sử dụng kiến trúc RAG).

### 1.3. Yêu cầu hệ thống

| Mã YC | Mô tả yêu cầu |
| :--- | :--- |
| FR&#8209;01 | Tiếp nhận dữ liệu OULAD, tích hợp đa bảng và trích xuất đặc trưng tại mốc thời gian xác định. |
| FR-02 | Data pipeline phải kiểm soát thời điểm xuất hiện của features và ngăn dữ liệu tương lai hoặc thông tin nhãn lọt vào input của mô hình. |
| FR-03 | Sử dụng mô hình ML tự huấn luyện để dự báo nguy cơ, cung cấp risk score và thông tin phiên bản mô hình. |
| FR-04 | Cung cấp Dashboard hiển thị danh sách sinh viên, kết quả dự báo, các chỉ số học tập quan trọng và hỗ trợ ưu tiên trường hợp cần xem xét. |
| FR-05 | Hiển thị những tín hiệu liên quan đến dự đoán và mức độ không chắc chắn phù hợp; không trình bày dự đoán như kết luận chắc chắn về sinh viên. |
| FR-06 | Sử dụng LLM để tạo Advisor Brief dựa trên dữ liệu học tập và hướng dẫn hỗ trợ, có khả năng đối chiếu các nhận định với dữ liệu nguồn. |
| FR-07 | Cố vấn có thể xem, chỉnh sửa, chấp nhận hoặc từ chối Advisor Brief/đề xuất hỗ trợ; hệ thống ghi nhận quyết định và phản hồi. |
| FR-08 | Xử lý các tình huống dữ liệu không đủ, dự báo không đáng tin cậy hoặc LLM/API không khả dụng mà không tự đưa ra kết luận hay hành động bất lợi cho sinh viên. |
| FR-09 | Ghi nhận dữ liệu/phiên bản model/cấu hình liên quan, kết quả dự báo, các thao tác của cố vấn và trạng thái lỗi để phục vụ kiểm thử, truy vết và giám sát; có cơ chế kiểm soát truy cập. |

Để đảm bảo tính an toàn và độ tin cậy của hệ thống trong thực tế, nhóm đã thiết kế kiến trúc xoay quanh hai ràng buộc vận hành cốt lõi: xây dựng cơ chế kiểm soát đầu vào nhằm chặn đứng 100% các trường hợp rò rỉ dữ liệu tương lai hoặc biến mục tiêu (target leakage), đồng thời thiết lập luồng phê duyệt bắt buộc (human-in-the-loop) để 100% đề xuất can thiệp đều phải thông qua cố vấn học tập trước khi gửi tới sinh viên.

Bên cạnh việc tích hợp các cơ chế đảm bảo tính toàn vẹn hạ tầng như checksum SHA-256, manifest, chỉ số PSI và pipeline CI, hệ thống còn được kiểm chứng thông qua bộ kịch bản đo lường độc lập. Quá trình này giúp đánh giá toàn diện hiệu quả thực tế của sản phẩm trên cả hai khía cạnh: chất lượng dự đoán (Precision, Recall, F1, PR-AUC, false negatives, slice/fairness) và hiệu năng vận hành (tải lượng cảnh báo, độ trễ sinh tóm tắt p50/p95, chi phí LLM và thời gian cố vấn xử lý hồ sơ).

## 2. System Architecture & Design

### 2.1. Kiến trúc tổng thể (End-to-End Architecture)
Hệ thống được thiết kế theo kiến trúc phân tầng và module hóa xoay quanh lớp điều phối trung tâm và cơ sở dữ liệu dùng chung, tách biệt rõ ràng giữa luồng tính toán ngoại tuyến theo lô và luồng tương tác thời gian thực theo yêu cầu. Trong sơ đồ kiến trúc dưới đây, 4 màu sắc khác nhau được sử dụng để phân biệt 4 thành phần cốt lõi cùng các module con trực thuộc, trong khi các mũi tên biểu thị hướng di chuyển của luồng dữ liệu và tương tác giữa các khối.

<p align="center">
  <img src="./learnguard_architecture_01.png" alt="Kiến trúc tổng thể LearnGuard" width="85%"><br>
  <em>Hình 1: Kiến trúc tổng thể và luồng xử lý dữ liệu của LearnGuard.</em>
</p>

Quan sát sơ đồ trên, luồng xử lý của hệ thống bắt đầu từ module **Non-generative ML (3)** khi dữ liệu thô OULAD được cắt tại mốc ngày 27, trích xuất đặc trưng và sinh bằng chứng dự đoán để lưu trữ tập trung vào System DB. Khi cố vấn học tập thao tác trên Giao diện **Next.js (1)**, các yêu cầu sẽ đi qua lớp BFF tới **Core Layer (2)** để truy xuất dữ liệu, kích hoạt module **LLM Advisor (4)** sinh tóm tắt kèm cơ chế dự phòng (fallback). Toàn bộ lịch sử truy vết (audit log) đều được hệ thống ghi nhận tự động, đồng thời đảm bảo mọi đề xuất can thiệp đều phải thông qua bước phê duyệt cuối cùng của cố vấn.
### 2.2. Phân rã thành phần (Component Breakdown)
- **Non-generative ML Module (Luồng xử lý ngoại tuyến – Batch):** Hệ thống vận hành qua giao diện dòng lệnh (CLI) để nạp dữ liệu OULAD, kiểm soát mốc *cutoff*, khởi tạo *snapshot/manifest*, chạy mô hình đã đóng gói (*artifact*) và lưu trữ điểm rủi ro (*score*), bằng chứng giải thích *(SHAP evidence*) cùng siêu dữ liệu nguồn gốc (*provenance*) vào cơ sở dữ liệu. Ở phía vận hành, Flask chỉ truy xuất trực tiếp các kết quả đã lưu sẵn này chứ không gọi lại mô hình mỗi khi cố vấn mở hồ sơ sinh viên.
- **Giao diện Next.js & Core Layer (Phân tách ranh giới trách nhiệm):** Next.js đảm nhiệm hiển thị điểm rủi ro, bằng chứng và bản tóm tắt (*brief*), đồng thời chuyển tiếp các thao tác duyệt hồ sơ, quyết định ca và theo dõi can thiệp (*intervention/follow-up*) thông qua lớp BFF. Tiếp nhận yêu cầu từ BFF, Flask thực hiện xác thực phân quyền (*role*), đọc/ghi System DB, điều phối sinh *brief* và ghi nhận nhật ký truy vết (*audit log*). Điểm rủi ro gốc được bảo toàn tuyệt đối và không bị thay đổi bởi LLM hay quá trình duyệt của cố vấn.
- **LLM Advisor Module (Luồng xử lý theo yêu cầu – On-demand):** Khi có yêu cầu sinh tóm tắt, *Context Builder* tổng hợp điểm dự đoán và bằng chứng đã lưu, kết hợp cùng bộ hướng dẫn từ *Prompt Engine*. Hệ thống chỉ gửi yêu cầu tới nhà cung cấp LLM bên ngoài (*external provider*) khi thỏa mãn đầy đủ điều kiện cấu hình và phê duyệt; nếu API gặp sự cố hoặc đầu ra không hợp lệ, luồng xử lý sẽ tự động chuyển sang mẫu câu theo luật (*rule-based template*) có gắn nhãn cảnh báo rõ ràng. Trong mọi trường hợp, cố vấn học tập vẫn là người đưa ra quyết định hành động cuối cùng.

- Về mặt hạ tầng đóng gói, hệ thống được triển khai qua Docker Compose theo chuỗi phụ thuộc gồm 4 service độc lập: `postgres` -> `migrate` -> `backend` -> `web` (lưu ý đây là 4 dịch vụ hạ tầng vật lý, tách biệt với 4 khối thành phần chức năng trên sơ đồ kiến trúc logic). Cơ sở dữ liệu SQLite chỉ được sử dụng cho mục đích phát triển và kiểm thử cục bộ.

### 2.3. Các quyết định thiết kế quan trọng
Trong quá trình xây dựng hệ thống, nhóm đã đưa ra năm quyết định kiến trúc cốt lõi nhằm cân bằng giữa hiệu năng vận hành, tính truy vết dữ liệu và kiểm soát rủi ro AI, đi kèm các đánh đổi kỹ thuật tương ứng:

| Quyết định thiết kế | Cách triển khai hiện tại | Lợi ích | Đánh đổi kỹ thuật |
| :--- | :--- | :--- | :--- |
| **Sử dụng Next.js làm lớp BFF** | Trình duyệt giao tiếp thông qua các route của Next.js; máy chủ Next.js đóng vai trò trung gian gọi xuống Flask API. | Tách biệt giao diện khỏi logic lõi, dễ tổ chức nhiều màn hình. | Cần duy trì đồng bộ giao ước dữ liệu (*API contract*) giữa hai tầng và hoàn thiện cơ chế xác thực tại lớp BFF. |
| **Chốt dữ liệu ngày 27 & Tính toán theo lô (*Batch*)** | Pipeline CLI chạy ngoại tuyến toàn bộ chuỗi xử lý (*OULAD -> Cắt ngày 27 -> Đặc trưng -> LightGBM -> SHAP*) và lưu sẵn vào DB; Flask chỉ đọc kết quả đã lưu. | Đảm bảo khả năng truy vết phiên bản mô hình/dữ liệu và tách biệt hoàn toàn độ trễ truy xuất hồ sơ khỏi thời gian suy luận ML. | Phải chạy lại toàn bộ lô khi cập nhật dữ liệu mới; mốc thời gian công bố điểm bài tập thực tế cần tiếp tục xác minh. |
| **Tách biệt CSDL vận hành & phát triển** | Sử dụng PostgreSQL làm cơ sở dữ liệu chính trong Docker Compose, trong khi SQLite chỉ phục vụ môi trường phát triển cục bộ (*local/dev*). | Tận dụng đầy đủ cơ chế migration, phân quyền và ghi vết trên PostgreSQL. | Cần bổ sung kiểm thử tích hợp (*integration test*) để ngăn ngừa sai khác hành vi giữa hai hệ quản trị CSDL. |
| **Cơ chế kiểm duyệt & Dự phòng (*Fallback*)** | Cố vấn trực tiếp duyệt tóm tắt và quyết định ca; hệ thống tự động chuyển sang mẫu quy tắc có gắn nhãn khi LLM lỗi hoặc sai định dạng. | Ngăn chặn tuyệt đối việc AI tự ý ra quyết định can thiệp. | Cơ chế đệm và kiểm tra đầu ra làm tăng độ trễ phản hồi; hiện chưa khóa cứng điều kiện phải duyệt tóm tắt trước khi tạo can thiệp. |
| **Phân tách ranh giới xác thực** | Lớp Core kiểm tra danh tính và vai trò trước mọi thao tác đọc/ghi DB; lớp BFF chịu trách nhiệm chuyển tiếp yêu cầu. | Bảo vệ lõi dữ liệu tập trung. | Dù Backend đã hỗ trợ xác thực token/OIDC, lớp BFF hiện vẫn dùng token cục bộ mặc định, chưa áp dụng kiểm soát nguồn gốc (*same-origin*) và chưa phân quyền chi tiết theo từng lớp (*cohort*). |

Từ các đánh đổi trên, bốn hạng mục ưu tiên cho giai đoạn phát triển tiếp theo bao gồm: hoàn thiện phân quyền chi tiết theo từng cố vấn/lớp học, nâng cấp bảo mật phiên trên BFF, kiểm định chất lượng với nhà cung cấp LLM thực tế và kiểm thử vận hành đa tiến trình (*multi-worker*).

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
- Kích thước tập dữ liệu hợp nhất cuối cùng: Gồm 27553 dòng và 33 cột đặc trưng sẵn sàng cho bước huấn luyện mô hình.

Trong tổng số 33 đặc trưng sau bước tiền xử lý, nhóm nghiên cứu tập trung khảo sát sâu 3 đặc trưng đại diện cho các chiều cạnh hành vi học tập sớm của sinh viên trong 28 ngày đầu tiên, bao gồm: `vle_total_clicks` (phản ánh tổng cường độ tương tác trên hệ thống LMS), `vle_active_days` (đo lường tính chuyên cần và mức độ duy trì nhịp độ học tập), và `assess_cma_avg_score` (đánh giá năng lực tiếp thu thực tế thông qua điểm trung bình các bài kiểm tra chấm tự động). Đây là các tín hiệu động phản ánh trực tiếp nỗ lực và kết quả học tập hiện thời của người học, mang giá trị phân loại cao hơn so với các thuộc tính nhân khẩu học tĩnh.

<p align="center">
  <img src="./feature_distributions.png" alt="Phân phối đặc trưng hành vi trọng yếu" width="85%">
</p>
*Hình 2: Phân phối xác suất của 3 đặc trưng hành vi trọng yếu xét theo nhãn mục tiêu (hàng trên) và theo niên khóa 2013–2014 (hàng dưới).*

Kết quả trực quan hóa trên Hình X cung cấp hai luận cứ thực nghiệm quan trọng cho việc thiết kế mô hình:
- Khả năng phân tách theo nhãn mục tiêu (Hàng trên): Phân phối giữa nhóm An toàn (0) và nhóm Rủi ro (1) thể hiện sự tách biệt rõ rệt ngay từ tuần thứ 4. Sinh viên thuộc nhóm rủi ro tập trung dày đặc ở vùng giá trị thấp (số ngày hoạt động ít, lượt tương tác thấp và điểm bài kiểm tra sớm bằng 0 hoặc thấp), khẳng định bộ dữ liệu sở hữu tín hiệu dự báo mạnh mẽ trước thời điểm chốt chặn.
- Hiện tượng dịch chuyển phân phối theo thời gian (Hàng dưới): Khi đối chiếu giữa khóa 2013 và khóa 2014, hình dạng phân phối của các đặc trưng hành vi có sự thay đổi đáng kể giữa hai niên khóa (hiện tượng Data Drift). Sự biến động này là cơ sở thực nghiệm giải thích cho mức độ suy giảm nhẹ của hiệu năng dự báo trong kịch bản kiểm thử theo thời gian (Temporal Split), đồng thời chứng minh tính cấp thiết của module giám sát độ trôi dữ liệu (PSI) khi đưa mô hình vào vận hành thực tế.

Vấn đề phương pháp luận tiếp theo đặt ra là: "Việc phân chia tập huấn luyện và kiểm thử (Train/Test) như thế nào là hợp lý để phản ánh trung thực năng lực vận hành thực tế của hệ thống?". Do mỗi dòng dữ liệu đại diện cho một lượt đăng ký học phần (`id_student`, `code_module`, `code_presentation`) trải dài qua nhiều học kỳ, nhóm nghiên cứu tiến hành thực nghiệm đối chiếu ba chiến lược phân chia dữ liệu:

| Chiến lược phân chia | Cách thức thực hiện | Điểm mạnh | Điểm yếu / Rủi ro phương pháp luận |
| :--- | :--- | :--- | :--- |
| **1. Stratified Random Split** *(Chia ngẫu nhiên phân tầng)* | Chia ngẫu nhiên toàn bộ bản ghi theo tỷ lệ **80% Train – 20% Test**, giữ nguyên tỷ lệ nhãn mục tiêu. | Dễ triển khai, tốc độ thực thi nhanh và đảm bảo cân bằng phân bố lớp giữa hai tập. | **Rò rỉ định danh sinh viên (*ID Leakage*):** Một sinh viên học nhiều môn hoặc học lại có thể xuất hiện ở cả tập Train lẫn Test, khiến mô hình ghi nhớ đặc điểm cá nhân và tạo điểm số lạc quan giả tạo. |
| **2. GroupKFold** *(Kiểm thử chéo gom nhóm)* | Chia thành 5 phần dựa trên khóa `id_student`, ép toàn bộ học phần của một sinh viên nằm trọn trong Train hoặc Test. | Triệt tiêu hoàn toàn rò rỉ dữ liệu cá nhân, phản ánh đúng năng lực tổng quát hóa trên sinh viên mới cùng khóa. | **Bỏ qua yếu tố thời gian:** Vẫn trộn lẫn dữ liệu giữa các niên khóa (dùng khóa sau dự đoán ngược khóa trước), không phản ánh tác động của hiện tượng trôi dữ liệu (*Data Drift*). |
| **3. Temporal Split** *(Phân chia theo thời gian)* | Dùng toàn bộ **khóa 2013** làm tập Train (trích **15%** làm Validation nội bộ để chọn ngưỡng và dùng `GroupKFold` 3-fold khi tìm tham số), đánh giá độc lập trên **khóa 2014** (Test). | **Tôn trọng tính nhân quả** và chống rò rỉ định danh sinh viên; mô phỏng sát nhất bài toán triển khai thực tế. | Quy trình triển khai phức tạp hơn, model có ít dữ liệu huấn luyện hơn do chỉ khai thác được dữ liệu của khóa cũ (năm 2013). |

Từ phân tích đối chiếu trên, nhóm quyết định lựa chọn chiến lược kết hợp **Temporal Split** cho quá trình huấn luyện và kiểm thử chính thức nhằm ưu tiên tính trung thực thực tế và ngăn chặn triệt để rò rỉ dữ liệu.
### 3.2. Thành phần LLM
Backend lấy prediction đã lưu theo đúng bộ ba sinh viên–học phần–kỳ, kiểm tra snapshot 33 feature và đối chiếu risk factors với evidence trong DB trước khi dựng context. LLM **không** nhận quyền sửa score, threshold hay trạng thái can thiệp. Context/prompt chỉ đưa các tín hiệu đã được xác minh, giới hạn dữ liệu và lựa chọn hỗ trợ cho cố vấn; phiên bản Chat Prompt và Advisor Brief Prompt được ghi riêng. Provider ngoài mặc định tắt, chỉ được cấu hình sau khi duyệt provider, guidelines và quyền chia sẻ dữ liệu.

Advisor Brief yêu cầu nội dung có cấu trúc, quan sát gắn `evidence_refs` hợp lệ và trạng thái `BRIEF_FALLBACK` khi provider lỗi, timeout hoặc output sai. Chat dùng `[evidence:<id>]` trong output provider; validator so scope sinh viên/prediction/snapshot, số liệu, topic, score/cutoff và một số mẫu không an toàn, rồi loại token nội bộ trước khi hiển thị. Streaming SSE buffer nội dung, validate và persist **trước** khi phát event `token`; lịch sử hội thoại tối đa sáu message được giới hạn theo ngân sách token ước lượng và coi là dữ liệu không đáng tin. Guardrail này là kiểm tra bằng quy tắc, **không** chứng minh mọi diễn giải ngôn ngữ tự nhiên đều đúng. Không có kho tri thức RAG trong bản triển khai hiện tại.

Khi provider không khả dụng hoặc output không đạt, hệ thống dùng rule template có nhãn thay vì công bố nội dung LLM lỗi. Brief vẫn phải được cố vấn review. Các adapter có mock test; report chưa có phép chấm định lượng trên provider thật với bộ rubric đã được người dùng duyệt.

### 3.3. Tích hợp hệ thống
Phần này trình bày cơ chế tích hợp và luồng tương tác đồng bộ giữa các thành phần hệ thống trong suốt chu trình làm việc của cố vấn học tập từ lúc truy xuất hồ sơ rủi ro, kích hoạt sinh tóm tắt AI có kiểm soát cho đến khi ghi nhận quyết định can thiệp cuối cùng. Trong Sequence Diagram dưới đây, trục ngang liệt kê các tác nhân và dịch vụ tham gia giao tiếp theo thứ tự từ ngoài vào trong, trục dọc biểu thị trình tự thời gian từ trên xuống dưới, trong đó mũi tên nét liền đại diện cho yêu cầu gọi (request/command), mũi tên nét đứt thể hiện dữ liệu phản hồi (response), và khung opt biểu thị nhánh gọi dịch vụ LLM có điều kiện kèm cơ chế dự phòng.

<p align="center">
  <img src="./system_adapt.png" alt="Biểu đồ tuần tự xử lý yêu cầu" width="85%"><br>
  <em>Hình 3: Luồng đọc hồ sơ và tạo brief; prediction được tạo trước đó bằng batch CLI.</em>
</p>

Về mặt triển khai thực tế, hệ thống cung cấp đầy đủ các nhóm giao diện lập trình (API) phục vụ toàn bộ quy trình nghiệp vụ của cố vấn: từ tra cứu danh sách lớp, xem điểm rủi ro và bằng chứng, đến sinh/duyệt tóm tắt AI, ghi nhận quyết định xử lý ca, theo dõi can thiệp và trao đổi với trợ lý ảo.

Tuy nhiên, ở phiên bản hiện tại, luồng xử lý và phân quyền vẫn tồn tại hai giới hạn thiết kế cần lưu ý:
- Về quy trình phê duyệt: Thao tác duyệt bản tóm tắt AI và ra quyết định xử lý ca đang được ghi nhận độc lập. Hệ thống chỉ yêu cầu có quyết định can thiệp trước khi tạo kế hoạch hành động, chứ chưa ràng buộc bắt buộc cố vấn phải duyệt bản tóm tắt AI trước đó.
- Về phạm vi phân quyền: Lịch sử hội thoại với trợ lý ảo được tách riêng theo từng tài khoản sử dụng, trong khi dữ liệu danh sách lớp và điểm dự đoán vẫn đang dùng chung giữa vai trò cố vấn (advisor) và quản trị viên (admin).

Việc làm rõ các ranh giới này giúp đánh giá khách quan mức độ kiểm soát của con người (Human-in-the-Loop) và độ chặt chẽ của phân quyền trong giai đoạn hiện tại của hệ thống.

## 4. Evaluation & Testing

### 4.1. Kết quả thực nghiệm mô hình ML
Quy trình huấn luyện và đánh giá thực nghiệm theo dòng thời gian (từ khóa 2013 dự báo cho khóa 2014) được thực hiện đồng bộ cho cả 4 mô hình qua 3 bước:
- Tinh chỉnh siêu tham số (Grid Search trên dữ liệu 2013): Sử dụng phương pháp tìm kiếm lưới kết hợp kiểm định chéo theo nhóm sinh viên (GroupKFold, k=3) hoàn toàn trên dữ liệu năm 2013 để tìm ra bộ cấu hình tối ưu nhất cho từng mô hình mà không gây rò rỉ dữ liệu.
- Tìm ngưỡng cảnh báo tối ưu (trên dữ liệu 2013): Tách riêng 15% dữ liệu năm 2013 để thử nghiệm và chọn ra mức ngưỡng xác suất mang lại sự cân bằng tốt nhất giữa độ phủ và độ chính xác (tối đa hóa chỉ số F1-Score), đảm bảo không làm lộ thông tin từ tập kiểm thử năm 2014.
- Huấn luyện chính thức và kiểm thử (2013 -> 2014): Huấn luyện lại mô hình trên toàn bộ dữ liệu năm 2013 để tận dụng tối đa thông tin quá khứ, sau đó áp dụng mức ngưỡng vừa tìm được để đánh giá hiệu năng dự báo thực tế trên dữ liệu sinh viên năm 2014.

Bảng dưới đây trình bày lại kết quả của việc huấn luyện trên.
| Mô hình | PR-AUC | ROC-AUC | Precision | Recall | F1 | Alert_Rate | Độ trễ suy luận (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Logistic Regression | 0.663592 | 0.716457 | 0.574427 | 0.739451 | 0.646576 | 0.566126 | [xx] |
| Random Forest | 0.703617 | 0.744601 | 0.516621 | **0.900578** | 0.656587 | 0.766635 | [xx] |
| XGBoost | 0.709697 | 0.748422 | 0.557796 | 0.823555 | 0.665111 | 0.649317 | [xx] |
| **LightGBM** | **0.707931** | **0.748081** | **0.558493** | **0.833382** | **0.668793** | **0.656244** | **[xx]** |

Tập dữ liệu kiểm thử năm 2014 được dùng để đánh giá và lập ma trận nhầm lẫn cho cả 4 mô hình:

<p align="center">
  <img src="./confusion_matrices_2014.png" alt="Ma trận nhầm lẫn" width="75%"><br>
  <em>Hình 3: Ma trận nhầm lẫn trên tập kiểm thử.</em>
</p>

Để đánh giá năng lực xếp hạng rủi ro một cách toàn diện mà không bị phụ thuộc vào một ngưỡng quyết định cố định, nghiên cứu sử dụng hai chỉ số diện tích dưới đường cong:
- ROC-AUC: Đo lường khả năng phân tách tổng quát giữa hai nhóm sinh viên An toàn và Rủi ro trên toàn bộ các ngưỡng xác suất (giá trị càng gần 1.0 cho thấy năng lực phân loại tổng thể càng tốt).
- PR-AUC (Chỉ số ưu tiên): Đo lường sự đánh đổi giữa độ chính xác cảnh báo (Precision) và tỷ lệ phát hiện đúng sinh viên gặp khó khăn (Recall). Chỉ số này được đặt làm thước đo cốt lõi vì tập trung trực tiếp vào lớp thiểu số mang rủi ro học tập, phản ánh sát thực tế bài toán cảnh báo sớm hơn so với ROC-AUC vốn dễ bị lạc quan hóa bởi lượng lớn sinh viên học tập bình thường.
<p align="center">
  <img src="./pr_roc_curves_2014.png" alt="Đường cong PR và ROC" width="85%"><br>
  <em>Hình 4: Đường cong PR và ROC trên tập kiểm thử 2014.</em>
</p>

Từ các kết quả thực nghiệm kết hợp với yêu cầu vận hành thực tế, nhóm thống nhất lựa chọn LightGBM làm mô hình lõi nhờ tốc độ suy luận nhanh chóng cùng các chỉ số đánh giá cân bằng. Dù Random Forest cũng là một ứng viên đáng chú ý với tỷ lệ phát hiện rủi ro (Recall) đạt mức cao nhất (~0.90), mô hình này không được ưu tiên triển khai do tốc độ phản hồi chậm hơn LightGBM và tỷ lệ gắn cờ (Alert Rate) quá cao, dễ gây quá tải thông tin cho giảng viên khi sử dụng hệ thống.

### 4.2. Đánh giá thành phần LLM
Do phạm vi dụ án chưa thực hiện đánh giá định lượng trên nhà cung cấp LLM thực tế (*live provider*) cùng chuyên gia chấm điểm theo bộ tiêu chí *rubric*, báo cáo không công bố các chỉ số phần trăm về độ tuân thủ định dạng hay tỷ lệ ảo giác ngôn ngữ. Trong các giai đoạn tiếp theo, hệ thống sẽ áp dụng bộ tiêu chí kiểm định chuẩn (đối chiếu chính xác điểm rủi ro, bám sát bằng chứng thực tế, không suy diễn nguyên nhân cá nhân và tách biệt thống kê giữa phản hồi LLM với mẫu dự phòng).

Ở phiên bản hiện tại, việc đánh giá tập trung xác minh **độ tin cậy của kiến trúc kiểm soát, cơ chế chặn lỗi và rào chắn an toàn** thông qua bộ kiểm thử tự động (cập nhật ngày 02/12/2026) trên môi trường giả lập (*mock*) và cơ sở dữ liệu kiểm thử (`SQLite`). Kết quả đạt **100% trên toàn bộ kịch bản thiết kế** (**43/43** ca kiểm thử lõi LLM, **52/52** ca kiểm thử API trợ lý ảo và **9/9** ca kiểm thử luồng phản hồi trực tiếp):

| Hạng mục kiểm thử | Kết quả và phạm vi xác minh |
| :--- | :--- |
| **Rào chắn an toàn & Xử lý lỗi** *(Timeout, sai JSON, sai lệch số liệu/bằng chứng)* | Từ chối thành công 100% đầu ra không hợp lệ trong các kịch bản kiểm thử mục tiêu và tự động chuyển sang mẫu dự phòng an toàn (*safe fallback*). |
| **Luồng phản hồi trực tiếp** *(Streaming Chat)* | Áp dụng cơ chế *`Buffer` -> `Validate` -> `Persist` -> `SSE`*, đảm bảo nội dung vi phạm bị chặn hoàn toàn trước khi hiển thị (đánh đổi bằng độ trễ chờ sinh xong toàn bộ văn bản). |
| **Hội thoại nhiều lượt** *(Multi-turn)* | Xác minh tính nhất quán của lịch sử chat, khóa chặt phạm vi theo từng sinh viên (*student scope*), chống trùng lặp yêu cầu (*idempotency*) và đồng bộ giao diện ở mức đơn tiến trình (*single-process*). |

### 4.3. Kiểm thử tích hợp & Xử lý ngoại lệ
| ID | Kịch bản và bằng chứng | Hành vi hiện có | Trạng thái kiểm chứng |
| :--- | :--- | :--- | :--- |
| TC-01 | JSON lỗi, trường bắt buộc thiếu/sai kiểu, body quá lớn | API trả `400 malformed_json`, `422 invalid_request` hoặc `413 payload_too_large` theo loại lỗi, kèm `X-Request-ID`/`request_id`; không tạo side effect cho request bị từ chối. | Có contract và unit tests; không gộp mọi lỗi thành 422. |
| TC-02 | Provider timeout/HTTP error/output sai | Brief/Chat dùng rule template fallback có nhãn; provider request có timeout 30 giây, **không retry tự động**. | PASS trong mock tests ở báo cáo Phase 4; chưa chạy provider thật. |
| TC-03 | DB không khả dụng | `/ready` và `/health` trả 503; request nghiệp vụ báo `database_unavailable`, không trả dữ liệu giả. | Có ca hồi phục local; chưa diễn tập restore production. |
| TC-04 | Brief review → case decision → intervention → follow-up | Có API/UI và audit; intervention đòi disposition `intervene` nhưng không đòi brief review trước. | Happy path PASS trên SQLite/mock; acceptance “review trước intervention” **chưa đạt** trong lần audit trước. |
| TC-05 | PostgreSQL, IdP thật, provider thật và kiểm thử tải nhiều request/worker | CI cấu hình PostgreSQL test service; chưa có bằng chứng đo throughput/RAM hay đồng bộ assistant giữa nhiều worker tại mốc báo cáo. | **Chưa nghiệm thu**, không báo PASS. |

CI chạy Ruff, Python suite với PostgreSQL service và frontend lint/typecheck/unit/build/E2E Playwright dùng mock API. Lần audit ngày 26/11 ghi backend `164 passed, 6 failed, 8 skipped` và frontend unit `47 passed`, nhưng build/E2E không hoàn tất trong môi trường audit đó. Cấu hình CI hiện tại không tự chứng minh trạng thái của một run mới; cần run ID và kết quả sạch trước khi gọi đây là nghiệm thu toàn hệ thống.

Kiểm tra lại ngày 02/12/2026: **10/10** backend API test và **47/47** frontend unit test đạt. Chưa chạy lại toàn bộ CI, PostgreSQL integration, Playwright E2E hoặc load test trong lượt viết báo cáo này. Các log lỗi provider/validator trong test streaming là tình huống cố ý tiêm lỗi và cả bộ test vẫn đạt.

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

## 6. Discussion

### 6.1. Kết quả đạt được
<!-- AI_PROMPT: Đối chiếu ngắn gọn kết quả thực tế với các mục tiêu ở Mục 1 trong 3 gạch đầu dòng kèm con số cụ thể. -->

### 6.2. Hạn chế & Các đánh đổi kỹ thuật (Trade-offs)
**Hạn chế về trùng lặp mã nguồn tiền xử lý và Nợ kỹ thuật (Pipeline Duplication & Technical Debt):** 
Một hạn chế đáng chú ý trong kiến trúc hiện tại của hệ thống là sự trùng lặp trong pipeline xử lý dữ liệu thô để trích xuất đặc trưng đầu vào giữa các luồng thử nghiệm và huấn luyện mô hình. Đối chiếu với lý thuyết kỹ thuật hệ thống học máy của Christian Kästner trong giáo trình Machine Learning in Production, hiện tượng trùng lặp cài đặt trích xuất đặc trưng được xếp vào nhóm nợ kỹ thuật điển hình của các hệ thống ML (được phân tích tại *Chapter 22: Technical Debt*). Tác giả chỉ rõ rằng việc duy trì các luồng xử lý tách biệt thay vì hợp nhất không chỉ làm gia tăng chi phí bảo trì (pipeline jungles), mà còn tiềm ẩn rủi ro nghiêm trọng gây ra hiện tượng lệch pha dữ liệu giữa huấn luyện và vận hành (training–serving skew) nếu một trong hai pipeline bị thay đổi logic biến đổi đặc trưng mà không đồng bộ với luồng còn lại (được đề cập tại *Chapter 10: Deploying a Model* và *Chapter 11: Automating the Pipeline*).

Nhóm nhận thức rõ điểm yếu này và xác định đây là một nợ kỹ thuật có chủ đích trong phạm vi giai đoạn phát triển hiện tại. Cụ thể, nhóm chấp nhận đánh đổi tính gọn nhẹ của mã nguồn để ưu tiên tốc độ và sự linh hoạt trong quá trình khám phá không gian đặc trưng cũng như tinh chỉnh siêu tham số. Để giảm thiểu nguy cơ training–serving skew do sự tách biệt này gây ra, nhóm đã áp dụng các ràng buộc dữ liệu nhằm kiểm soát chặt chẽ kiểu dữ liệu, miền giá trị và phân phối đầu ra của toàn bộ đặc trưng giữa các luồng. Trong giai đoạn phát triển tiếp theo, nhóm định hướng sẽ tái cấu trúc toàn bộ phần xử lý này thành một thư viện biến đổi dùng chung độc lập — giải pháp được Kästner khuyến nghị tại *Chapter 10* và *Chapter 11* — nhằm đảm bảo một nguồn chân lý duy nhất (single source of truth) khi đưa mô hình vào vận hành thực tế.

*(Trình bày tương tự với các vấn đề khác, dưới đây là các ví dụ:)*
* **Độ chính xác vs. Độ trễ:** [Phân tích sự đánh đổi khi kết hợp nhiều tầng kiểm tra]
* **Chất lượng suy luận LLM vs. Chi phí vận hành:** [Phân tích giới hạn token và chi phí API]

### 6.3. Hướng cải thiện tiếp theo
1. **Tối ưu hóa mô hình:** [Ví dụ: Quantization / Distillation để giảm độ trễ]
2. **Tự động hóa MLOps:** [Ví dụ: Bổ sung pipeline CI/CD tự động huấn luyện lại khi phát hiện Data Drift]
