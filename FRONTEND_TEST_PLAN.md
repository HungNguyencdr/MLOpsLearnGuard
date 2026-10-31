# LearnGuard — Kế hoạch kiểm thử Frontend độc lập bằng Mock API

Ngày khảo sát: 2026-10-31 · Nhánh `frontend` · Dựa trên **working tree hiện tại**, gồm cả các thay đổi chưa commit. Đây là kế hoạch; chưa thêm test, package hoặc sửa code.

## 1. Hiện trạng từ repository

| Hạng mục | Quan sát từ code |
|---|---|
| Trang | `/dashboard`, `/students`, `/students/[enrollmentId]`, `/assistant`; `/` chuyển tới Dashboard (`src/web/src/app`). |
| Thành phần | `overview`, `students`, `predictions`, `evidence`, `brief`, `cases`, `assistant`, `layout`, `common` trong `src/web/src/components`. `CohortProvider` giữ cohort và xử lý lỗi/retry (`src/web/src/context/CohortContext.tsx`). |
| API frontend | Component gọi `/api/*` qua `requestJson` (`src/web/src/lib/client.ts`); Next route handlers chuyển tiếp sang Flask bằng `backendFetch` và token ở server (`src/web/src/lib/api.ts`). Dashboard lấy thống kê cùng top 5 bản ghi vượt ngưỡng; Students có tìm, lọc, sort, phân trang; Profile tải prediction, brief, case và evidence. |
| Evidence/citation | Brief có nút citation gọi `onSelectEvidence` (`src/web/src/components/brief/BriefCard.tsx:244-282`); Profile truyền `evidence_id` sang drawer (`PredictionDetail.tsx:39-45,88-105`); drawer chọn/highlight factor trùng ID và hỗ trợ Escape (`EvidenceDrawer.tsx:43-68,141`). Drawer đang dùng `prediction.risk_factors`; chưa fetch endpoint evidence để chứng minh raw source. |
| AI | `/assistant` chỉ render `AssistantPlaceholder`; textarea và nút gửi bị vô hiệu hóa (`AssistantPlaceholder.tsx:4-5`). Backend không có route chat; `advisor-briefs` và fallback là luồng khác. |
| Mock data | Không thấy fixture/mock API trong `src/web`; dữ liệu UI lấy từ API. `DEMO|2026J` có thể được ưu tiên nếu API trả về, nhưng không phải mock frontend (`CohortContext.tsx`). |
| Công cụ sẵn có | `src/web/package.json` có `lint`, `typecheck`, `build`; chưa có `test`, Vitest, Testing Library, Playwright hoặc jsdom trong `package.json`/lockfile. `.github/workflows/ci.yml` đã chạy `npm ci → lint → build` cho web, chưa chạy typecheck riêng hoặc frontend tests. `scripts/e2e_test.py` gọi HTTP backend/Next thật; không thay thế Mock E2E hay browser test. |
| Responsive | CSS có breakpoint 900px/560px, mobile nav, bảng cuộn ngang (`src/web/src/app/globals.css:1594-1745`). Đây là khai báo CSS, chưa phải bằng chứng layout đạt trên thiết bị. |

**Ưu tiên test:** P0 = luồng chính và lỗi có thể khiến cố vấn thấy/lưu sai hồ sơ; P1 = trạng thái và tương tác quan trọng; P2 = chi tiết UI, khả năng dùng và hiệu năng. Ưu tiên test không đồng nghĩa chức năng đã triển khai xong.

## 2. Công cụ và cấu trúc đề xuất

