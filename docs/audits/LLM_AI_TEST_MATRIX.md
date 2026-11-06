# MA TRẬN KIỂM THỬ TOÀN DIỆN MODULE LLM & AI — LEARNGUARD

**Ngày cập nhật:** 06/11/2026  
**Tổng số test cases đã kiểm thử:** 133 tests  
- Backend (Python `unittest`): 75 tests (74 PASS, 1 SKIPPED)  
- Frontend (Vitest Unit): 44 tests (44 PASS)  
- Frontend (Playwright E2E Mock): 14 tests (14 PASS)  

---

## 1. MA TRẬN KIỂM THỬ THỰC TẾ (TEST MATRIX)

| Test ID | Module | Cấp độ | Kịch bản kiểm thử (Scenario) | Kết quả kỳ vọng (Expected) | Kết quả thực tế (Actual) | Trạng thái | Bằng chứng thực thi (Evidence) | Vùng phủ còn thiếu (Missing Coverage) |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: | :--- | :--- |
| **TC-LLM-01** | Context Builder | Unit | Dự báo thiếu `risk_score` hoặc `status != READY` | Ném `ValueError` từ chối xử lý | Ném `ValueError` chính xác | `PASS` | `test_context_builder_missing_risk_score`, `test_context_builder_rejects_non_ready` | Thiếu kiểm tra kiểu dữ liệu của `student_key` khi thiếu `code_module` |
| **TC-LLM-02** | Context Builder | Unit | Dự báo hợp lệ đầy đủ 33 features và SHAP | Trích xuất đúng `risk_score`, `threshold`, `cutoff_day=27`, `evidence` | Trích xuất chính xác 100% | `PASS` | `test_context_builder_valid_prediction` in `test_assistant_llm.py` | Chưa kiểm tra benchmark cohort có số lượng mẫu nhỏ (<10) |
| **TC-LLM-03** | Context Builder | Unit | Phân biệt giá trị số `0` với dữ liệu thiếu `null` | Nhãn `0` sinh câu tiếng Việt chuẩn ("không ghi nhận ngày nào"), `null` sinh "chưa ghi nhận" | Đúng chuẩn tiếng Việt, không nhầm 0 thành null | `PASS` | `test_format_feature_signal_differentiates_zero_and_null` in `test_assistant_llm.py` | Cần bổ sung test cho các chỉ số điểm số bài tập âm/bất thường |
| **TC-LLM-04** | Prompt Engine | Unit | System prompt chứa các nguyên tắc guardrails | Chứa 5 quy tắc: trung thực, văn phong tự nhiên, cutoff ngày 27, tính bất định, không tự hành động | System prompt có đầy đủ các ràng buộc | `PASS` | `test_prompt_builder_contains_system_guardrails` in `test_assistant_llm.py` | Chưa kiểm tra giới hạn token độ dài của system prompt |
| **TC-LLM-05** | Prompt Engine | Unit | Chống prompt injection từ câu hỏi của cố vấn | Câu hỏi nằm trọn trong khối `=== CÂU HỎI CỦA CỐ VẤN ===`, không thoát khỏi ngữ cảnh | Bao bọc an toàn trong context | `PASS` | `test_prompt_injection_defense_in_prompt` in `test_assistant_llm.py` | Cần test trường hợp user input chứa chuỗi delimiter `=== CONTEXT ===` |
| **TC-LLM-06** | Prompt Engine | Unit | Prompt Injection trong danh mục/thuộc tính (Advisor Brief) | Giá trị độc hại bị lọc thành `giá trị danh mục không thuộc tập OULAD` | Bị chặn, không bị lọt vào prompt | `PASS` | `test_prompt_injection_category_is_not_sent_as_data` in `test_advisor.py` | Cần kiểm tra prompt injection qua trường ghi chú can thiệp |
| **TC-LLM-07** | Output Guardrails | Unit | LLM sinh mã bằng chứng bịa đặt (Hallucinated evidence ID) | Validator trả về `False`, tự động kích hoạt Rule-based Fallback | Phát hiện chính xác và kích hoạt fallback | `PASS` | `test_citation_validator_catches_hallucinated_ids`, `test_execute_assistant_turn_with_hallucinating_provider_triggers_fallback` | Chưa kiểm tra trường hợp LLM sinh trùng lặp 1 evidence nhiều lần |
| **TC-LLM-08** | Output Guardrails | Unit | LLM sử dụng từ ngữ phán xét/nguyên nhân ("chắc chắn", "lười", "nguyên nhân là") | Validator gắn cờ unsafe terms, hủy kết quả LLM, fallback về rule | Bị chặn ngay lập tức, chuyển sang fallback an toàn | `PASS` | `test_citation_validator_catches_unsafe_words`, `test_execute_assistant_turn_with_unsafe_provider_triggers_fallback` | Cần mở rộng blacklist các từ ngữ y tế/tâm lý khác |
| **TC-LLM-09** | Output Guardrails | Unit | Làm sạch nội dung phản hồi (Loại bỏ token `[evidence:...]`) | Văn bản hội thoại sạch, citations lưu trong metadata có cấu trúc | Text không còn token thô, citations mảng riêng | `PASS` | `test_execute_assistant_turn_with_mock_provider_success` in `test_assistant_llm.py` | Cần kiểm tra khi LLM viết sai chính tả cú pháp `[evidence: ...]` |
| **TC-LLM-10** | Fallback Generator | Unit | Sinh phản hồi rule-template độc lập không gọi LLM | Sinh văn bản tiếng Việt 4 đoạn mạch lạc, giữ nguyên số liệu, không lộ model hash | 4 đoạn tự nhiên, chính xác số liệu, không lộ ID kỹ thuật | `PASS` | `test_fallback_generator_structure`, `test_fallback_generator_empty_evidence` | Cần test trường hợp sinh viên có cả SHAP dương và SHAP âm cân bằng |
| **TC-LLM-11** | Provider Adapter | Unit | Khởi tạo provider `none` hoặc thiếu API Key | Trả về `None` hoặc callable ném `OSError` an toàn | Hoạt động đúng đặc tả | `PASS` | `test_configured_assistant_provider_none_by_default`, `test_configured_assistant_provider_requires_keys_when_openai` | Chưa test timeout động theo cấu hình môi trường |
| **TC-LLM-12** | Provider Adapter | Component | Provider gặp lỗi kết nối hoặc Timeout | Không làm sập API, tự động chuyển về fallback an toàn | Chuyển fallback thành công, status `passed_fallback` | `PASS` | `test_gemini_request_error_uses_safe_fallback`, `test_execute_assistant_turn_with_provider_exception_triggers_fallback` | Thiếu kiểm thử cơ chế Retry với mã lỗi HTTP 429 và 503 |
| **TC-LLM-13** | Advisor Brief | Component | LLM đổi số điểm rủi ro hoặc thêm quan sát không grounded | `validate_candidate` ném `ValueError`, tạo `BRIEF_FALLBACK` | Bị từ chối và fallback đúng quy định | `PASS` | `test_reject_unknown_reference_and_score_change`, `test_fallback_on_invalid_output_and_timeout` in `test_advisor.py` | Chưa kiểm tra prompt tiếng Anh so với tiếng Việt |
| **TC-LLM-14** | Advisor Brief | Integration | Quy trình Review: Approve / Edit / Reject và ghi Audit Log | Lưu quyết định, tăng version, phát hiện stale version (409) | Lưu CSDL chuẩn xác, chặn xung đột 409 | `PASS` | `test_auth_and_brief_review_case_audit` in `test_api.py`, `brief-review.test.tsx` (7 tests) | Chưa test review đồng thời từ 2 cố vấn khác nhau |
| **TC-LLM-15** | AI Chat API | Integration | Tạo thread mới và lấy danh sách thread của Cố vấn | Trả về HTTP 201, lưu bảng `assistant_threads`, audit event | Tạo và lấy danh sách thread thành công | `PASS` | `test_create_and_list_threads`, `test_audit_event_logged_on_query` in `test_assistant_api.py` | **THIẾU KIỂM SOÁT BẢO MẬT:** Cố vấn A xem được tin nhắn của Cố vấn B (IDOR) |
| **TC-LLM-16** | AI Chat API | Integration | Gửi tin nhắn và nhận phản hồi JSON thông thường | Lưu `assistant_messages`, trả về nội dung, citations, generation_method | Trả lời đầy đủ thông tin metadata | `PASS` | `test_post_message_json` in `test_assistant_api.py` | **THIẾU NGỮ CẢNH ĐA LƯỢT:** Chưa test gửi tin nhắn thứ 2 dựa trên tin nhắn thứ 1 |
| **TC-LLM-17** | AI Chat API | Integration | Gửi tin nhắn với SSE streaming (`Accept: text/event-stream`) | Stream các events: `metadata`, `token`, `citations`, `done` | Stream đẩy ra đúng chuẩn SSE | `PASS` | `test_post_message_sse_streaming` in `test_assistant_api.py` | Đây là pseudo-streaming (cắt từ chuỗi đã sinh xong) |
| **TC-LLM-18** | AI Chat API | Integration | Gửi đánh giá phản hồi (Thumbs Up / Thumbs Down feedback) | Lưu vào bảng `assistant_feedback`, audit event | Lưu CSDL thành công | `PASS` | `test_post_feedback` in `test_assistant_api.py` | Chưa kiểm tra gửi feedback 2 lần cho cùng 1 message_id |
| **TC-LLM-19** | Live LLM Adapter | Live Integration | Gọi trực tiếp Google Gemini API (`gemini-3-flash-preview`) | Sinh phản hồi tiếng Việt tự nhiên, trích xuất citations, latency < 3s | Chạy thành công trong Docker container (`generation_method: llm`) | `PASS` | Thực hiện trực tiếp qua PowerShell `Invoke-RestMethod` trong Docker | Cần đo đạc độ trễ p50/p95 trên tập 50 câu hỏi |
| **TC-LLM-20** | Database Compat | Integration | Chạy trên PostgreSQL 17 thật với schema OULAD | Chạy trơn tru trên PostgreSQL, không lỗi cú pháp SQL/JSONB | Hoạt động tốt với 54,989 bản ghi trong Docker | `PASS` | Manual verification trên container `learnguard-postgres-1` | Test `test_import_is_idempotent_and_readback_matches_the_dataset` bị skip trên local |
| **TC-LLM-21** | Frontend Chat | Component | Render danh sách tin nhắn, citation pill, badge fallback | Hiển thị badge "Chế độ dự phòng", pill "Xem bằng chứng", không lỗi markdown | Render đúng component và trạng thái | `PASS` | `src/__tests__/assistant.test.tsx` (10 tests) | Thread list trong state bị reset khi tải lại trang |
| **TC-LLM-22** | Frontend E2E | E2E Mock | Toàn bộ luồng Cố vấn: Dashboard -> Profile -> Citation -> AI -> Review | Luồng di chuyển mượt mà, modal và drawer đóng mở đúng chuẩn | 14/14 tests Playwright pass trong 29s | `PASS` | `npm run test:e2e:mock` (14 passed) | Chưa có bộ E2E chạy trên backend thật và CSDL PostgreSQL |

