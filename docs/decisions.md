# Quyết định triển khai tạm thời

| ID | Quyết định hiện tại | Lý do | Cần xác nhận |
|---|---|---|---|
| D-01 | SQLite cho prototype | Chạy local dễ dàng | DB demo/deploy chính thức |
| D-02 | Feature chỉ dùng LMS clicks ngày 0–27 | Thời điểm công bố điểm assessment chưa có | Availability policy cho các nguồn khác |
| D-03 | Split theo `id_student`, seed cố định | Tránh cùng sinh viên rơi vào nhiều tập | Đánh giá theo kỳ học và cohort mới |
| D-04 | Chọn threshold trên validation bằng F1, sau đó khóa trước test | Có chính sách tái lập được | Reviewer capacity và mục tiêu recall |
| D-05 | Thiếu click rows vẫn có thể là 0; nếu không có snapshot hoặc sai schema thì abstain | Không suy diễn score từ dữ liệu không hợp lệ | Policy missingness chi tiết |
| D-06 | LLM tắt mặc định; fallback từ evidence đã lưu | Chưa có guidelines/provider được duyệt | Guidelines, provider, budget, quyền gửi dữ liệu |
| D-07 | Local token cho advisor/admin | Demo RBAC tối thiểu | Identity provider, scope, rotation |

Các mục trên là lựa chọn triển khai để code chạy được, chưa thay thế quyết định chính thức của nhóm.
