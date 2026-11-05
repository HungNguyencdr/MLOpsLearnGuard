# LEARNGUARD — MA TRẬN KIỂM THỬ BACKEND (BACKEND TEST MATRIX)

**Thời điểm cập nhật:** 2026-11-05  
**Công cụ kiểm thử:** Python `unittest`, `ruff` (linter/formatter), GitHub Actions  
**Tổng số ca kiểm thử:** **47 tests** (100% Passed)  
**Thời gian thực thi:** 4.685 giây  
**Trạng thái CI:** Verified Green on GitHub Actions

---

## 1. Danh sách chi tiết các ca kiểm thử theo phân hệ

### Nhóm 1: Kiểm thử Cố vấn & LLM Grounding (`tests/test_advisor.py`)

| Test ID | Tên ca kiểm thử | Mô tả mục tiêu | Kết quả | Thời gian |
| :--- | :--- | :--- | :---: | :---: |
| ADV-01 | `test_fallback_on_invalid_output_and_timeout` | Kích hoạt rule_template fallback khi LLM trả sai cấu trúc hoặc timeout | **PASS** | ~120ms |
| ADV-02 | `test_openai_adapter_uses_structured_output_and_validator` | Đảm bảo adapter gọi structured output và chạy qua citation validator | **PASS** | ~150ms |
| ADV-03 | `test_reject_unknown_reference_and_score_change` | Chặn LLM tự ý sửa đổi điểm rủi ro hoặc trích dẫn evidence ID không tồn tại | **PASS** | ~80ms |

---

### Nhóm 2: Kiểm thử REST API, Database & Giao dịch (`tests/test_api.py`)

| Test ID | Tên ca kiểm thử | Mô tả mục tiêu | Kết quả | Thời gian |
| :--- | :--- | :--- | :---: | :---: |
| API-01 | `test_auth_and_brief_review_case_audit` | Kiểm tra token auth, duyệt brief, ghi nhận quyết định can thiệp và ghi log audit | **PASS** | ~350ms |
| API-02 | `test_cohort_list_and_summary_endpoint` | Kiểm tra danh sách cohort, phân trang, lọc rủi ro và tìm kiếm sinh viên | **PASS** | ~220ms |
| API-03 | `test_database_incident_and_recovery` | Mô phỏng ngắt kết nối SQLite (trả 503) và phục hồi tự động khi DB online | **PASS** | ~180ms |
| API-04 | `test_enriched_evidence_and_actor_identity` | Kiểm tra tính chính xác của dữ liệu bằng chứng và danh tính actor trong header | **PASS** | ~190ms |
| API-05 | `test_invalid_json_value_rolls_back_import` | Rollback transaction khi dữ liệu import chứa JSON không hợp lệ | **PASS** | ~110ms |
| API-06 | `test_malformed_request_and_idempotency` | Trả mã 400 khi body sai định dạng và đảm bảo idempotency key ngăn trùng lặp | **PASS** | ~160ms |

---

### Nhóm 3: Kiểm thử Trợ lý AI API & SSE Streaming (`tests/test_assistant_api.py`)

| Test ID | Tên ca kiểm thử | Mô tả mục tiêu | Kết quả | Thời gian |
| :--- | :--- | :--- | :---: | :---: |
| AST-API-01 | `test_audit_event_logged_on_query` | Ghi nhận sự kiện vào bảng `audit_events` khi cố vấn tạo thread/nhắn tin | **PASS** | ~140ms |
| AST-API-02 | `test_create_and_list_threads` | Tạo mới cuộc hội thoại AI và lấy danh sách hội thoại của cố vấn | **PASS** | ~180ms |
| AST-API-03 | `test_db_dao_crud_and_cascade` | Kiểm tra CRUD các hàm DAO trong `db.py` và xóa cascade tin nhắn | **PASS** | ~110ms |
| AST-API-04 | `test_post_feedback` | Gửi đánh giá hữu ích / báo cáo vấn đề cho tin nhắn AI và lưu DB | **PASS** | ~120ms |
| AST-API-05 | `test_post_message_json` | Gửi tin nhắn và nhận phản hồi dạng JSON chuẩn | **PASS** | ~210ms |
| AST-API-06 | `test_post_message_sse_streaming` | Gửi tin nhắn với `Accept: text/event-stream` và nhận chuỗi sự kiện SSE | **PASS** | ~310ms |
| AST-API-07 | `test_unauthenticated_assistant_endpoints` | Trả mã `401 Unauthorized` khi gọi API trợ lý AI mà không có token | **PASS** | ~90ms |