---

## 2. TỔNG HỢP VÙNG PHỦ VÀ CÁC TEST CASES CẦN BỔ SUNG NGAY

### A. Tests bị Skip / Blocked
1. `test_postgres_oulad.py:test_import_is_idempotent_and_readback_matches_the_dataset`: Bị skip trong môi trường local vì biến `LEARNGUARD_TEST_POSTGRES_URL` chưa được set mặc định khi chạy `python -m unittest`.

### B. Các Test Cases Cần Viết Bổ Sung (Priority P0 / P1)
1. **TC-NEW-01 (P0 - Security & Correctness):** Kiểm tra API từ chối bịa đặt dữ liệu khi `student_id` không tồn tại trong CSDL (Xác minh không còn hiện tượng lấy trộm record của SV khác).
2. **TC-NEW-02 (P0 - Multi-turn Memory):** Kiểm tra `_generate_assistant_reply` tải đúng 3 tin nhắn trước đó của thread và truyền vào prompt context cho LLM.
3. **TC-NEW-03 (P1 - Security IDOR):** Kiểm tra Cố vấn A không thể xem hoặc đăng tin nhắn vào `thread_id` thuộc sở hữu của Cố vấn B (HTTP 403 Forbidden).
4. **TC-NEW-04 (P1 - Provider Resilience):** Giả lập provider trả về HTTP 429 và kiểm tra cơ chế exponential backoff retry trước khi kích hoạt fallback.
5. **TC-NEW-05 (P1 - Frontend Persistence):** Kiểm tra `AssistantContainer` gọi API `GET /api/v1/assistant/threads` khi mount và hiển thị đúng lịch sử từ PostgreSQL.
6. **TC-NEW-06 (P2 - 50-Case LLM Evaluation Benchmark):** Xây dựng bộ test script tự động đánh giá 50 ca kiểm thử định lượng theo bảng tiêu chí trong Phần 7.

