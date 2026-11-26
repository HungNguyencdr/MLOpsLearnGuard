# Backend Phase 1 — AI-01: Context Builder & Data Isolation

**Ngày:** 26/11/2026 (Asia/Bangkok)  
**Phạm vi:** fixture/provenance, Context Builder và API isolation cho AI-01  
**Database schema:** không thay đổi  
**Provider:** giả lập hoặc `LEARNGUARD_LLM_PROVIDER=none`; không gọi LLM thật

## Trạng thái branch và working tree

Workspace vẫn ở branch `backend` (`HEAD=ef782fdf57cc9d8cbd47c4288e7355098c505b7c`), không phải `llm`. Trước khi sửa đã có thay đổi cục bộ ở `src/learnguard/api.py` đang siết snapshot/evidence cho mọi environment và factory `tests/provenance_fixtures.py`; implementation Phase 1 giữ lại và hoàn thiện chúng, không ghi đè. Hai file người dùng có sẵn `docs/planning/tasks/PLAN_CONG_ANH_AI_REVIEW.md` và các tài liệu Phase 0 vẫn được giữ nguyên. Không thể chuyển branch an toàn trong workspace đang có thay đổi; kết quả cần được tích hợp sang `llm` sau khi review.

## Thay đổi đã thực hiện

### Fixture factory

`tests/provenance_fixtures.py` dùng chung cho `RiskPrediction` và payload dict của Prompt Engine:

- Tạo feature map từ đúng `FEATURES` (33 feature trong contract hiện tại), mặc định các feature chưa được evidence dùng là `0`.
- Không cho fixture evidence dùng feature ngoài schema hoặc `observed_value=None`.
- Gắn `source_refs=[feature_snapshot_id]` cho từng `RiskFactor`.
- Trả snapshot map để ghi vào `feature_snapshots` qua `insert_predictions(..., snapshots=...)`.
- Với context unit fixture, bổ sung snapshot enrollment, cutoff và schema metadata rõ ràng.

Đã chuyển fixture cho `test_api.py`, `test_assistant_api.py`, `test_assistant_llm.py` sang factory. Các test streaming và transaction cũng dùng factory vì chúng đi qua cùng API/context path; nếu không cập nhật, các test đó chỉ tập trung vào snapshot rỗng và thất bại trước khi tới hành vi stream/transaction đang kiểm tra.

### Context Builder

`build_student_assistant_context()` không còn legacy path chỉ nhận prediction/evidence thiếu provenance. Hàm hiện từ chối:

- thiếu snapshot ID hoặc snapshot metadata;
- snapshot enrollment không khớp student/module/presentation;
- cutoff/schema snapshot sai;
- thiếu feature, thừa/sai feature, giá trị null, boolean hoặc số không hữu hạn;
- evidence ID trùng/không hợp lệ, feature ngoài allowlist, source ref khác snapshot, hoặc observed value khác snapshot.

Feature `0` vẫn hợp lệ và không bị coi như thiếu. SHAP chỉ được dùng để diễn giải hướng khi metadata hợp lệ (`at_risk`, `raw`, finite `base_value`, contribution scope hợp lệ); nếu thiếu/sai, hướng là `Chưa xác định` và limitation được thêm vào context.

### API isolation

`_student_prediction()` yêu cầu snapshot có đủ đúng 33 feature scalar khác null, đúng enrollment/cutoff/schema. Evidence phải có mặt đồng nhất trong DB và prediction payload, trỏ đúng snapshot và có observed value bằng snapshot. Tất cả điều kiện này áp dụng giống nhau ở test và production; không có bypass theo `TESTING`/environment.

Prediction không hợp lệ bị loại trước khi gọi provider. Brief trả `422 insufficient_data`; Chat trả `no_prediction`/citations rỗng. Khi request brief chỉ rõ prediction ID, payload ID phải trùng ID của DB row; không dùng prediction khác thay thế. Test xác nhận provider không được gọi, không tạo brief hoặc `brief.created` audit cho snapshot không hợp lệ.

### Contract

Cập nhật `docs/contracts/assistant-llm-contract.md` và `docs/contracts/api-contracts.md` để mô tả snapshot contract, hành vi rejection và giới hạn temporal provenance.

## Temporal provenance và giới hạn

