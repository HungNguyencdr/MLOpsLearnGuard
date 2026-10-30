# Feature schema `oulad-notebook-day27-v1`

Đơn vị dự báo: `(id_student, code_module, code_presentation)`. Engine chính tái tạo 33 input theo `scripts/ouladdataminer.ipynb`. Cohort gồm sinh viên không có `date_unregistration` hoặc rút sau ngày 27. Nhãn: `Fail/Withdrawn = 1`, còn lại `0`; `final_result` không đi vào model.

| Nhóm | Feature | Nguồn và phép tính |
|---|---|---|
| Sinh viên | `gender`, `region`, `highest_education`, `imd_band`, `age_band`, `num_of_prev_attempts`, `studied_credits`, `disability` | `studentInfo` |
| Đăng ký | `date_registration` | `studentRegistration` |
| VLE | `vle_total_clicks`, `vle_active_days`, `vle_distinct_resources` | Tổng click, số ngày, số `id_site` khác nhau trong ngày 0–27 |
| VLE theo hoạt động | 18 cột `vle_click_<activity_type>` | Tổng `sum_click` từ `studentVle` nối `vle`, ngày 0–27 |
| Bài nộp | `assess_submitted_count`, `assess_avg_score`, `assess_avg_days_late` | `studentAssessment` nối `assessments`, lọc `date_submitted` ngày 0–27 |

Không có VLE hay bài nộp được điền 0 như notebook. Danh sách 18 loại hoạt động và thứ tự toàn bộ 33 cột nằm trong `src/learnguard/contracts.py` và trùng với `feature_names_in_` của hai file `.pkl`.

**Giới hạn thời gian:** OULAD không có thời điểm điểm bài tập được công bố. `assess_avg_score` có thể chứa thông tin chưa biết ở cuối ngày 27 dù bài được nộp trước đó. Giữ feature này để khớp đúng model đã cung cấp, đồng thời gắn cảnh báo temporal leakage vào dự báo.
