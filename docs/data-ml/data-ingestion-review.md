# Rà soát nhập OULAD → PostgreSQL và truy vết dự báo

Ngày rà soát: 2026-11-05. Phạm vi thời điểm đó: `src/learnguard/data.py`, `postgres_data.py`,
`ml.py`, `pretrained.py`, `cli.py`, migration PostgreSQL và tài liệu data/model. Đường ML hiện tại nằm ở `ml_service.py`; `ml.py` và `pretrained.py` (cùng `tests/test_pretrained.py`) đã được gỡ sau khi xác nhận không còn người gọi, nên các `.pkl` trong `artifacts/models/legacy/` chỉ còn là hồ sơ lưu trữ.
Phase này **không đổi feature, model, threshold hay target**. Các quyết định cần
chủ sản phẩm/model owner chốt được ghi ở [cuối tài liệu](#câu-hỏi-cho-người-phụ-trách-sản-phẩm).

## Kết quả nghiệm thu

| Tiêu chí | Cách kiểm chứng | Kết quả |
|---|---|---|
| Nhập lặp không tạo bản ghi trùng | `import-oulad` hai lần trên cùng bộ CSV; đếm `oulad.imports` và `oulad.source_rows` | 1 import, đúng số hàng nguồn; lần hai trả `already_imported=true`, `rows_written=0` |
| Checksum và dataset version được ghi nhận | `oulad.imports.dataset_sha256`, `dataset_version`, `content_sha256`, `row_count`, `manifest` | Có đủ; version dạng `oulad-<16 hex>` suy ra từ fingerprint sáu file |
| Pipeline đọc đúng dữ liệu đã nhập | `prepare` đọc từ PostgreSQL, đối chiếu checksum manifest, số hàng từng bảng và `content_sha256` trước khi dựng snapshot | Sai lệch checksum bị chặn bằng lỗi, không âm thầm dùng dataset khác |
| Prediction/evidence truy về dataset, model, schema | Join `risk_predictions → prediction_runs → feature_snapshots → model_versions` | Mỗi dự báo có dataset version + source checksum, model version, schema, cutoff, thời điểm chạy; evidence nối qua `prediction_id` |

Kiểm chứng chạy trên PostgreSQL 16 dựng tạm và fixture CSV tổng hợp (2 sinh viên,
9 hàng nguồn). **Chưa chạy lại toàn bộ OULAD 10,6 triệu dòng studentVle** trong
phase này; xem [giới hạn](#giới-hạn-và-việc-chưa-làm).

## Phát hiện và thay đổi

### F-01 — Hai đường đọc tính dataset fingerprint khác nhau (đã sửa)

`prepare` từ thư mục raw băm JSON của sáu checksum với separator mặc định
(`", "`, `": "`), còn `postgres_data` dùng separator compact. Cùng một bộ file
cho ra hai `source_fingerprint` khác nhau, nên `snapshot_id` phụ thuộc vào việc
dữ liệu được đọc từ raw hay từ PostgreSQL. Điều này phá vỡ định danh dataset và
khiến prediction không đối chiếu được với import.

Sửa: một định nghĩa duy nhất `data.dataset_fingerprint()` dùng cho cả hai đường;
`dataset_version()` suy ra từ fingerprint. Test
`test_raw_and_manifest_share_one_dataset_identity` khóa hành vi này.

### F-02 — Import chưa có version, content checksum và không pin được dataset (đã sửa)

Trước đây `oulad.imports` chỉ có fingerprint và manifest; `prepare` luôn lấy bản
"mới nhất" theo `imported_at`, không có cách chọn đúng bản đã dùng cho một run,
và không kiểm tra dữ liệu đọc ra có khớp bản đã ghi.

Sửa:

- `oulad.imports` thêm `dataset_version`, `row_count`, `content_sha256`; manifest
  lưu checksum từng bảng và số hàng từng file.
- `content_sha256` là SHA-256 trên JSON chuẩn hóa của toàn bộ hàng đã lưu, nên
  đọc lại sẽ phát hiện hàng bị sửa/mất.
- `prepare` nhận `--dataset-version` hoặc `--dataset-sha256` để pin; mặc định
  vẫn là bản mới nhất nhưng manifest ghi rõ bản đã đọc.
- Đọc lại kiểm tra: manifest checksum tái tạo đúng `dataset_sha256`, thứ tự
  `row_number` liên tục từ 1, số hàng từng bảng khớp manifest, tổng hàng khớp
  `row_count`, và `content_sha256` khớp. Sai lệch → `ValueError`.

### F-03 — Đếm hàng import có thể sai, import đồng thời không được tuần tự hóa (đã sửa)

`rows_written` cộng số hàng đã gửi đi thay vì số hàng thực sự chèn; hai import
đồng thời cùng fingerprint có thể cùng báo thành công. Sửa: khóa
`pg_advisory_xact_lock` theo fingerprint, đếm lại từ DB sau khi chèn và so với
số hàng CSV; lệch → rollback toàn bộ transaction. Import cũ thiếu metadata được
sửa tại chỗ khi chạy lại cùng fingerprint (không tạo bản ghi mới).

### F-04 — Run dự báo không lưu dataset version/schema/cutoff (đã sửa)

`prediction_runs` chỉ có hash CSV inference. `batch-predict` đọc
`data_manifest.json` nếu có nhưng không bắt buộc, nên một run có thể không truy
được về dataset nguồn.

Sửa: `prediction_runs` thêm `dataset_version`, `source_dataset_sha256`,
`feature_schema_version`, `cutoff_day`; `feature_snapshots` thêm
`dataset_version`. `batch-predict` bắt buộc có `data_manifest.json` khớp
`output_sha256` của CSV; chỉ khi vận hành đặc biệt mới dùng
`--allow-unverified-source`, và khi đó run được ghi là không pin dataset.

### F-05 — Retry batch với idempotency key mới bị lỗi khóa chính (đã sửa)

Cùng model + cùng CSV + cùng schema nhưng key khác sẽ chèn `prediction_runs`
mới rồi va `risk_predictions.prediction_id` (sinh từ snapshot + model), làm batch
lỗi sau khi đã ghi run. Sửa: nhận diện khóa tự nhiên
`(model_version, dataset_sha256, feature_schema_version)` có `record_count > 0`
và coi là đã nhập, trả `False`; key cũ dùng với dataset/model khác vẫn báo lỗi.

### F-06 — Cột thứ tự trong dữ liệu đọc lại (ghi nhận, không đổi)

JSONB chuẩn hóa thứ tự key, nên DataFrame đọc lại giữ đúng tên/giá trị cột nhưng
không giữ thứ tự cột của file CSV gốc. Pipeline dùng tên cột và `FEATURES`, nên
không ảnh hưởng feature; test so sánh theo tập cột và giá trị.

### F-07 — `assess_cma_avg_score` có nguy cơ temporal leakage (giữ nguyên, chưa chứng minh)

OULAD không có cột thời điểm công bố điểm. ETL chỉ lọc `date_submitted` trong
0–27, không chứng minh được điểm đã có tại cutoff. Vì vậy:

- `data_manifest.json` và model manifest ghi
  `assessment_score_availability_verified=false`;
- prediction giữ limitation "có nguy cơ temporal leakage";
- evidence của feature `assess_*` trả cảnh báo qua API.

Không có thay đổi feature/model/threshold trong phase này. Muốn loại bỏ rủi ro
phải huấn luyện lại model không dùng `assess_cma_avg_score` (hoặc có timestamp
công bố điểm) và đánh giá lại — xem Q-01.

### F-08 — Cohort, cutoff và target (giữ nguyên, cần xác nhận)

- Cohort: sinh viên có `date_unregistration` rỗng hoặc **lớn hơn 27**; rút đúng
  ngày 27 bị loại.
- VLE và bài nộp: `date`/`date_submitted` trong **[0, 27]** (bao gồm hai đầu).
- `date_registration` sau ngày 27 vẫn được giữ nếu sinh viên chưa rút; sinh viên
  này không có hoạt động trong cửa sổ và nhận feature bằng 0.
- Target: `final_result ∈ {Fail, Withdrawn}` → 1, còn lại → 0. Đây là nhãn tương
  lai, không phải feature.

Các quy tắc trên khớp notebook hiện tại nhưng chưa được chủ sản phẩm phê duyệt;
xem Q-03/Q-04.

### F-09 — Abstain hiện tại (giữ nguyên, cần policy)

Schema/cutoff sai, duplicate prediction unit, snapshot rỗng hoặc CSV thiếu cột
làm hỏng cả batch trước khi ghi. Trong từng hàng, chỉ numeric infinity chuyển
thành `INSUFFICIENT_DATA`; NaN số và categorical thiếu vẫn có thể trả `READY`
qua preprocessing. ETL điền 0 cho không có VLE/bài nộp và gộp mean score missing
vào 0. `PREDICTION_FAILED` có trong contract nhưng `predict_rows()` không tạo ra.
Đây là hành vi hiện tại, **không phải policy missingness đã duyệt** — xem Q-02.

## Truy vết một dự báo

```sql
SELECT p.prediction_id, p.status, p.model_version,
       r.dataset_version, r.dataset_sha256 AS inference_csv_sha256,
       r.source_dataset_sha256 AS oulad_bundle_sha256,
       r.feature_schema_version, r.cutoff_day, r.created_at AS run_started_at,
       s.snapshot_id, s.dataset_version AS snapshot_dataset_version,
       mv.manifest_json::jsonb->>'artifact_sha256' AS model_artifact_sha256,
       mv.manifest_json::jsonb->>'threshold' AS threshold
FROM risk_predictions p
JOIN prediction_runs r ON r.run_id = p.run_id
JOIN feature_snapshots s ON s.snapshot_id = p.snapshot_id
JOIN model_versions mv ON mv.model_version = p.model_version
WHERE p.prediction_id = :prediction_id;

SELECT evidence_id, payload_json
FROM risk_factors WHERE prediction_id = :prediction_id;
```

`evidence_id` dạng `<snapshot_id>:<model_version>:<feature>`; `source_refs` trỏ
về `snapshot_id`. Snapshot ID sinh từ `schema_version | dataset fingerprint |
prediction key`, nên đổi dataset hoặc schema sẽ tạo snapshot ID mới thay vì ghi
đè lịch sử.

## Không đưa dữ liệu sinh viên vào log

- `import-oulad` chỉ in/ghi log dataset hash, version, số hàng, `already_imported`.
- `prepare` chỉ in đường dẫn output và manifest; chất lượng dữ liệu nằm trong
  manifest (số tổng hợp), không in hàng hay khóa sinh viên.
- `batch-predict` chỉ in số dự báo, run ID, dataset version.
- Lỗi mới chỉ nêu tên bảng/file/version, không nêu giá trị hàng.
- API request log vẫn theo quy định runbook: không log student key/body/evidence.

## Giới hạn và việc chưa làm

- Chưa chạy import/prepare trên **toàn bộ OULAD thật** trong phase này; mới kiểm
  chứng trên fixture tổng hợp + PostgreSQL dựng tạm. Cần chạy lại trên staging
  với archive OULAD đã duyệt trước khi dùng số liệu vận hành.
- `load_oulad_postgres` dựng lại CSV trong bộ nhớ theo từng bảng. Với
  `studentVle` ~10,6 triệu dòng, đây vẫn là điểm tốn RAM/thời gian; cần đo trên
  phần cứng đích và có thể chuyển sang đọc trực tiếp bằng pandas/`COPY`.
- Chưa có policy retention/xóa dataset import; bảng `oulad` đang giữ toàn bộ hàng
  nguồn. Cần người phụ trách dữ liệu chốt.
- Không thay đổi feature, model, threshold, target, cohort, evidence semantics
  hay API response trong phase này.

## Câu hỏi cho người phụ trách sản phẩm

Các câu hỏi dưới đây **chưa được quyết định** trong phase này; cần trả lời trước
khi dùng dự báo cho quyết định thực tế.

- **Q-01 (leakage, ưu tiên cao):** `assess_cma_avg_score` lấy từ bài nộp 0–27 nhưng
  OULAD không có thời điểm công bố điểm, nên chưa chứng minh được điểm có sẵn tại
  cutoff. Chọn hướng nào: (a) giữ model hiện tại và chỉ dùng để tái lập
  prototype với cảnh báo leakage; (b) huấn luyện model mới loại
  `assess_cma_avg_score`, đánh giá lại bằng split theo sinh viên/kỳ; (c) yêu cầu
  nguồn dữ liệu có timestamp công bố điểm? Trong lúc chờ, dự báo hiện tại không
  nên là căn cứ ra quyết định.
- **Q-02 (abstain/missingness):** khi một feature số quan trọng là NaN, hoặc
  profile/categorical thiếu, hệ thống nên trả `INSUFFICIENT_DATA` thay vì
  `READY`? Ngưỡng missingness nào là chấp nhận được, và có cần phân biệt "không
  có hoạt động" (0 thật) với "không có dữ liệu" (unknown)?
- **Q-03 (cohort):** quy tắc hiện tại loại sinh viên rút đúng ngày 27 và vẫn giữ
  sinh viên đăng ký sau ngày 27. Hai quy tắc này có đúng với định nghĩa cohort
  pilot không?
- **Q-04 (target):** `Withdrawn` được tính là dương tính kể cả khi sinh viên rút
  sau cutoff. Đây có phải outcome mà can thiệp của cố vấn nhắm tới, hay cần tách
  `Fail` và `Withdrawn`, hoặc chỉ tính rút trong một cửa sổ?
- **Q-05 (threshold/vận hành):** threshold từ notebook (LGB 0,4004; LR 0,3596)
  gắn cờ khoảng 56–71% cohort. Chủ sản phẩm cần chốt mục tiêu recall và năng lực
  review của cố vấn trước khi dùng danh sách ưu tiên.