- **Vitest + React Testing Library + user-event + jsdom** cho component/hook. Dùng fixture TypeScript theo `src/web/src/lib/types.ts`; stub `fetch` hoặc `requestJson` ở ranh giới, không mock logic bên trong component. Chỉ thêm các package này khi bắt đầu task triển khai.
- **Playwright Chromium** cho một bộ Mock E2E nhỏ. Đăng ký `page.route('**/api/**', ...)` **trước khi mở trang**; mọi GET/POST của browser được trả từ state mock trong test. Request không có fixture phải làm test fail, không được rơi về Flask. Kiểm tra bằng giao diện và vai trò/nội dung, không dựa vào class CSS hoặc snapshot lớn.
- **Một nguồn fixture dùng chung** cho component và browser test: cohort `AAA|2014J`, 2–3 prediction (READY vượt ngưỡng, READY dưới ngưỡng, INSUFFICIENT_DATA), một brief `BRIEF_FALLBACK` có `evidence_refs` trùng `risk_factors[].evidence_id`, một brief đã edit/review, case/intervention mẫu. Không cần OULAD CSV, model `.pkl`, DB hay API key thật.
- Cấu trúc gọn: `src/web/tests/fixtures/` (factory + response mẫu), `src/web/tests/components/`, `src/web/tests/e2e/`, một setup Vitest và một cấu hình Playwright. Test case workflow có thể đặt cùng component Profile/Review; chưa cần MSW hoặc mock server riêng.
- Script dự kiến trong `src/web/package.json`: `test:unit`, `test:e2e:mock`; dùng `typecheck` đã có. Không thay thế `scripts/e2e_test.py` vì script đó kiểm tra tích hợp với service thật.

## 3. Component test cases — Vitest + React Testing Library

| ID | Ưu tiên | Component / tình huống | Kỳ vọng kiểm chứng |
|---|---|---|---|
| C01 | P0 | `OverviewDashboard`: cohort có số liệu và top 5 | Hiện tổng/READY/vượt ngưỡng từ `stats`, đúng 5 hàng flagged, link dẫn đúng `prediction_id`; không tự tạo số liệu. |
| C02 | P1 | Dashboard: đang tải, cohort rỗng, summary API lỗi | Phân biệt loading/empty/error; nút retry cohort gọi lại request; không hiển thị 0 như số liệu thành công khi lỗi. |
| C03 | P0 | `StudentDirectory`: tìm mã, status, risk-only, sort, pagination | Query gửi đúng `search/status/risk_only/sort_by/sort_dir/page`; đổi bộ lọc reset trang; hàng và tổng khớp response mới. |
| C04 | P1 | Students: response rỗng, lỗi/timeout, retry | Thông báo rỗng và lỗi khác nhau; không giữ danh sách cũ sau lỗi; retry nạp dữ liệu mới. |
| C05 | P0 | `PredictionDetail` READY | Tải đúng ID, hiển thị điểm/ngưỡng, limitations, evidence, brief và case workflow; link quay lại đúng trang. |
| C06 | P1 | Profile 404/503 hoặc `INSUFFICIENT_DATA` | Hiển thị lỗi/abstain đúng; không render thao tác brief/case khi prediction không READY. |
| C07 | P0 | `EvidenceDrawer` với `selectedEvidenceId` hợp lệ | Mở từ citation, highlight **đúng** factor có cùng ID, hiển thị observed value/nguồn/giới hạn; Escape đóng drawer. |
| C08 | P1 | Citation ID không thuộc prediction, evidence list rỗng | Không highlight nhầm factor; hiện trạng thái thiếu bằng chứng rõ. Kiểm tra này có thể bộc lộ gap UI hiện tại và cần sửa sau khi test được thêm. |
| C09 | P1 | Evidence keyboard | Nút mở/đóng dùng được bằng bàn phím; focus vào drawer khi mở, quay về nút kích hoạt khi đóng. Focus return/trap chưa thấy trong code, ghi nhận là test mục tiêu có thể đỏ ban đầu. |
| C10 | P0 | `BriefCard`: tạo brief và approve/edit/reject | POST đúng ID/body/version; sau edit hiển thị `revised_text`; approve/reject khóa action theo trạng thái; citation trong observations gọi đúng `evidence_id`. |
| C11 | P1 | Review 409, 422, 503/network error | 409 reload version nhưng giữ draft; lỗi lưu không hiển thị thành công hay tự hoàn tất review; retry không tạo bản ghi giả. |
| C12 | P1 | `CaseWorkflow` + intervention/follow-up | Quyết định `intervene` gửi owner/reason; sau thành công reload lịch sử; follow-up gắn đúng intervention; lỗi POST giữ dữ liệu nhập. |
| C13 | P0 | `AssistantPlaceholder` khi LLM/chat không có | Hiện rõ “chưa khả dụng”; textarea/nút gửi disabled; không gọi chat endpoint, không hiện câu trả lời/citation giả. |
| C14 | P2 | `CohortProvider` và `CohortSelector` | Chọn cohort đã lưu hợp lệ; fallback khi ID lưu cũ; 401/503 có lỗi và retry; không chọn lẫn cohort sau refresh. |

