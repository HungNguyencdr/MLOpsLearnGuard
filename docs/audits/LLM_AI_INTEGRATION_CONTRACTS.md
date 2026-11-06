# ĐẶC TẢ HỢP ĐỒNG TÍCH HỢP (INTEGRATION CONTRACTS) — MODULE LLM & AI

**Ngày cập nhật:** 06/11/2026  
**Mục đích:** Ghi nhận chính xác các Interface, Schema, API Endpoints và ranh giới trách nhiệm giữa các thành viên: **Đạt** (LLM/AI), **Hùng** (ML/Data), **Công Anh** (Backend/DB/Auth) và **Quý** (Frontend Web).

---

## 1. TỔNG HỢP TRẠNG THÁI HỢP ĐỒNG (CONTRACT STATUS SUMMARY)

| STT | Tên hợp đồng tích hợp | Bên cung cấp | Bên sử dụng | Trạng thái | Mức độ nhất quán |
| :---: | :--- | :---: | :---: | :---: | :--- |
| **1** | Prediction & SHAP -> Context Builder | Hùng | Đạt | **ĐÃ CHỐT** | Nhất quán qua `RiskPrediction` model và `payload_json`. |
| **2** | Evidence Registry -> Context Builder | Hùng / Công Anh | Đạt | **ĐÃ CHỐT** | Nhất quán qua danh sách `risk_factors` (có `evidence_id`, `feature`, `observed_value`, `shap_value`). |
| **3** | Context Builder -> Prompt Engine | Đạt | Đạt | **ĐÃ CHỐT** | Nhất quán qua `build_student_assistant_context` -> `build_assistant_user_prompt`. |
| **4** | AI Service -> Flask Backend API | Đạt | Công Anh | **CẦN SỬA ĐỔI** | Cần loại bỏ bug ghi đè dữ liệu SV khác khi không tìm thấy record. |
| **5** | Advisor Brief -> Human Review | Đạt / Công Anh | Quý | **ĐÃ CHỐT** | Rất chuẩn hóa: hỗ trợ `approve`, `edit`, `reject` với kiểm soát xung đột phiên bản `base_version` (409). |
| **6** | AI Chat -> Frontend UI | Đạt / Công Anh | Quý | **CHƯA ĐỒNG BỘ** | API Backend hỗ trợ SSE streaming và lưu thread, nhưng Frontend `AssistantContainer` đang dùng state tĩnh. |
| **7** | Citation Metadata Contract | Đạt | Quý | **ĐÃ CHỐT** | Nhất quán: Trích dẫn nằm trong metadata `citations: ["ev-..."]`, text đã được làm sạch hoàn toàn. |
| **8** | Fallback & Error Policy | Đạt | Quý | **ĐÃ CHỐT** | Nhất quán: Khi có lỗi/fallback, trả về `generation_method: rule_template`, frontend hiển thị badge "Chế độ dự phòng". |
| **9** | Auth & Access Boundaries | Công Anh | Đạt / Quý | **CẦN BỔ SUNG** | Đã có role-check `advisor`/`admin`, nhưng thiếu kiểm tra quyền sở hữu thread (`actor_id`). |

---

## 2. CHI TIẾT CÁC HỢP ĐỒNG TÍCH HỢP

### 2.1. Hợp đồng 1: Prediction & SHAP -> Context Builder
- **Bên cung cấp:** Hùng (ML Pipeline)  
- **Bên tiêu thụ:** Đạt (AI Context Builder)  
- **Schema hợp đồng (JSON Schema):**
```typescript
interface PredictionPayload {
  prediction_id: string;
  status: "READY" | "INSUFFICIENT_DATA" | "FAILED";
  cutoff_day: 27;
  risk_score: number;      // Float [0.0, 1.0]
  threshold: number;       // Default: 0.4004 (LGBM) hoặc 0.3596 (LR)
  model_version: string;   // Ví dụ: "notebook-lgb-a28d5c11ccc6"
  student_key: {
    id_student: string;
    code_module: string;
    code_presentation: string;
  };
  risk_factors: Array<{
    evidence_id: string;   // Định dạng: "ev-vle-..." hoặc "ev-assess-..."
    feature: string;       // Thuộc 33 features OULAD
    observed_value: number | string;
    shap_value: number;    // > 0: Tăng rủi ro; < 0: Giảm rủi ro
  }>;
  limitations: string[];
}
```
- **Ràng buộc:**
  - `status` bắt buộc phải là `"READY"`.
  - Mốc `cutoff_day` cố định là `27`.
  - `observed_value` nếu là `0` phải giữ nguyên số `0`, không được chuyển thành `null` hay bỏ trống.

---

### 2.2. Hợp đồng 2: Context Builder -> Prompt Engine
- **Nội bộ module:** Đạt phụ trách  
- **Cấu trúc dữ liệu trung gian (AssistantContext):**
```python
{
    "student_id": "2065691",
    "module": "AAA",
    "presentation": "2013J",
    "cutoff_day": 27,
    "risk_score": 0.9304,
    "threshold": 0.4004,
    "model_version": "notebook-lgb-a28d5c11ccc6",
    "valid_evidence": {
        "ev-vle-01": {
            "feature": "vle_active_days_0_27",
            "observed_value": 0,
            "shap_value": 0.285,
            "direction": "Tăng rủi ro"
        }
    },
    "cohort_stats": {...},
    "case_history": {...},
    "allowed_support_options": [...],
    "limitations": [...]
}
```
- **Nguyên tắc biên dịch Prompt:**
  - Không truyền trực tiếp raw feature key cho LLM mà dịch sang tiếng Việt tự nhiên qua từ điển `FEATURE_LABELS`.
  - Bao bọc câu hỏi của người dùng vào khối delimiter riêng biệt để chống prompt injection.

