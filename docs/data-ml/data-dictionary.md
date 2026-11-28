# Feature schema `oulad-notebook-day27-v1`

Đơn vị dự báo: `(id_student, code_module, code_presentation)`. Engine hiện tại tái tạo 33 input theo `scripts/ouladdataminer.ipynb`. Cohort gồm sinh viên không có `date_unregistration` hoặc có ngày rút **lớn hơn 27**; rút ngày 27 bị loại. Nhãn được tạo từ `final_result`: `Fail` hoặc `Withdrawn` thành `1`, các giá trị khác thành `0`. `target` nằm trong CSV phục vụ kiểm tra/evaluation nhưng `predict_rows()` chỉ truyền allowlist `FEATURES` vào model; target không phải model input.

| Nhóm | Feature | Nguồn và phép tính |
|---|---|---|
| Sinh viên | `gender`, `region`, `highest_education`, `imd_band`, `age_band`, `num_of_prev_attempts`, `studied_credits`, `disability` | `studentInfo` |
| Đăng ký | `date_registration` | `studentRegistration` |
| VLE | `vle_total_clicks`, `vle_active_days`, `vle_distinct_resources` | Tổng click, số ngày, số `id_site` khác nhau trong ngày 0–27 |
| VLE theo hoạt động | 18 cột `vle_click_<activity_type>` | Tổng `sum_click` từ `studentVle` nối `vle`, ngày 0–27 |
| Bài nộp | `assess_submitted_count`, `assess_cma_avg_score`, `assess_avg_days_late` | `studentAssessment` nối `assessments`, lọc `date_submitted` ngày 0–27 |

Sinh viên không có log VLE hoặc không có bài nộp trong cửa sổ được điền các feature đếm/tổng hợp tương ứng bằng `0`, khớp notebook. Các trường profile còn thiếu không được điền tại bước ETL; pipeline tiền xử lý trong pickle có thể xử lý missing value. Nếu một bài có `score` missing, phép tính mean có thể thành missing rồi bị `fillna(0)` gộp với score bằng 0; manifest hiện ghi số missing theo feature nhưng không giữ riêng trạng thái “điểm không có/chưa khả dụng”. Danh sách 18 loại hoạt động và thứ tự 33 cột nằm trong `src/learnguard/contracts.py` và được loader đối chiếu với `feature_names_in_` của hai pickle.

