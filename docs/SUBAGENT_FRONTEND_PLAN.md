# LearnGuard — Kế hoạch Triển khai Subagent: Frontend UI/UX
> **Nhánh Git (Target Branch):** `feature/assistant-frontend`  
> **Nhánh cơ sở (Base Branch):** `frontend`  
> **Phụ trách (Lead):** Quý — Senior Frontend Engineer  
> **Tài liệu tham chiếu:** [docs/AI_ASSISTANT_PLAN.md](file:///d:/KieuQuy/Documents/LearnGuard/docs/AI_ASSISTANT_PLAN.md)

---

## 1. Mục tiêu và Phạm vi (Scope & Objectives)
Phát triển giao diện Trợ lý AI (LearnGuard AI Copilot) hiện đại, trực quan, tối ưu cho Cố vấn học tập:
1. **Thay thế Placeholder Hoàn toàn:** Thay thế `AssistantPlaceholder.tsx` bằng một trang làm việc hoàn chỉnh tại `src/web/src/app/assistant/page.tsx`.
2. **Quản lý Luồng Hỏi Đáp (Thread Management):**
   - Sidebar hiển thị danh sách hội thoại, tạo mới (+ New Thread), lọc theo sinh viên/cohort.
3. **Thanh Ngữ cảnh Nổi bật (Context Banner):**
   - Thể hiện rõ ngữ cảnh Cố vấn đang tra cứu (Sinh viên X, Mã học phần AAA, Kỳ 2013J, Điểm rủi ro, Cutoff Ngày 27). Hỗ trợ modal đổi ngữ cảnh.
4. **Trình phát Streaming Token (SSE Stream Hook):**
   - Viết hook `useAssistantChat` xử lý `EventSource` / `fetch` streaming `text/event-stream` với hiệu ứng gõ chữ mượt mà, hỗ trợ nút `Dừng sinh` (AbortController).
   - Tích hợp mock streamer cục bộ để kiểm thử UI mà không cần backend chạy thật.
5. **Interactive Citation Pills (`CitationPill.tsx`):**
   - Các thẻ `[evidence:ev-xxx]` được hiển thị dưới dạng Pill badge màu nổi bật (`⚡ ev-xxx`).
   - Khi Cố vấn nhấp vào Pill: Kích hoạt `EvidenceDrawer` có sẵn hiển thị thông tin snapshot thô và SHAP value tương ứng.
6. **Thẻ Gợi ý Nghiệp vụ (Suggested Prompt Chips):**
   - Hiển thị các câu hỏi gợi ý thông minh ("Tại sao rủi ro cao?", "So sánh với lớp?", "Đề xuất can thiệp?").
7. **Đảm bảo Responsive & Accessibility:**
   - Hoạt động mượt mà trên Mobile (375px), Tablet (768px), Desktop (1280px+).

---

## 2. Quy tắc Ranh giới Tệp tin (Strict File Boundaries)

### Tệp tin ĐƯỢC PHÉP tạo mới hoặc chỉnh sửa (Whitelisted Files):
- `src/web/src/types/assistant.ts` *(Tạo mới)*: Định nghĩa dữ liệu Typescript.
- `src/web/src/hooks/useAssistantChat.ts` *(Tạo mới)*: Hook kết nối và xử lý SSE Stream.
- `src/web/src/components/assistant/**` *(Tạo mới & cập nhật)*:
  - `AssistantContainer.tsx` *(Tạo mới)*
  - `AssistantSidebar.tsx` *(Tạo mới)*
  - `ContextBanner.tsx` *(Tạo mới)*
  - `ChatMessageList.tsx` *(Tạo mới)*
  - `ChatMessageItem.tsx` *(Tạo mới)*
  - `CitationPill.tsx` *(Tạo mới)*
  - `SuggestedPrompts.tsx` *(Tạo mới)*
  - `ChatComposer.tsx` *(Tạo mới)*
  - `AssistantPlaceholder.tsx` *(Có thể lưu trữ hoặc refactor)*
- `src/web/src/app/assistant/page.tsx`: Render `AssistantContainer`.
- `src/web/src/__tests__/assistant.test.tsx` *(Tạo mới)*: Unit tests cho các components.
- `src/web/e2e/assistant.spec.ts` *(Tạo mới)*: Playwright E2E tests.

### Tệp tin TUYỆT ĐỐI KHÔNG CHẠM (Forbidden Files):
- Tất cả các tệp Python trong `src/learnguard/**` *(Thuộc quyền Subagent AI và Backend)*.
- Tất cả các tệp trong `tests/**`.

---

## 3. Thiết kế Cấu trúc Dữ liệu Typescript (`src/web/src/types/assistant.ts`)

```typescript
export interface CitationItem {
  evidence_id: string;
  feature: string;
  observed_value: number | string;
  shap_value?: number;
  direction?: 'Tăng rủi ro' | 'Giảm rủi ro';
}

export interface AssistantMessage {
  id: string;
  sender: 'user' | 'assistant' | 'system';
  content: string;
  citations?: string[];
  generation_method?: 'llm' | 'rule_template' | 'mock';
  latency_ms?: number;
  validation_status?: string;
  created_at: string;
}

export interface AssistantThread {
  id: string;
  title: string;
  student_id?: string;
  module_code?: string;
  presentation_code?: string;
  updated_at: string;
  message_count: number;
}

export interface AssistantContext {
  student_id: string;
  module_code: string;
  presentation_code: string;
  cutoff_day: number;
  risk_score: number;
  threshold: number;
}
```

---

## 4. Thiết kế Hook Streaming SSE (`src/web/src/hooks/useAssistantChat.ts`)

Hook hỗ trợ cả hai chế độ:
- Chế độ Mock Cục bộ (dành cho phát triển song song khi Backend chưa hoàn thành).
- Chế độ Kết nối API Thật (`/api/v1/assistant/threads/[id]/messages`).

```typescript
export function useAssistantChat(threadId: string, initialContext?: AssistantContext) {
  const [messages, setMessages] = useState<AssistantMessage[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const abortControllerRef = useRef<AbortController | null>(null);

  const sendMessage = async (promptText: string) => {
    // 1. Append User Message
    // 2. Initialize Empty Assistant Message
    // 3. Initiate SSE connection / fetch with ReadableStream
    // 4. On token: update Assistant Message content
    // 5. On citations: attach citations list
    // 6. On done: finalize streaming state
  };

  const stopGeneration = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      setIsStreaming(false);
    }
  };

  return { messages, isStreaming, error, sendMessage, stopGeneration };
}
```

---

## 5. Tương tác Bằng chứng với `CitationPill.tsx`

Khi tin nhắn chứa định dạng `[evidence:ev-vle-01]`:
- Regex parser phân tách văn bản thành các đoạn text thông thường và component `<CitationPill evidenceId="ev-vle-01" />`.
- Khi người dùng nhấp vào Pill:
  - Gọi callback mở `EvidenceDrawer` (truyền `evidenceId` tương ứng).
  - Không làm gián đoạn hay mất vị trí thanh cuộn của cuộc hội thoại.

---

## 6. Kế hoạch Kiểm thử & Bộ Tests

### 6.1. Component Unit Tests (`src/web/src/__tests__/assistant.test.tsx`)
- Render giao diện `/assistant` với danh sách prompt gợi ý.
- Bấm gửi câu hỏi: Tin nhắn của người dùng lập tức xuất hiện.
- Token stream cập nhật nội dung tin nhắn và con trỏ nhấp nháy.
- Render đúng Citation Pill khi có tag trích dẫn.
- Bấm nút `Dừng sinh` (Stop Generation) dừng stream thành công.

### 6.2. Playwright E2E Tests (`src/web/e2e/assistant.spec.ts`)
- Mở trang `/assistant`.
- Kiểm tra Sidebar hiển thị danh sách cuộc trò chuyện.
- Gửi một câu hỏi từ Suggested Prompt.
- Kiểm tra tin nhắn AI phản hồi đầy đủ.
- Click vào một `CitationPill` kiểm tra Drawer bằng chứng mở ra.
- Kiểm tra responsive trên viewport mobile 375px: Sidebar tự động ẩn và ô nhập nằm sát đáy.

---

## 7. Checklist Nghiệm thu trước khi Tạo Pull Request
- [ ] Chạy `npm run lint` và `npm run typecheck` đạt 0 lỗi.
- [ ] Chạy `npm run test:unit` đạt 100% PASS.
- [ ] Giao diện responsive mượt mà trên Mobile (375px), Tablet (768px), Desktop (1280px+).
- [ ] Tuyệt đối không chỉnh sửa bất kỳ tệp tin backend hay python nào.
- [ ] Commit với message chuẩn: `feat(frontend): implement assistant workspace, sse streaming hook, and citation pills`.