---

### 2.3. Hợp đồng 3: Advisor Brief -> Human Review
- **Endpoint 1 (Tạo/Lấy Brief):** `POST|GET /api/v1/risk-predictions/<prediction_id>/advisor-briefs`
- **Endpoint 2 (Đánh giá Brief):** `POST /api/v1/advisor-briefs/<brief_id>/reviews`
- **Request Body (Review):**
```json
{
  "base_version": 1,
  "decision": "approve",
  "reason": "Đã trao đổi với sinh viên qua email, xác nhận khó khăn kỹ thuật.",
  "edited_text": "Nội dung cố vấn đã chỉnh sửa (nếu decision = 'edit')"
}
```
- **Response Body (Thành công 200/201):**
```json
{
  "brief_id": "brief-98a2f1b0...",
  "prediction_id": "333652dbcfe0f3e597cfc11f",
  "status": "BRIEF_VALIDATED",
  "version": 2,
  "summary": "Mô hình notebook-lgb... ước tính điểm rủi ro 93.0%...",
  "observations": [
    {
      "text": "vle_active_days_0_27 = 0 trong snapshot ngày 27.",
      "evidence_refs": ["ev-vle-01"]
    }
  ],
  "requires_human_review": true,
  "generation_method": "llm",
  "latest_review": {
    "decision": "approve",
    "actor_id": "advisor-1",
    "created_at": "2026-11-06T12:00:00Z"
  }
}
```
- **Xử lý xung đột phiên bản (Concurrency Conflict):**
  - Trả về `HTTP 409 Conflict` nếu `base_version` gửi lên không khớp với phiên bản hiện tại trong CSDL.

---

### 2.4. Hợp đồng 4: AI Chat API -> Frontend UI
- **Endpoint 1 (Tạo Thread):** `POST /api/v1/assistant/threads`
  - Body: `{ "student_id": "2065691", "module_code": "AAA", "presentation_code": "2013J", "title": "Tra cứu SV..." }`
  - Response: `{ "thread_id": "th-13e5f0b3a79d", "title": "...", "created_at": "..." }`
- **Endpoint 2 (Lấy danh sách Threads):** `GET /api/v1/assistant/threads`
  - Response: `{ "items": [ { "thread_id": "...", "title": "...", "message_count": 4, "student_id": "..." } ], "count": 1 }`
- **Endpoint 3 (Gửi tin nhắn):** `POST /api/v1/assistant/threads/<thread_id>/messages`
  - Headers: `Accept: text/event-stream` (nếu stream) hoặc `application/json`
  - Body:
    ```json
    {
      "content": "Sinh viên này có các tín hiệu học tập nào đáng chú ý?",
      "stream": true,
      "context": {
        "student_id": "2065691",
        "module_code": "AAA",
        "presentation_code": "2013J"
      }
    }
    ```
- **SSE Stream Contract (`text/event-stream`):**
  - `event: metadata` -> `data: {"message_id": "msg-...", "model": "gemini-3-flash-preview", "status": "generating"}`
  - `event: token` -> `data: {"delta": "Theo dữ liệu "}`
  - `event: citations` -> `data: {"citations": ["ev-vle-01", "ev-assess-02"]}`
  - `event: done` -> `data: {"message_id": "msg-...", "latency_ms": 1250, "generation_method": "llm", "status": "completed"}`

---

### 2.5. Hợp đồng 5: Citation Metadata & Evidence Drawer Contract
- **Quy tắc phân tách hiển thị và dữ liệu:**
  1. Trong nội dung tin nhắn (`content`): **KHÔNG CHỨA** chuỗi kỹ thuật `[evidence:...]`.
  2. Bằng chứng được lưu độc lập trong mảng `citations: ["ev-id-1", "ev-id-2"]`.
  3. Frontend render dưới dạng Badge/Pill: `⚡ Xem bằng chứng`.
  4. Khi Cố vấn bấm vào Pill:
     - Frontend gọi: `GET /api/v1/risk-predictions/<prediction_id>/evidence` để lấy chi tiết:
     ```json
     [
       {
         "evidence_id": "ev-vle-01",
         "feature": "vle_active_days_0_27",
         "label": "số ngày hoạt động trên hệ thống LMS",
         "observed_value": 0,
         "shap_value": 0.285,
         "direction": "Tăng rủi ro",
         "time_window": "Ngày 0 - Ngày 27"
       }
     ]
     ```
     - Mở component `EvidenceDrawer` hiển thị đúng giá trị thực tế của sinh viên đó.

---

### 2.6. Hợp đồng 6: Phân quyền & Ranh giới Bảo mật (Auth Boundaries)
- **Xác thực:** Bearer Token hoặc Session Cookie.
- **Vai trò hợp lệ:** `advisor` hoặc `admin`.
- **Ràng buộc phân quyền Thread (Cần bổ sung):**
  - Cố vấn chỉ được phép đọc/ghi vào thread do chính mình tạo ra (`actor_id == thread.actor_id`).
  - Quản trị viên (`admin`) có quyền kiểm tra toàn bộ thread phục vụ công tác giám sát chất lượng.
