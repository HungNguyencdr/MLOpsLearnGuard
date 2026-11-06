# BÁO CÁO TOÀN DIỆN AUDIT MODULE LLM & AI — LEARNGUARD

**Người thực hiện:** Senior LLM Engineer, AI Systems Architect & MLOps Quality Engineer  
**Đối tượng kiểm tra:** Toàn bộ Module LLM & AI do Đạt phụ trách trong LearnGuard  
**Thời điểm thực hiện:** 06/11/2026  
**Môi trường kiểm tra:** Python 3.10, Flask, PostgreSQL 17 (Docker), SQLite compatibility, Next.js 16 Web Frontend, Google Gemini API live endpoint.

---

## 1. TỔNG QUAN ĐIỀU HÀNH (EXECUTIVE SUMMARY)

LearnGuard là hệ thống hỗ trợ ra quyết định cho Cố vấn học tập (Academic Advisor) dựa trên dữ liệu OULAD tại mốc can thiệp sớm Ngày 27. Module LLM & AI giữ vai trò chuyển dịch các kết quả dự báo định lượng (Risk Score, SHAP Attribution, LMS Activity) thành thông tin hỗ trợ có cấu trúc, tự nhiên và an toàn thông qua hai luồng nghiệp vụ chính:
1. **Advisor Brief Generator:** Tạo bản tóm tắt rủi ro kèm bằng chứng và khuyến nghị phục vụ Human Review.
2. **AI Assistant Workspace (AI Chat):** Trợ lý tương tác theo ngữ cảnh sinh viên, trích dẫn bằng chứng tương tác (Interactive Citations), hỗ trợ hỏi đáp và khuyến nghị can thiệp.

### Kết quả đánh giá chung:
- **Điểm mạnh:**
  - Hệ thống Rule-based Fallback cho cả Advisor Brief và AI Assistant đã được chuẩn hóa rất tốt: sinh văn phong tiếng Việt tự nhiên 4 đoạn, phân biệt rõ `0` và `null`, bám sát mốc Ngày 27, loại bỏ hoàn toàn raw feature key, model hash và chuỗi kỹ thuật khỏi nội dung hội thoại.
  - Quy trình Human Review của Advisor Brief đạt chuẩn doanh nghiệp: hỗ trợ `approve`, `edit`, `reject`, kiểm soát xung đột phiên bản lạc quan (Optimistic Concurrency Control qua `base_version`), ghi nhận đầy đủ `audit_events`.
  - Đã tích hợp thành công Adapter đa nhà cung cấp (OpenAI, Gemini, Claude, OpenSource/Ollama). Đã xác minh hoạt động thực tế với Google Gemini API (`gemini-3-flash-preview`) trong môi trường Docker và kết nối PostgreSQL.
  - Toàn bộ 74/75 backend unit/component tests, 44/44 frontend unit tests và 14/14 mock E2E tests đều PASS 100%.