Để test component không phụ thuộc Backend, wrapper chỉ cung cấp `CohortProvider` khi component cần context; các test khác mock đúng ranh giới HTTP. Dùng `user-event` cho click/nhập/bàn phím và truy vấn theo role/label/text.

## 4. Mock E2E — Playwright

**Luồng P0 (một test chính, state mock xuyên suốt):**

1. Chặn tất cả `/api/*`; mở `/dashboard`, kiểm tra stats và hồ sơ ưu tiên của cohort mock.
2. Nhấn “Xem hồ sơ”; kiểm tra URL `/students/<prediction_id>`, điểm/ngưỡng và giới hạn dữ liệu.
3. Trả brief mock có citation khớp `evidence_id`; nhấn citation, xác nhận drawer mở và card đúng ID được chọn; đóng bằng Escape.
4. Đi tới `/assistant`; xác nhận thông báo chưa khả dụng, ô chat/nút gửi disabled và **không có request chat**. Quay lại hồ sơ.
5. Nhập lý do, thực hiện `edit` rồi `approve` bằng POST mock cập nhật version; kiểm tra bản đã chỉnh và trạng thái review. Không cần LLM thật.

**Các kịch bản bổ sung:** E01 P1 — Students tìm/lọc/sort/phân trang rồi vào đúng profile; E02 P1 — brief chưa có: POST tạo brief trả fallback rồi review; E03 P1 — 409 review giữ draft, 503 không báo thành công; E04 P1 — API cohort 503/timeout, trang rỗng và retry; E05 P2 — mobile 375px và tablet 768px: nav, bảng, drawer không che action chính. Với mỗi kịch bản, fixture và handler mock độc lập để tránh phụ thuộc thứ tự test.

**Giới hạn quan trọng:** `page.route` chặn request browser trước khi vào Next `/api` route handlers, nên Mock E2E kiểm tra UI và client contract, **không** xác minh Next proxy → Flask, DB, ML, SHAP, dữ liệu nguồn OULAD hay quyền backend. Citation test hiện chỉ chứng minh chọn đúng factor trong prediction; raw source và metadata từ endpoint evidence phải thuộc System E2E sau này.

## 5. Ma trận failure và chất lượng UI

| Tình huống | Ưu tiên | Cách mô phỏng / điều kiện đạt |
|---|---|---|
| Cohort/summary/profile API 401/404/503 và network reject | P0/P1 | Fulfill status hoặc reject `fetch`; trang phân biệt lỗi với dữ liệu rỗng, có đường retry/quay lại, không giữ thông tin sai cohort. |
| Timeout | P1 | Ở unit test, dùng fake timer cho `backendFetch`/AbortController; ở browser mock trả 504 để kiểm tra thông báo. Không chờ 10 giây thật mỗi test. |
| Response rỗng | P1 | Mock `items: []`, `total: 0`; không có hàng/điểm giả, pagination ẩn hoặc disabled đúng. |
| LLM không khả dụng | P0 | `/assistant` giữ placeholder disabled; brief mock `BRIEF_FALLBACK` có nhãn rõ; không giả lập hội thoại thành công khi code chưa có chat. |
| Lưu review thất bại hoặc xung đột | P0 | Mock 409/422/503; không đổi trạng thái review trước response 2xx, draft/lý do được giữ theo policy, có thông báo cụ thể. |
| Responsive | P1 | Playwright tại 375×812, 768×1024, 1440×900: nav và drawer dùng được, không tràn ngang ngoài vùng bảng; chụp ảnh chỉ khi fail để dễ chẩn đoán, không duy trì snapshot toàn trang. |
| Accessibility | P1 | Query theo role/label; tab tới CTA, Enter/Space kích hoạt, Escape đóng drawer, focus được trả về trigger; kiểm tra heading/label/alert. Chưa cần thêm công cụ a11y riêng ở vòng đầu. |
| Hiệu năng cơ bản | P2 | Fixture 20 hàng/trang và chuyển cohort nhiều lần; không render toàn bộ 27k bản ghi, không phát sinh request lặp vô hạn, không để spinner treo. Ghi baseline thời gian trên CI trước khi đặt ngưỡng cứng. |

