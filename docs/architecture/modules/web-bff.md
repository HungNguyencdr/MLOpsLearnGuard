# Web và Backend for Frontend

**Ranh giới:** `src/web/` là ứng dụng Next.js mà cố vấn sử dụng. Thiết kế gốc vẽ Streamlit Dashboard; implementation hiện dùng Next.js, xem [ADR 0001](../adr/0001-nextjs-web-bff.md). Web hiển thị kết quả đã lưu và gửi thao tác review/case qua backend; nó không nạp OULAD, suy luận ML hoặc giữ kết nối DB trực tiếp.

## Thành phần và đường dẫn

| Thành phần | Đường dẫn | Vai trò |
|---|---|---|
| Pages/layout | `src/web/src/app/` | `/dashboard`, `/students`, `/students/[enrollmentId]`, `/assistant`; `layout.tsx` dựng khung chung. |
| Dashboard | `components/overview/`, `components/common/`, `CohortSelector.tsx` | Chọn cohort, tổng hợp số liệu, danh sách dự báo. |
| Hồ sơ | `components/students/`, `components/predictions/`, `components/evidence/` | Danh sách, điểm/ngưỡng, yếu tố SHAP và nguồn bằng chứng. |
| Brief/case | `components/brief/`, `components/cases/` | Review brief, quyết định, intervention, follow-up. |
| Assistant | `components/assistant/`, `hooks/useAssistantChat.ts` | Hội thoại, stream, citation và feedback. |
| Client và BFF | `lib/client.ts`, `lib/api.ts`, `app/api/` | Browser gọi route cùng origin; server Next.js chuyển tiếp tới Flask. |
| Dữ liệu trình bày | `lib/types.ts`, `lib/presentation.ts`, `types/assistant.ts` | Kiểu response và định dạng nhãn/giá trị. |

`app/page.tsx` chuyển `/` sang `/dashboard`. `app/students/[enrollmentId]/page.tsx` truyền tham số URL vào `PredictionDetail` dưới tên `predictionId`; URL không tự chứng minh có entity `student_enrollment` tương ứng trong DB. `CohortContext.tsx` giữ cohort đang chọn ở frontend.

## Giao diện qua BFF

Các component client dùng `requestJson()` gọi `/api/...`. Những route Next.js theo tài nguyên dùng `backendFetch()` để chuyển tới Flask `/api/v1/...`. Route `app/api/v1/[...path]/route.ts` proxy tổng quát các method và được hook assistant sử dụng. Token backend được thêm ở server Next.js, không đặt trong payload UI. Khi thay đổi endpoint, cần kiểm tra route Next.js, kiểu ở `lib/types.ts` và response trong `api.py` cùng lúc.

**Giới hạn:** `AssistantContainer.tsx` hiện khởi tạo thread, context và risk factors mẫu tại client; hook mặc định vẫn gửi tin nhắn tới backend. Các giá trị ban đầu không đại diện cho dữ liệu DB đã tải. `src/web/src/auth.ts` có đường token local mặc định và `assertSameOrigin()` trả ngay; không xem UI/BFF hiện tại là bằng chứng đã hoàn tất session/origin enforcement cho production.

## Kiểm chứng

`src/web/tests/components/` kiểm tra hiển thị và tương tác; `src/web/tests/e2e/` kiểm tra luồng cố vấn với mock API. CI chạy lint, typecheck, unit tests, build và Playwright E2E mock. Các bài này không chứng minh chất lượng model, tính đúng của OULAD hay chính sách quyền trên môi trường production.
