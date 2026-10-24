# Feature schema `vle-day27-v1`

Đơn vị: `(id_student, code_module, code_presentation)`. Cohort: đăng ký trước hoặc tại ngày 27, chưa rút trước hoặc tại ngày 27. `Withdrawn` chỉ được gắn nhãn at-risk nếu `date_unregistration > 27`; thiếu hoặc mâu thuẫn thì loại.

| Feature | Định nghĩa | Nguồn |
|---|---|---|
| `vle_clicks_days_0_27` | Tổng `sum_click` ngày 0–27 | `studentVle` |
| `vle_active_days_0_27` | Số ngày có event LMS | `studentVle` |
| `vle_clicks_week_1` … `week_4` | Tổng click trong ngày 0–6, 7–13, 14–20, 21–27 | `studentVle` |

Không có event LMS được biểu diễn bằng 0, không tự xem là lỗi dữ liệu. Feature không chứa `final_result`, `date_unregistration`, điểm assessment hay thông tin sau cutoff. Các cột `target` và khóa chỉ nằm trong snapshot phục vụ training, không đưa vào vector model.
