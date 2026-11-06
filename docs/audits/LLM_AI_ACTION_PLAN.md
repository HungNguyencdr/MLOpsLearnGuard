# KẾ HOẠCH HÀNH ĐỘNG MODULE LLM & AI — LEARNGUARD

**Ngày lập kế hoạch:** 06/11/2026  
**Mục tiêu:** Khắc phục triệt để các rủi ro phát hiện trong đợt Audit, hoàn thiện tính năng AI Assistant & Advisor Brief phục vụ Demo và Nghiệm thu chính thức.

---

## BẢNG KẾ HOẠCH HÀNH ĐỘNG THEO MỨC ĐỘ ƯU TIÊN

| Task ID | Mức ưu tiên | Phụ trách (Owner) | Vấn đề phát hiện (Problem) | Thay đổi bắt buộc (Required Changes) | Phụ thuộc (Dependencies) | Tiêu chí nghiệm thu (Acceptance Criteria) | Ước lượng (Effort) | Tác động Demo (Demo Impact) |
| :--- | :---: | :---: | :--- | :--- | :--- | :--- | :---: | :--- |
| **ACT-01** | **P0** | **Đạt** | **Lỗ hổng trộm hồ sơ SV khác:** Trong `api.py:743-753`, khi không tìm thấy SV được hỏi, code tự ý lấy hồ sơ SV khác và ghi đè `student_id`. | Xóa bỏ hoàn toàn đoạn fallback lấy bản ghi ngẫu nhiên trong `_generate_assistant_reply`. Nếu không có dự báo, thông báo rõ ràng "Chưa có dữ liệu dự báo cho SV này". | Không | Khi tra cứu MSSV không tồn tại, API trả về thông báo không có dữ liệu, tuyệt đối không hiển thị điểm SHAP hay LMS của SV khác. | 1 giờ | **Rất cao (Ngăn chặn sai phạm dữ liệu nghiêm trọng khi demo)** |
| **ACT-02** | **P0** | **Đạt** | **Mất ngữ cảnh đa lượt (Stateless):** `_generate_assistant_reply` không đọc lịch sử tin nhắn trong thread, LLM không nhớ turn trước. | Tải 3-5 tin nhắn gần nhất từ `list_assistant_messages(db, thread_id)` và đưa vào prompt context dạng `Lịch sử trao đổi trước đó`. | Không | Cố vấn hỏi câu tiếp theo (ví dụ: "Tại sao lại có điểm rủi ro như vậy?"), LLM hiểu và trả lời đúng ngữ cảnh của câu hỏi trước đó. | 2 giờ | **Rất cao (Tạo trải nghiệm trò chuyện thông minh thực sự)** |
| **ACT-03** | **P0** | **Quý** | **Thread list bị reset khi tải lại trang:** `AssistantContainer.tsx` hardcode `INITIAL_THREADS` trong state, không fetch từ API. | Thêm `useEffect` gọi `GET /api/v1/assistant/threads` khi component mount để đồng bộ danh sách cuộc trò chuyện từ PostgreSQL. | Đạt cung cấp API contract (đã có sẵn) | Khi F5 hoặc chuyển trang quay lại `/assistant`, danh sách các thread đã trò chuyện trước đó vẫn hiển thị đầy đủ. | 2 giờ | **Rất cao (Người dùng không bị mất lịch sử chat khi demo)** |
| **ACT-04** | **P1** | **Quý** | **Evidence Drawer trong Chat dùng dữ liệu giả:** Bấm vào pill "Xem bằng chứng" trong chat lại mở ra 3 feature mẫu hardcode. | Truyền `prediction_id` hoặc fetch dữ liệu bằng chứng thực tế từ `/api/v1/risk-predictions/{id}/evidence` vào `EvidenceDrawer`. | Đạt (API evidence đã có sẵn) | Bấm vào pill trích dẫn trong chat sẽ mở drawer hiển thị đúng giá trị thực tế của sinh viên đang được thảo luận. | 3 giờ | **Cao (Đảm bảo tính chân thực và minh bạch của trích dẫn bằng chứng)** |
| **ACT-05** | **P1** | **Quý** | **Không có lối vào AI Chat từ trang Hồ sơ Sinh viên:** Trang Student Profile có nút chat nhưng lại mở `StudentChat` (chat giả lập SV). | Thêm nút "Hỏi Trợ lý AI về sinh viên này" trên trang Profile, bấm vào sẽ chuyển thẳng đến `/assistant?student_id=...` với context được nạp sẵn. | Không | Cố vấn đang xem hồ sơ sinh viên có thể bấm 1 click để mở ngay không gian làm việc AI Assistant cho sinh viên đó. | 2 giờ | **Cao (Tăng tính tiện dụng và kết nối liền mạch giữa các trang)** |
| **ACT-06** | **P1** | **Công Anh** | **Lỗ hổng IDOR trên API Threads:** Bất kỳ cố vấn nào cũng có thể xem hoặc post tin nhắn vào `thread_id` của cố vấn khác. | Bổ sung kiểm tra quyền sở hữu: `if g.actor_role != "admin" and thread["actor_id"] != g.actor_id: return 403 Forbidden`. | Không | Cố vấn chỉ xem và gửi tin nhắn được trong các thread do chính mình tạo ra; Admin xem được toàn bộ. | 1.5 giờ | **Trung bình (Bảo mật phân quyền dữ liệu)** |
| **ACT-07** | **P1** | **Đạt** | **Thiếu cơ chế Retry và Backoff:** Lỗi mạng tạm thời hoặc mã lỗi 429 khiến LLM lập tức rơi về Fallback. | Cài đặt hàm bọc retry với exponential backoff (tối đa 2 lần retry, delay 1.5s cho HTTP 429/503) trong `_invoke_chat`. | Không | Gặp lỗi mạng gián đoạn nhẹ, hệ thống tự thử lại thành công mà không phải chuyển sang chế độ dự phòng. | 2 giờ | **Trung bình (Tăng độ tin cậy của AI Provider)** |
| **ACT-08** | **P1** | **Đạt & Công Anh** | **Streaming là giả lập (Pseudo-streaming):** Chờ LLM sinh xong toàn bộ rồi mới tách từ đẩy qua SSE. | Nâng cấp Adapter để đọc trực tiếp streaming chunks từ Gemini (`generateContentStream`) hoặc OpenAI (`stream=True`) đẩy về SSE. | Không | Thời gian phản hồi ký tự đầu tiên (TTFT) giảm từ ~3s xuống dưới 0.5s; hiển thị chữ chạy thời gian thực. | 4 giờ | **Trung bình (Tối ưu trải nghiệm thị giác người dùng)** |
| **ACT-09** | **P2** | **Đạt** | **Chưa có Benchmark định lượng 50 ca:** Chưa có số liệu chính thức đo lường tỷ lệ pass schema, p50/p95 latency và độ chính xác trích dẫn. | Xây dựng file `data/eval_50_cases.json` và script chạy benchmark tự động `scripts/evaluate_llm.py`. | Hùng (cung cấp 50 ca điển hình) | Báo cáo định lượng với đầy đủ các chỉ số: Schema pass rate, Citation validity, Groundedness, Latency p50/p95. | 6 giờ | **Cần thiết cho báo cáo nghiệm thu kỹ thuật** |
| **ACT-10** | **P2** | **Đạt** | **Validator của Advisor Brief quá cứng nhắc:** Bắt buộc LLM phải copy nguyên văn string template, làm mất tính linh hoạt của LLM. | Cập nhật `validate_candidate` để cho phép diễn đạt tự nhiên dựa trên semantic slots, miễn là bảo toàn risk score và evidence ID. | Hùng & Công Anh | LLM có thể diễn đạt Advisor Brief đa dạng, phong phú hơn nhưng vẫn đảm bảo 100% không đổi số liệu. | 4 giờ | **Cải tiến chất lượng dài hạn** |