---

### Nhóm 4: Kiểm thử Logic LLM, Prompt & Citation Guardrails (`tests/test_assistant_llm.py`)

| Test ID | Tên ca kiểm thử | Mô tả mục tiêu | Kết quả | Thời gian |
| :--- | :--- | :--- | :---: | :---: |
| AST-LLM-01 | `test_citation_validator_alias_function` | Xác thực tính đồng nhất giữa hàm chính và alias validator | **PASS** | ~15ms |
| AST-LLM-02 | `test_citation_validator_catches_hallucinated_ids` | Phát hiện và từ chối mã citation do AI bịa đặt không có trong DB | **PASS** | ~20ms |
| AST-LLM-03 | `test_citation_validator_catches_unsafe_words` | Chặn phản hồi chứa từ ngữ phán xét đạo đức, tâm lý hoặc đổ lỗi | **PASS** | ~25ms |
| AST-LLM-04 | `test_citation_validator_valid_ids` | Cho phép phản hồi khi tất cả citation khớp chính xác với evidence | **PASS** | ~20ms |
| AST-LLM-05 | `test_citation_validator_without_citations` | Hướng dẫn chung không cần trích dẫn vẫn được duyệt nếu không có từ cấm | **PASS** | ~15ms |
| AST-LLM-06 | `test_configured_assistant_provider_none_by_default` | Trả về `None` khi cấu hình provider là `none` | **PASS** | ~10ms |
| AST-LLM-07 | `test_configured_assistant_provider_requires_keys_when_openai` | Báo lỗi `OSError` khi cấu hình OpenAI nhưng thiếu API Key | **PASS** | ~15ms |
| AST-LLM-08 | `test_context_builder_missing_risk_score` | Báo lỗi `ValueError` khi thiếu điểm rủi ro trong context | **PASS** | ~10ms |
| AST-LLM-09 | `test_context_builder_rejects_non_ready` | Từ chối xây dựng context nếu trạng thái dự báo chưa phải `READY` | **PASS** | ~15ms |
| AST-LLM-10 | `test_context_builder_valid_prediction` | Trích xuất đầy đủ trường đặc trưng, evidence IDs và chiều đóng góp SHAP | **PASS** | ~20ms |
| AST-LLM-11 | `test_context_builder_with_cohort_and_history` | Giữ nguyên thống kê cohort và lịch sử can thiệp khi đưa vào prompt | **PASS** | ~20ms |
| AST-LLM-12 | `test_execute_turn_with_hallucinating_provider` | Kích hoạt fallback khi AI trả mã bằng chứng giả | **PASS** | ~25ms |
| AST-LLM-13 | `test_execute_turn_with_mock_provider_success` | Trả kết quả thành công khi AI mock sinh citation chuẩn | **PASS** | ~20ms |
| AST-LLM-14 | `test_execute_turn_with_none_provider` | Tự động trả về rule_template an toàn khi không cấu hình provider | **PASS** | ~15ms |
| AST-LLM-15 | `test_execute_turn_with_provider_exception` | Fallback nhẹ nhàng khi provider gặp Timeout hoặc lỗi kết nối | **PASS** | ~20ms |
| AST-LLM-16 | `test_execute_turn_with_unsafe_provider` | Kích hoạt fallback khi phản hồi chứa từ ngữ vi phạm an toàn | **PASS** | ~20ms |
| AST-LLM-17 | `test_fallback_generator_structure` | Cấu trúc phản hồi fallback chuẩn Markdown với 3 bằng chứng tiêu biểu | **PASS** | ~20ms |
| AST-LLM-18 | `test_prompt_builder_contains_system_guardrails` | Prompt hệ thống chứa các nguyên tắc bất biến và hướng dẫn trích dẫn | **PASS** | ~15ms |
| AST-LLM-19 | `test_prompt_builder_includes_context_evidence` | Prompt người dùng bao gồm điểm số, đặc trưng SHAP và câu hỏi | **PASS** | ~15ms |
| AST-LLM-20 | `test_prompt_injection_defense_in_prompt` | Đóng gói input người dùng trong khối truy vấn, ngăn tấn công tiêm prompt | **PASS** | ~20ms |