Hành vi missingness hiện tại chỉ abstain (`INSUFFICIENT_DATA`) khi feature số chứa vô cực; NaN số và categorical thiếu vẫn có thể trả `READY`. Đây là hành vi triển khai, **chưa phải policy đã duyệt**; câu hỏi Q-02 trong [rà soát nhập liệu](data-ingestion-review.md#câu-hỏi-cho-người-phụ-trách-sản-phẩm) cần được chốt trước khi dùng dự báo vận hành.

**Giới hạn thời gian:** OULAD không có thời điểm điểm bài tập được công bố. `assess_cma_avg_score` lọc theo `date_submitted` 0–27 nhưng score có thể chỉ được ghi/công bố sau cutoff; availability **chưa được chứng minh** và nguy cơ temporal leakage còn nguyên. Feature được giữ để tương thích pickle hiện tại, không phải kết luận rằng model phù hợp cho pilot. `data_manifest.json` và model manifest ghi `assessment_score_availability_verified=false`; evidence của feature `assess_*` trả cảnh báo qua API. Phase rà soát 2026-11-05 không đổi feature/model/threshold; quyết định xử lý leakage thuộc câu hỏi Q-01 trong [rà soát nhập liệu](data-ingestion-review.md#câu-hỏi-cho-người-phụ-trách-sản-phẩm).

## Định danh, nhập và đọc lại dataset

Sáu CSV nguồn (`studentInfo`, `studentRegistration`, `studentVle`, `vle`, `studentAssessment`, `assessments`) tạo thành một dataset OULAD. Định nghĩa duy nhất nằm ở `data.dataset_fingerprint()`:

- `dataset_sha256` = SHA-256 của JSON chuẩn hóa `{tên file: sha256 file}`, sắp xếp theo tên.
- `dataset_version` = `oulad-<16 ký tự đầu của dataset_sha256>`.

`import-oulad` ghi một hàng `oulad.imports` gồm `dataset_sha256`, `dataset_version`, `row_count`, `content_sha256` (checksum trên toàn bộ hàng đã lưu, chuẩn hóa JSON) và manifest (checksum/số hàng từng file, checksum từng bảng). Khóa chính của import là `dataset_sha256`, nên nhập lặp cùng bộ file không tạo bản ghi mới; một khóa transaction theo fingerprint tuần tự hóa import đồng thời và số hàng được đếm lại từ DB trước khi commit.

`prepare` đọc từ PostgreSQL theo mặc định lấy bản mới nhất, hoặc pin đúng bản bằng `--dataset-version` / `--dataset-sha256`. Trước khi dựng snapshot, loader kiểm tra manifest tái tạo đúng `dataset_sha256`, `row_number` liên tục từ 1, số hàng từng bảng khớp manifest, tổng hàng khớp `row_count` và `content_sha256` khớp dữ liệu đọc ra. Sai lệch làm lệnh dừng, không âm thầm dùng dataset khác.

`source_fingerprint` = `dataset_sha256`; `snapshot_id` = 20 ký tự đầu của SHA-256(`schema_version | source_fingerprint | prediction key`). Vì vậy cùng dataset/schema cho ID ổn định, còn đổi nội dung nguồn hoặc schema tạo snapshot ID mới. `data_manifest.json` ghi `source_dataset_version`, `source_dataset_sha256`, `source_imported_at`, `source_content_verified`, `output_sha256`, `feature_schema_version`, `cutoff_day`, `assessment_score_availability_verified=false` và số liệu chất lượng tổng hợp (cohort, không có activity, không có lịch sử assessment, missing theo feature).

Truy vết dự báo: `prediction_runs` lưu `dataset_version`, `dataset_sha256` (hash CSV feature dùng inference), `source_dataset_sha256`, `feature_schema_version`, `cutoff_day`, `created_at`; `feature_snapshots` lưu `dataset_version`; `model_versions` lưu artifact hash, threshold và schema. `risk_factors.evidence_id` dạng `<snapshot_id>:<model_version>:<feature>`. Câu SQL kiểm tra nằm trong [rà soát nhập liệu](data-ingestion-review.md#truy-vết-một-dự-báo).

## Drift theo cohort thời gian (`drift_report.json`)

`prepare` luôn chạy kiểm tra drift sau khi dựng snapshot: `learnguard.drift.write_drift_report()` ghi `drift_report.json` cùng thư mục với `features_day27.csv`, rồi `data_manifest.json` thêm block `drift_monitoring`. Không có cờ bật/tắt, nên mọi lần chuẩn bị dữ liệu — kể cả lần chỉ có một cohort — đều sinh báo cáo; thiếu cohort thì báo cáo ghi `INSUFFICIENT_COHORTS` chứ không làm `prepare` thất bại.

**Cách chia cohort.** Bốn chữ số đầu của `code_presentation` là năm (`2013B` → `2013`, `2014J` → `2014`). Năm mới nhất là *current*, mọi năm còn lại gộp thành *reference*. So sánh là giữa **năm**, không phải giữa hai học kỳ: `2013B` và `2013J` nằm cùng một phía.

**Feature được theo dõi** (`DEFAULT_MONITORED_FEATURES` trong `drift.py`): `vle_total_clicks`, `vle_active_days`, `vle_distinct_resources`, `assess_submitted_count`, `assess_cma_avg_score`, `assess_avg_days_late`, `studied_credits`. Feature không có trong snapshot bị bỏ qua; `target` và các cột định danh không tham gia.

**PSI.** Bin là quantile của reference (mặc định 10 bin), tự thu về `len(reference) // 100` bin và tối thiểu 2 bin để cohort nhỏ không vượt ngưỡng chỉ vì nhiễu lấy mẫu. Feature hằng hoặc ít giá trị (ví dụ `assess_cma_avg_score` = 0 với sinh viên chưa có CMA) được so bằng một lát cắt tại median. Tỉ lệ mỗi bin được kẹp tại `1e-6` trước khi chuẩn hóa nên PSI luôn hữu hạn; giá trị ghi ra làm tròn 6 chữ số. Ngưỡng: `PSI < 0.1` → `OK`, `0.1 ≤ PSI < 0.2` → `WARN`, `PSI ≥ 0.2` → `INVESTIGATE`; `status` của cả báo cáo là mức nặng nhất trong các feature.

| `status` | Ý nghĩa và dữ liệu đi kèm |
|---|---|
| `OK` / `WARN` / `INVESTIGATE` | Đã so sánh đủ hai phía; `features` có `psi`, `status`, `reference_mean`, `current_mean` cho từng feature, `cohorts` có năm và số hàng mỗi phía. |
| `INSUFFICIENT_SAMPLE` | Một phía dưới `MIN_SAMPLE_SIZE` (50 hàng); `features` rỗng, `cohorts` vẫn ghi số hàng thực tế. |
| `INSUFFICIENT_COHORTS` | Snapshot có ít hơn 2 năm; `cohorts.available_years` liệt kê các năm tìm được. |
| `UNKNOWN` | Snapshot thiếu cột `code_presentation` (không xảy ra với output hiện tại của `build_snapshots`). |

Cấu trúc file (số liệu minh họa):

```json
{
  "status": "INVESTIGATE",
  "generated_at": "2026-11-28T09:15:02+00:00",
  "cutoff_day": 27,
  "feature_schema_version": "oulad-notebook-day27-v2",
  "thresholds": {"warn": 0.1, "investigate": 0.2, "min_samples": 50},
  "cohorts": {
    "reference_years": [2013],
    "current_year": 2014,
    "reference_count": 21044,
    "current_count": 6533
  },
  "features": {
    "vle_total_clicks": {
      "psi": 0.0214,
      "status": "OK",
      "reference_mean": 764.31,
      "current_mean": 802.55
    }
  }
}
```

`data_manifest.json` chỉ giữ phần tổng hợp để công cụ đọc nhanh không phải mở báo cáo: `status`, `report_file` (`drift_report.json`) và `cohorts`. Chi tiết theo feature nằm trong chính file báo cáo cạnh snapshot.

**Giới hạn.** PSI đo dịch chuyển **phân phối feature**, không đo hiệu năng mô hình: `OK` không chứng minh model còn tốt và `INVESTIGATE` không chứng minh model đã hỏng. Chỉ feature numeric được kiểm tra; `gender`, `region`, `highest_education`, `imd_band`, `age_band`, `disability` chưa có kiểm tra phân phối. `assess_cma_avg_score` đã bị `fillna(0)` nên phần lớn hàng bằng 0, vì vậy PSI của cột này chủ yếu phản ánh tỉ lệ sinh viên có bài CMA chứ không phải chất lượng điểm. Ngưỡng 0.1/0.2 là quy ước công nghiệp, chưa hiệu chuẩn trên OULAD. Theo Technical Design, drift chỉ tạo tín hiệu rà soát: hệ thống không tự retrain hay promote model khi có drift.
