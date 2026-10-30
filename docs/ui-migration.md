# Kiến trúc giao diện hiện hành

Giao diện chính là Next.js tại `src/web/`. Thiết kế được chuyển từ bản UI Figma Make mới nhất sang các component dùng dữ liệu Flask thật. Hai bản giao diện cũ đã được gỡ khỏi dự án. Sơ đồ bốn lớp gốc nằm ở [architecture.drawio](reference/architecture.drawio).

| Lớp | Mã nguồn | Vai trò |
| --- | --- | --- |
| UI | `src/web/src/app`, `src/web/src/components` | Tổng quan, danh sách sinh viên, chi tiết dự báo, bằng chứng, brief, quyết định và follow-up |
| Core | `src/learnguard/api.py`, `db.py`, `contracts.py`; `src/web/src/app/api` | Flask API, lưu trữ, audit, hợp đồng dữ liệu; Next.js route handlers chuyển tiếp request từ trình duyệt |
| ML | `src/learnguard/data.py`, `ml.py` | 33 feature OULAD từ notebook, `.pkl` đã cung cấp, dự báo và SHAP evidence |
| Advisor | `src/learnguard/advisor.py` | Structured brief, kiểm tra đầu ra và fallback |

UI được tách theo luồng trong `src/web/src/components/`: `layout`, `overview`, `students`, `predictions`, `evidence`, `brief`, `cases`, `assistant`, `common`. `src/web/src/context` giữ cohort đang chọn; `src/web/src/lib` giữ kiểu dữ liệu, định dạng và API client.

Các màn Tổng quan và Sinh viên lấy cohort, tổng số, số vượt ngưỡng và hồ sơ từ API. Chi tiết dự báo lấy score, threshold và evidence của đúng bản ghi. Brief review, case decision, intervention và follow-up ghi về backend. Điểm và ngưỡng hiển thị theo phần trăm từ giá trị 0–1; bản ghi chưa `READY` không hiển thị điểm. Nhãn `SYNTHETIC DEMO` chỉ xuất hiện với dữ liệu demo.

Màn Trợ lý AI ghi rõ trạng thái thử nghiệm vì chưa có API chat. Next.js giữ bearer token ở server. Token chung trong cấu hình hiện chỉ phù hợp demo local; cần xác thực người dùng và phân quyền theo cố vấn trước khi dùng với dữ liệu thật.
