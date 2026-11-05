# Quyết định triển khai tạm thời

| ID | Quyết định hiện tại | Lý do | Cần xác nhận |
|---|---|---|---|
| D-01 | SQLite cho prototype | Chạy local dễ dàng | DB demo/deploy chính thức |
| D-02 | Engine chính dùng 33 feature của notebook, gồm điểm assessment | Khớp với `.pkl` đã cung cấp; thời điểm công bố điểm chưa có, có nguy cơ temporal leakage | Availability policy hoặc model mới không dùng điểm |
| D-03 | Model `.pkl` được huấn luyện với split theo dòng trong notebook | Giữ nguyên artifact người dùng cung cấp | Đánh giá lại theo sinh viên, kỳ học và cohort mới |
| D-04 | Threshold LightGBM 0,4004, LR 0,3596 từ validation F1 trong notebook | Tái sử dụng threshold cùng engine | Reviewer capacity và mục tiêu recall |
| D-05 | Thiếu click rows vẫn có thể là 0; nếu không có snapshot hoặc sai schema thì abstain | Không suy diễn score từ dữ liệu không hợp lệ | Policy missingness chi tiết |
| D-06 | LLM tắt mặc định; fallback từ evidence đã lưu | Chưa có guidelines/provider được duyệt | Guidelines, provider, budget, quyền gửi dữ liệu |
| D-07 | Bearer token riêng cho advisor/admin; production yêu cầu hai token khác nhau, >=32 ký tự. Actor audit suy ra từ credential, không lấy từ request header | RBAC tối thiểu cho pilot kín; token không được gửi xuống browser | Identity provider/OIDC, danh tính từng advisor, scope, rotation và xác thực người truy cập Next.js |

Các mục trên là lựa chọn triển khai để code chạy được, chưa thay thế quyết định chính thức của nhóm.