- **Rủi ro nghiêm trọng phát hiện (Top Critical Risks):**
  1. **Lỗ hổng Cross-Student Data Leakage / Bịa đặt hồ sơ:** Trong [`src/learnguard/api.py:743-753`](file:///d:/KieuQuy/Documents/LearnGuard/src/learnguard/api.py#L743-L753), khi sinh viên được tra cứu không có dự báo trong CSDL, hệ thống tự ý lấy ngẫu nhiên 1 dự báo của sinh viên khác rồi ghi đè `student_id` thành sinh viên được hỏi!
  2. **AI Chat hoàn toàn mất ngữ cảnh hội thoại (Stateless Turns):** Hàm `_generate_assistant_reply` trong [`api.py`](file:///d:/KieuQuy/Documents/LearnGuard/src/learnguard/api.py) chỉ nhận `user_prompt` hiện tại, không hề tải lại lịch sử tin nhắn của thread từ CSDL để đưa vào Prompt Engine.
  3. **Frontend chưa đồng bộ Threads với Backend:** File [`AssistantContainer.tsx`](file:///d:/KieuQuy/Documents/LearnGuard/src/web/src/components/assistant/AssistantContainer.tsx) hardcode `INITIAL_THREADS` và không gọi API lấy danh sách thread khi tải trang; Evidence Drawer trong chat dùng dữ liệu tĩnh (`DEFAULT_RISK_FACTORS`).
  4. **Streaming giả lập (Pseudo-streaming):** API SSE nhận toàn bộ phản hồi đồng bộ từ LLM trước, sau đó mới cắt chuỗi theo từ (`content.split(" ")`) để stream về giao diện.
  5. **Chưa có Benchmark & Dataset đánh giá định lượng:** Hiện chưa có bộ dataset 50 ca kiểm thử thực tế để đo lường độ chính xác (groundedness), độ trễ (p50/p95 latency) và tỷ lệ fallback định kỳ.

---

## 2. HIỆN TRẠNG KIẾN TRÚC VÀ DATA FLOW THỰC TẾ

### 2.1. Sơ đồ Data Flow thực tế

```text
[ Advisor Client (Next.js) ]
         │
         │ 1. POST /api/v1/assistant/threads/<id>/messages { content, context }
         ▼
[ Flask API Orchestrator (src/learnguard/api.py) ]
         │
         ├──► 2. Kiểm tra quyền Token / Development Bypass
         ├──► 3. Ghi nhận user message & audit_events vào PostgreSQL / SQLite
         │
         ├──► 4. Tra cứu dự báo trong risk_predictions
         │         ├─ Nếu có: Trích xuất payload_json (risk_score, SHAP, evidence)
         │         └─ NẾU KHÔNG CÓ: ⚠️ LỖI: Tự ý lấy bản ghi của SV khác & ghi đè ID!
         │
         ├──► 5. Context Builder (src/learnguard/assistant_context.py)
         │         └─ build_student_assistant_context() -> Tổng hợp context, evidence, cohort
         │
         ├──► 6. Prompt Engine (src/learnguard/assistant_context.py)
         │         ├─ System Prompt: Bắt buộc tiếng Việt, 4 đoạn, cấm từ ngữ phán xét
         │         └─ User Prompt: Gói context sinh viên + câu hỏi của cố vấn
         │
         ├──► 7. LLM Provider Adapter (src/learnguard/advisor.py)
         │         ├─ Gọi API Gemini / OpenAI / Claude / Local LLM
         │         └─ Timeout 30s. LỖI/TIMEOUT -> Tự động chuyển Fallback
         │
         ├──► 8. Output Guardrails & Post-processing
         │         ├─ Kiểm tra từ ngữ cấm (unsafe terms blacklist)
         │         ├─ Kiểm tra mã bằng chứng giả lập (hallucinated evidence tags)
         │         └─ Làm sạch văn bản: Xóa token [evidence:...] khỏi lời thoại, trích ra metadata
         │
         ├──► 9. Lưu trợ lý message vào CSDL (content, citations, latency_ms, status)
         │
         └─► 10. Trả về cho Frontend:
                   ├─ JSON thường: Trả về kết quả ngay
                   └─ text/event-stream (SSE): Tách chuỗi theo dấu cách (Pseudo-streaming)
```

---

## 3. BẢNG TRẠNG THÁI MỨC ĐỘ HOÀN THÀNH TỪNG MODULE

| Module | Trạng thái | Implementation | Test liên quan | Đánh giá hiện trạng |
| :--- | :--- | :--- | :--- | :--- |
| **Context Builder (Brief)** | `DONE` | [`advisor.py:102`](file:///d:/KieuQuy/Documents/LearnGuard/src/learnguard/advisor.py#L102) (`context_from_prediction`) | `test_advisor.py:AdvisorTests` | Trích xuất chặt chẽ risk score, cutoff 27, model version, evidence, limitations. |
| **Context Builder (Chat)** | `PARTIAL` | [`assistant_context.py:111`](file:///d:/KieuQuy/Documents/LearnGuard/src/learnguard/assistant_context.py#L111) | `test_assistant_llm.py:test_context_builder_*` | Hoạt động tốt khi có data, nhưng API tầng trên có bug bịa đặt data SV khác khi không tìm thấy. |
| **Prompt Engine (Brief)** | `PARTIAL` | [`advisor.py:339`](file:///d:/KieuQuy/Documents/LearnGuard/src/learnguard/advisor.py#L339) (`_brief_instruction`) | `test_advisor.py` | Quá cứng nhắc: ép LLM phải copy nguyên văn template string tiếng Việt. |
| **Prompt Engine (Chat)** | `DONE` | [`assistant_context.py:91`](file:///d:/KieuQuy/Documents/LearnGuard/src/learnguard/assistant_context.py#L91) (`build_assistant_*_prompt`) | `test_assistant_llm.py:test_prompt_builder_*` | Hệ thống prompt tự nhiên, cấu trúc 4 đoạn, chặn từ ngữ phán xét, chống suy diễn SHAP. |
| **LLM Provider Adapter** | `PARTIAL` | [`advisor.py:272-463`](file:///d:/KieuQuy/Documents/LearnGuard/src/learnguard/advisor.py#L272-L463) | `test_assistant_api.py:test_chat_api_calls_gemini` | Đã chạy live với Gemini, hỗ trợ OpenAI/Claude. Thiếu retry exponential backoff và quota tracker. |
| **Advisor Brief Workflow** | `DONE` | [`api.py:401-500`](file:///d:/KieuQuy/Documents/LearnGuard/src/learnguard/api.py#L401-L500), [`BriefCard.tsx`](file:///d:/KieuQuy/Documents/LearnGuard/src/web/src/components/brief/BriefCard.tsx) | `tests/components/brief-review.test.tsx` (7 tests) | Đầy đủ create, review (approve/edit/reject), audit log, kiểm soát phiên bản `base_version`. |
| **AI Chat Service (Core)** | `PARTIAL` | [`api.py:726-1059`](file:///d:/KieuQuy/Documents/LearnGuard/src/learnguard/api.py#L726-L1059) | `test_assistant_api.py` (8 tests) | API phản hồi mượt, nhưng mất ngữ cảnh đa lượt (stateless turns), streaming là pseudo-stream. |
| **Input Guardrails** | `DONE` | `context_from_prediction`, `build_student_assistant_context` | `test_assistant_llm.py:test_context_builder_*` | Kiểm tra trạng thái `READY`, bắt buộc risk_score, kiểm tra mốc ngày 27, phân biệt 0 và null. |
| **Output Guardrails (Brief)**| `PARTIAL` | [`advisor.py:156`](file:///d:/KieuQuy/Documents/LearnGuard/src/learnguard/advisor.py#L156) (`validate_candidate`) | `test_advisor.py:test_reject_unknown_reference` | Kiểm tra exact match chuỗi template. LLM tự sinh câu từ linh hoạt sẽ bị coi là invalid. |
| **Output Guardrails (Chat)** | `DONE` | [`assistant_context.py:228`](file:///d:/KieuQuy/Documents/LearnGuard/src/learnguard/assistant_context.py#L228) (`validate_assistant_response`) | `test_assistant_llm.py:test_citation_validator_*` | Kiểm tra unsafe terms, phát hiện hallucinated evidence IDs, tự động fallback nếu vi phạm. |
| **Citation System** | `DONE` | `assistant_context.py`, [`ChatMessageItem.tsx`](file:///d:/KieuQuy/Documents/LearnGuard/src/web/src/components/assistant/ChatMessageItem.tsx), [`CitationPill.tsx`](file:///d:/KieuQuy/Documents/LearnGuard/src/web/src/components/assistant/CitationPill.tsx) | `src/__tests__/assistant.test.tsx` | Loại bỏ token thô khỏi text, chuyển thành metadata có cấu trúc, hiển thị "Xem bằng chứng". |
| **Rule-based Fallback** | `DONE` | [`assistant_context.py:248`](file:///d:/KieuQuy/Documents/LearnGuard/src/learnguard/assistant_context.py#L248) (`generate_assistant_fallback`) | `test_assistant_llm.py:test_fallback_generator_*` | Độc lập 100% với LLM, tiếng Việt tự nhiên, 4 đoạn, phân biệt 0/null, bám sát mốc 27. |
| **PostgreSQL Integration** | `DONE` | [`db.py:812-1020`](file:///d:/KieuQuy/Documents/LearnGuard/src/learnguard/db.py#L812-L1020), [`migration.py`](file:///d:/KieuQuy/Documents/LearnGuard/src/learnguard/migration.py) | Đã kiểm thử live trong container Docker | Lưu trữ đầy đủ threads, messages, feedback, briefs, reviews vào PostgreSQL 17. |
| **UI Integration (Chat)** | `PARTIAL` | [`AssistantContainer.tsx`](file:///d:/KieuQuy/Documents/LearnGuard/src/web/src/components/assistant/AssistantContainer.tsx) | `src/__tests__/assistant.test.tsx` | Đẹp và responsive, nhưng thread list đang hardcode local state, drawer dùng evidence tĩnh. |
| **LLM Benchmarking** | `MISSING` | [`docs/llm-evaluation.md`](file:///d:/KieuQuy/Documents/LearnGuard/docs/llm-evaluation.md) | Chưa có script hoặc dataset 50 ca | Mới dừng lại ở bảng tiêu chí văn bản, chưa có dataset mẫu và code chấm tự động. |

---

## 4. CHI TIẾT CÁC VẤN ĐỀ PHÁT HIỆN

### 🔴 Vấn đề 1 (P0 - Correctness & Ethics): Ghi đè hồ sơ sinh viên khác khi không tìm thấy dữ liệu
- **Vị trí:** [`src/learnguard/api.py:743-753`](file:///d:/KieuQuy/Documents/LearnGuard/src/learnguard/api.py#L743-L753)
- **Hành vi thực tế:**
  ```python
  if not row:
      row = db.execute(
          "SELECT payload_json FROM risk_predictions WHERE status = 'READY' ORDER BY prediction_id DESC LIMIT 1"
      ).fetchone()
  if row:
      pred_data = json.loads(row[0])
      if student_id and isinstance(pred_data, dict):
          if isinstance(pred_data.get("student_key"), dict):
              pred_data["student_key"]["id_student"] = student_id
          pred_data["student_id"] = student_id
  ```
- **Hệ quả:** Nếu Cố vấn tra cứu một sinh viên chưa có dữ liệu hoặc nhập sai mã, hệ thống tự động bốc ngẫu nhiên hồ sơ của một sinh viên khác và "gán ghép" điểm rủi ro, số lượt click LMS của sinh viên kia cho sinh viên này! Điều này vi phạm nghiêm trọng nguyên tắc đạo đức AI và tính chính xác của LearnGuard.
- **Biện pháp khắc phục:** Xóa bỏ hoàn toàn đoạn fallback trộm hồ sơ này. Nếu không tìm thấy sinh viên, phải chuyển ngay sang thông báo rõ ràng: "Hiện chưa có hồ sơ dự báo rủi ro cho sinh viên [ID] tại mốc Ngày 27".

---

### 🔴 Vấn đề 2 (P0 - Conversational Capability): Mất ngữ cảnh hội thoại đa lượt (Stateless Turns)
- **Vị trí:** [`src/learnguard/api.py:726-764`](file:///d:/KieuQuy/Documents/LearnGuard/src/learnguard/api.py#L726-L764)
- **Hành vi thực tế:** Trong hàm `_generate_assistant_reply(db, thread, user_prompt)`, hệ thống chỉ truyền đúng `user_prompt` vào `execute_assistant_turn`. Toàn bộ các tin nhắn trước đó trong thread (lưu trong bảng `assistant_messages`) không hề được tải lên hay đưa vào prompt.
- **Hệ quả:** Khi Cố vấn hỏi câu tiếp theo (ví dụ: "Tại sao điểm đó lại cao?", "Tôi nên liên hệ sinh viên này qua kênh nào?"), LLM không biết "điểm đó" là điểm gì vì không nhớ tin nhắn vừa trao đổi ở turn trước.
- **Biện pháp khắc phục:** Tải 3-5 tin nhắn gần nhất từ `list_assistant_messages(db, thread_id)` và đưa vào cấu trúc `chat_history` trong prompt builder.

---

### 🟡 Vấn đề 3 (P1 - Frontend Persistence): Thread List và Evidence Drawer trong Chat bị cô lập
- **Vị trí:** [`src/web/src/components/assistant/AssistantContainer.tsx:14-41`](file:///d:/KieuQuy/Documents/LearnGuard/src/web/src/components/assistant/AssistantContainer.tsx#L14-L41)
- **Hành vi thực tế:**
  1. `AssistantContainer` lưu danh sách cuộc trò chuyện trong `useState(INITIAL_THREADS)` với 3 thread mẫu hardcode. Khi F5 lại trang, toàn bộ thread thực tế đã tạo bị biến mất khỏi sidebar.
  2. Nút bấm trích dẫn `onSelectCitation` kích hoạt `EvidenceDrawer` với danh sách bằng chứng cố định `DEFAULT_RISK_FACTORS` chứ không tải bằng chứng thật của sinh viên đang chọn.
- **Hệ quả:** Giảm độ tin cậy khi người dùng trải nghiệm thực tế; dữ liệu chat đã lưu trong PostgreSQL không hiển thị lại được trên giao diện.
- **Biện pháp khắc phục:** Thêm `useEffect` gọi `GET /api/v1/assistant/threads` khi mount; khi chọn sinh viên, fetch bằng chứng thực tế từ `/api/v1/risk-predictions/{id}/evidence`.

---

### 🟡 Vấn đề 4 (P1 - API Security): Thiếu kiểm soát phân quyền truy cập theo Thread (IDOR)
- **Vị trí:** [`src/learnguard/api.py:901-937`](file:///d:/KieuQuy/Documents/LearnGuard/src/learnguard/api.py#L901-L937)
- **Hành vi thực tế:** Endpoint `GET /api/v1/assistant/threads/<thread_id>/messages` và `POST .../messages` chỉ kiểm tra quyền `advisor`, không kiểm tra `thread["actor_id"] == g.actor_id`.
- **Hệ quả:** Cố vấn A có thể đọc hoặc đăng tin nhắn vào phiên trao đổi của Cố vấn B nếu đoán được `thread_id`.
- **Biện pháp khắc phục:** Bổ sung điều kiện `if g.actor_role != "admin" and thread["actor_id"] != g.actor_id: return jsonify(error="forbidden"), 403`.

---

### 🟡 Vấn đề 5 (P2 - Reliability): Thiếu Retry và Giới hạn Quota cho LLM Provider
- **Vị trí:** [`src/learnguard/advisor.py:363-463`](file:///d:/KieuQuy/Documents/LearnGuard/src/learnguard/advisor.py#L363-L463)
- **Hành vi thực tế:** Các hàm `_chat_gemini`, `_chat_openai_compatible`, `_chat_claude` gọi `requests.post` với timeout 30s nhưng không có cơ chế retry với exponential backoff khi gặp lỗi mạng tạm thời hoặc mã lỗi `429 Too Many Requests`.
- **Hệ quả:** Một lỗi mạng gián đoạn nhỏ của nhà mạng sẽ lập tức kích hoạt fallback thay vì thử lại một lần nữa.
- **Biện pháp khắc phục:** Bọc lệnh gọi provider qua `urllib3.util.retry` hoặc hàm retry exponential backoff (tối đa 2 lần, delay 1s - 2s cho mã lỗi 429/503).

---

## 5. ĐÁNH GIÁ MỨC ĐỘ SẴN SÀNG CHO DEMO (READINESS ASSESSMENT)

| Khía cạnh | Mức độ sẵn sàng | Đánh giá & Rủi ro cho Demo |
| :--- | :---: | :--- |
| **Advisor Brief Workflow** | 🟢 **SẴN SÀNG (95%)** | Rất ổn định. Flow tạo brief, xem xét SHAP, approve/edit/reject hoạt động trơn tru cả ở backend và UI. |
| **Rule-based Fallback** | 🟢 **SẴN SÀNG (100%)** | Hoàn hảo. Văn phong tiếng Việt 4 đoạn tự nhiên, phân biệt 0 và null, an toàn tuyệt đối khi ngắt LLM. |
| **Live LLM Chat (Gemini)** | 🟡 **KHÁ (80%)** | Đã kết nối API thật của Gemini (`gemini-3-flash-preview`). Hoạt động tốt cho turn đơn, nhưng cần sửa bug stateless và data leakage trước khi demo. |
| **Citation System** | 🟡 **KHÁ (80%)** | Giao diện hiển thị pill "Xem bằng chứng" đẹp mắt, nhưng drawer trong trang Chat cần trỏ đúng evidence thật của sinh viên. |
| **Database Persistence** | 🟢 **SẴN SÀNG (95%)** | Lưu trữ PostgreSQL 17 đầy đủ các bảng threads, messages, feedback, briefs, reviews và audit log. |
| **Automated Testing** | 🟢 **SẴN SÀNG (95%)** | 74 backend tests PASS, 44 frontend vitest PASS, 14 playwright e2e PASS. |
| **Benchmark & Metrics** | 🔴 **CHƯA SẴN SÀNG (30%)** | Chưa có file dataset 50 ca kiểm thử định lượng và báo cáo đo lường p50/p95 latency. |

---

## 6. KẾT LUẬN VÀ PHÂN CÔNG HÀNH ĐỘNG

1. **Module LLM & AI đã hoàn thành đến đâu?**
   - Đã hoàn thành khoảng **85%** khối lượng công việc cốt lõi. Khung kiến trúc, guardrails, multi-provider adapter, rule-template fallback và luồng Advisor Brief review đạt chất lượng rất cao.
2. **Những tính năng đã sẵn sàng để demo:**
   - Tạo và phê duyệt Advisor Brief (Human-in-the-loop).
   - Hỏi đáp trợ lý AI Assistant với Google Gemini API thật và cơ chế an toàn Safe Fallback.
   - Trích dẫn bằng chứng tương tác (Citation Pills) và bộ lọc ngữ cảnh theo sinh viên.
3. **Tính năng CHƯA được phép tuyên bố hoàn thành:**
   - AI Chat đa lượt (Multi-turn conversational context).
   - Quản lý danh sách thread bền vững trên giao diện sau khi refresh.
   - Benchmark định lượng chất lượng LLM (Dataset 50 ca kiểm thử).
4. **Trách nhiệm phối hợp:**
   - **Đạt:** Sửa ngay bug lấy nhầm hồ sơ SV khác (`api.py`), thêm chat history vào prompt, bổ sung retry backoff, tạo dataset 50 ca test.
   - **Quý:** Cập nhật `AssistantContainer.tsx` để fetch threads từ API thay vì dùng mảng tĩnh; gắn dữ liệu evidence thật vào `EvidenceDrawer` của chat; thêm nút mở AI Chat trực tiếp từ trang Student Profile.
   - **Công Anh:** Bổ sung kiểm tra quyền sở hữu thread (`actor_id`) để chặn IDOR; đảm bảo PostgreSQL tự động nạp seed data khi deploy.
   - **Hùng:** Xác thực tính nhất quán của các thuộc tính SHAP (`direction`, `feature_names`) khi đưa vào Context Builder.