## 6. Task triển khai và CI trên Pull Request

| Task | Ưu tiên | Phụ thuộc | Kết quả giao việc / nghiệm thu |
|---|---|---|---|
| T1 — Thiết lập test tối thiểu | P0 | Không cần Backend | Thêm dev dependencies đã nêu, cấu hình Vitest/jsdom, Playwright Chromium, script `test:unit`/`test:e2e:mock`, fixture typed; `npm ci` từ lockfile chạy được trên máy sạch. |
| T2 — Component tests cho luồng chính | P0 | T1 | C01, C03, C05, C07, C10, C13 xanh; fixture ID/citation/version nhất quán, không phụ thuộc DB/OULAD. |
| T3 — Failure/component tests | P1 | T1–T2 | C02, C04, C06, C08, C09, C11, C12, C14 và failure matrix; test đỏ do gap hiện có được tách thành issue sửa code, không bỏ qua im lặng. |
| T4 — Mock E2E | P0 | T1–T2 | Luồng Dashboard → Profile → Citation → AI Chat placeholder → Review chạy trên Next với toàn bộ `/api/*` bị mock; không khởi động Flask; request không mock làm test fail. |
| T5 — UI quality | P1/P2 | T4 | Chạy viewport/keyboard/focus và kiểm tra loading/error; lưu trace/screenshot chỉ khi fail. |
| T6 — CI PR gate | P0 | T1–T4 | Trong web job hiện có: `npm ci → lint → typecheck → test:unit → build → test:e2e:mock`. Cài Chromium cho Playwright, chạy Next từ build, không dùng Python/Flask/OULAD; upload trace khi fail. P0 test bắt buộc xanh trước merge; P1 test xanh khi chức năng tương ứng được chốt. |

Để tránh test quá nặng: bắt đầu với Chromium, một luồng E2E chính và fixture nhỏ; không thêm MSW, nhiều browser project, visual snapshot đại trà hoặc coverage gate tùy ý ở vòng đầu. Các task có thể giao riêng theo bảng, nhưng T1 phải hoàn tất trước phần còn lại.

## 7. Ranh giới với System E2E

| Mock Frontend E2E (kế hoạch này) | System E2E với Backend thật (sau này) |
|---|---|
| Kiểm tra React rendering, navigation, client request/response, lỗi, bàn phím và responsive với dữ liệu giả lập. | Kiểm tra Next proxy → Flask auth/DB → model `.pkl` → prediction/evidence/brief/review thực, audit và dữ liệu OULAD. |
| Có thể chạy trên PR không cần Flask, LLM, DB hoặc file OULAD; nhanh và tái lập. | Cần môi trường, fixture dữ liệu, token và chính sách LLM; chạy riêng trong gate tích hợp. |
| AI Chat chỉ được kiểm tra trạng thái disabled hiện tại. | Chat thật chỉ kiểm tra sau khi Backend/LLM có API và hợp đồng citation. |
| Citation khớp `evidence_id` trong prediction mock. | Phải đối chiếu nguồn dữ liệu/evidence thật và mốc thời gian; mock không chứng minh tính đúng của ML hay nguy cơ temporal leakage. |