---

### Nhóm 5: Kiểm thử Dữ liệu & Chống Rò rỉ Thông tin (`tests/test_data.py`)

| Test ID | Tên ca kiểm thử | Mô tả mục tiêu | Kết quả | Thời gian |
| :--- | :--- | :--- | :---: | :---: |
| DAT-01 | `test_future_events_do_not_change_features` | Đảm bảo các sự kiện sau ngày 27 không làm thay đổi giá trị đặc trưng | **PASS** | ~240ms |
| DAT-02 | `test_notebook_features_and_cutoff` | Kiểm tra tính tương thích giữa đặc trưng notebook và mốc cutoff ngày 27 | **PASS** | ~310ms |
| DAT-03 | `test_prepare_manifest` | Tạo manifest đặc trưng hợp lệ, đầy đủ định danh sinh viên và học phần | **PASS** | ~180ms |

---

### Nhóm 6: Kiểm thử Mô hình Máy Học & Trích xuất SHAP (`tests/test_ml.py`)

| Test ID | Tên ca kiểm thử | Mô tả mục tiêu | Kết quả | Thời gian |
| :--- | :--- | :--- | :---: | :---: |
| ML-01 | `test_packaged_model_prediction_and_api` | Chạy suy luận dự báo nguy cơ với mô hình đã đóng gói và đối chiếu API | **PASS** | ~480ms |
| ML-02 | `test_schema_guard` | Từ chối dữ liệu đầu vào thiếu trường đặc trưng hoặc sai thứ tự cột | **PASS** | ~120ms |

---

### Nhóm 7: Kiểm thử Toàn vẹn Model Artifact Huấn Luyện Sẵn (`tests/test_pretrained.py`)

| Test ID | Tên ca kiểm thử | Mô tả mục tiêu | Kết quả | Thời gian |
| :--- | :--- | :--- | :---: | :---: |
| PRE-01 | `test_registry_records_notebook_schema_and_checksums` | Xác thực mã băm SHA-256 của file `lgb_model.pkl` và `lr_model.pkl` | **PASS** | ~110ms |
| PRE-02 | `test_rejects_incompatible_sklearn_runtime` | Từ chối nạp model nếu phiên bản runtime scikit-learn không tương thích | **PASS** | ~80ms |
| PRE-03 | `test_rejects_incomplete_input_and_outcome_fields` | Phát hiện và báo lỗi khi vector đầu vào thiếu cột đặc trưng | **PASS** | ~90ms |
| PRE-04 | `test_rejects_modified_artifact` | Phát hiện tệp model bị chỉnh sửa hoặc hỏng checksum và từ chối nạp | **PASS** | ~130ms |
| PRE-05 | `test_scores_both_models_without_claiming_day27_risk` | Đánh giá cả 2 model LightGBM và Logistic Regression với ngưỡng chuẩn | **PASS** | ~260ms |

---

## 2. Hướng dẫn thực thi kiểm thử

### Chạy toàn bộ test suite cục bộ:
```powershell
python -m unittest discover -s tests -p "test_*.py" -v
```

### Chạy từng nhóm test cụ thể:
```powershell
# Chỉ kiểm tra API và Database
python -m unittest tests/test_api.py -v

# Chỉ kiểm tra Trợ lý AI và Citation Guardrails
python -m unittest tests/test_assistant_llm.py tests/test_assistant_api.py -v

# Chỉ kiểm tra ML Inference và Model Checksums
python -m unittest tests/test_ml.py tests/test_pretrained.py -v
```

### Kiểm tra định dạng và chất lượng mã nguồn (Linter):
```powershell
python -m ruff check src/learnguard tests scripts
python -m ruff format --check src/learnguard tests scripts
```