Backend hiện kiểm tra snapshot được gắn `cutoff_day=27`, schema version, enrollment và evidence liên kết snapshot. Bảng `feature_snapshots` chỉ lưu snapshot feature map/cutoff/schema/dataset version; nó không lưu ngày quan sát lớn nhất cho từng nguồn TMA/VLE. Vì thế cutoff metadata **không chứng minh** dữ liệu raw đầu vào hoàn toàn nằm trong ngày 0–27.

API gắn limitation rõ vào AI context: backend không có timestamp/window cấp record để xác minh độc lập thời điểm nguồn TMA/VLE. Không thêm cột/schema trong Phase 1.

**Contract cần phối hợp ML:** mỗi nguồn/nhóm feature cung cấp provenance tối thiểu gồm `source_name`, enrollment key, `observation_day_min`, `observation_day_max`, aggregation/window và source reference; backend kiểm `observation_day_max <= 27` và identity nguồn khớp enrollment/snapshot. ML team cần xác nhận nguồn nào là ngày tương đối trong học kỳ, cách biểu diễn dữ liệu assessment không có observation timestamp trực tiếp, và nơi tạo/đảm bảo provenance này. Cho tới khi có contract và dữ liệu đó, limitation vẫn phải được giữ.

## Tests và kiểm tra

Chạy trong `.venv312`, dùng `LEARNGUARD_LLM_PROVIDER=none`:

```text
pytest -q tests/test_api.py tests/test_assistant_api.py tests/test_assistant_llm.py \
  tests/test_assistant_streaming.py tests/test_assistant_transactions.py tests/test_advisor.py
111 passed, 21 subtests passed
```

Test coverage mới gồm valid full snapshot; sai student/enrollment/module/presentation; prediction ID mismatch; sai/mất source ref; snapshot ID/schema/cutoff không khớp; observed value mismatch; thiếu/null feature; zero hợp lệ; SHAP metadata không hợp lệ; provider không được gọi khi snapshot bị làm sai; không tạo brief/audit thành công.

Ruff:

- Các file Python thay đổi: `ruff check` pass; `ruff format --check` pass.
- Format check toàn `src/learnguard tests scripts`: pass (39 files formatted).
- Lint toàn repo còn lỗi có sẵn ngoài phạm vi: `tests/test_ml.py:12` import `learnguard.ml_service` không dùng (`F401`). Không sửa file đó trong Phase 1.

Không chạy full backend suite/PostgreSQL integration; Phase 1 tập trung vào context/API/assistant integration liên quan. Không có test nào bị bỏ qua hoặc xóa.

## Acceptance

| Tiêu chí | Kết quả |
|---|---|
| Prediction có provenance hợp lệ tạo context | **PASS** |
| Scope/provenance sai bị từ chối | **PASS** |
| Không gọi provider khi provenance sai | **PASS** |
| Không tạo brief hoặc audit `brief.created` thành công khi brief request invalid | **PASS** |
| Context/API và integration tests liên quan chạy xanh | **PASS** — 111 passed, 21 subtests |
| Validation test và production như nhau | **PASS** — bỏ nhánh nới theo environment; test fixture tạo snapshot thật theo contract |
| Raw TMA/VLE timestamps được xác minh | **LIMITATION ĐÃ GHI NHẬN** — chưa có metadata đầu vào; contract đề xuất ở trên, cần ML xác nhận |

## File đã sửa

- `src/learnguard/api.py`
- `src/learnguard/assistant_context.py`
- `tests/provenance_fixtures.py`
- `tests/test_api.py`
- `tests/test_assistant_api.py`
- `tests/test_assistant_llm.py`
- `tests/test_assistant_streaming.py`
- `tests/test_assistant_transactions.py`
- `docs/contracts/api-contracts.md`
- `docs/contracts/assistant-llm-contract.md`

`src/learnguard/db.py`, migrations và schema không đổi.

## Kết luận

AI-01 đạt acceptance cho identity/provenance ở snapshot và tầng API/context. Giới hạn duy nhất còn lại của AI-01 là backend chưa thể xác minh thời gian từng nguồn TMA/VLE; giới hạn đã được phát ra trong context và contract yêu cầu đã được đề xuất cho ML team. Chưa bắt đầu AI-02.