---

## LỘ TRÌNH THỰC THI (CRITICAL PATH)

```text
[ NGÀY 1 - HOÀN THÀNH P0 ]
1. Đạt: Xóa bỏ bug data leakage trong api.py (ACT-01)
2. Đạt: Bổ sung multi-turn memory vào Prompt Builder (ACT-02)
3. Quý: Kết nối API lấy danh sách thread thực tế trong AssistantContainer (ACT-03)
   ==> TEST LẠI TOÀN BỘ VÀ CHỐT BẢN DEMO NỘI BỘ VÒNG 1

[ NGÀY 2 - HOÀN THÀNH P1 ]
4. Quý: Gắn real evidence vào Evidence Drawer (ACT-04)
5. Quý: Thêm nút chuyển nhanh từ Profile sang AI Assistant (ACT-05)
6. Công Anh: Chặn IDOR thread access (ACT-06)
7. Đạt: Bổ sung Retry Backoff cho Provider (ACT-07)
   ==> TEST E2E FLOW TRÊN POSTGRESQL THẬT VÀ DOCKER

[ GIAI ĐOẠN HOÀN THIỆN NGHIỆM THU - P2 ]
8. Đạt: Nâng cấp native streaming (ACT-08)
9. Đạt & Hùng: Xây dựng benchmark 50 test cases và chạy đo lường latency/groundedness (ACT-09)
10. Đạt: Tinh chỉnh Validator cho Advisor Brief (ACT-10)
```

