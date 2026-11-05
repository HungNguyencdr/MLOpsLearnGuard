# Feature schema `oulad-notebook-day27-v1`

Đơn vị dự báo: `(id_student, code_module, code_presentation)`. Engine hiện tại tái tạo 33 input theo `scripts/ouladdataminer.ipynb`. Cohort gồm sinh viên không có `date_unregistration` hoặc có ngày rút **lớn hơn 27**; rút ngày 27 bị loại. Nhãn được tạo từ `final_result`: `Fail` hoặc `Withdrawn` thành `1`, các giá trị khác thành `0`. `target` nằm trong CSV phục vụ kiểm tra/evaluation nhưng `predict_rows()` chỉ truyền allowlist `FEATURES` vào model; target không phải model input.

| Nhóm | Feature | Nguồn và phép tính |
|---|---|---|
| Sinh viên | `gender`, `region`, `highest_education`, `imd_band`, `age_band`, `num_of_prev_attempts`, `studied_credits`, `disability` | `studentInfo` |
| Đăng ký | `date_registration` | `studentRegistration` |
| VLE | `vle_total_clicks`, `vle_active_days`, `vle_distinct_resources` | Tổng click, số ngày, số `id_site` khác nhau trong ngày 0–27 |
| VLE theo hoạt động | 18 cột `vle_click_<activity_type>` | Tổng `sum_click` từ `studentVle` nối `vle`, ngày 0–27 |
| Bài nộp | `assess_submitted_count`, `assess_avg_score`, `assess_avg_days_late` | `studentAssessment` nối `assessments`, lọc `date_submitted` ngày 0–27 |

Sinh viên không có log VLE hoặc không có bài nộp trong cửa sổ được điền các feature đếm/tổng hợp tương ứng bằng `0`, khớp notebook. Các trường profile còn thiếu không được điền tại bước ETL; pipeline tiền xử lý trong pickle có thể xử lý missing value. Nếu một bài có `score` missing, phép tính mean có thể thành missing rồi bị `fillna(0)` gộp với score bằng 0; manifest hiện ghi số missing theo feature nhưng không giữ riêng trạng thái “điểm không có/chưa khả dụng”. Danh sách 18 loại hoạt động và thứ tự 33 cột nằm trong `src/learnguard/contracts.py` và được loader đối chiếu với `feature_names_in_` của hai pickle.

**Giới hạn thời gian:** OULAD không có thời điểm điểm bài tập được công bố. `assess_avg_score` lọc theo `date_submitted` 0–27 nhưng score có thể chỉ được ghi/công bố sau cutoff; availability chưa được chứng minh và nguy cơ temporal leakage còn nguyên. Feature được giữ để tương thích pickle hiện tại, không phải kết luận rằng model phù hợp cho pilot. `data_manifest.json` ghi `assessment_score_availability_verified=false`.

`prepare` băm từng CSV nguồn và output; `source_fingerprint` của từng snapshot được tạo từ checksum sáu CSV nguồn, schema và khóa prediction. Vì vậy cùng nguồn/schema cho ID ổn định, còn thay đổi nội dung nguồn tạo ID snapshot mới. Manifest ghi số hàng cohort, số không có activity, số không có lịch sử assessment và số missing theo feature.
