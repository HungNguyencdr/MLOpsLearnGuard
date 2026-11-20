# Báo cáo Chi tiết Lỗi CI & Test Suite trên Nhánh `llm`

**Ngày kiểm tra:** 20/11/2026  
**Commit kiểm tra:** `250e01a` (*"Cập nhật task AI-01"* do Đạt commit, trùng với `origin/llm`)  
**Các tệp bị sửa đổi trong commit:**
- `src/learnguard/advisor.py` (+86, -17 dòng)
- `src/learnguard/api.py` (+363, -50 dòng)
- `src/learnguard/assistant_context.py` (+279, -35 dòng)

---

## 1. Hiện trạng Tổng thể và Đánh giá Tác động

Khi chạy pipeline CI cục bộ theo quy trình của `.github/workflows/ci.yml`:
1. **Ruff Linter & Formatter (Cổng kiểm tra số 1):** **FAILED**
   - `python -m ruff check src/learnguard tests scripts`: Báo **4 lỗi** (`F401`, `PYI041`, `TRY004`).
   - `python -m ruff format --check src/learnguard tests scripts`: Báo **3 tệp** chưa đạt chuẩn formatting (`advisor.py`, `api.py`, `assistant_context.py`).
   - *Hậu quả trên CI:* CI dừng ngay tại bước số 1, không chạy đến bước test.
2. **Backend Test Suite (Cổng kiểm tra số 2):** **FAILED NẶNG**
   - Chạy: `python -m unittest discover -s tests -v`
   - Kết quả: **Ran 143 tests: 35 FAILURES, 8 ERRORS, 8 SKIPPED** (Chỉ 92 tests Passed).
   - Tỷ lệ lỗi: ~30% test suite bị gãy.

---

## 2. Chi tiết 5 Nhóm Nguyên nhân Gây Lỗi

### Nhóm 1: Phá vỡ Data Contract giữa Test Fixture và Backend DB (`_student_prediction`)
> **Mức độ: CỰC KỲ NGHIÊM TRỌNG (Gây ra 35 Failures và 8 Errors)**  
> **Tệp liên quan:** `src/learnguard/api.py:743-885`

#### Hiện tượng kỹ thuật:
Trong commit `250e01a`, hàm `_student_prediction` trong `src/learnguard/api.py` được Đạt bổ sung kiểm tra snapshot dữ liệu và nguồn gốc (Data Provenance) để thực hiện task AI-01:
```python
# Đoạn code truy vấn trong _student_prediction:
rows = db.execute(
    """
    SELECT
        r.prediction_id AS db_prediction_id,
        r.status AS db_status,
        r.snapshot_id AS db_snapshot_id,
        r.payload_json AS payload_json,
        pr.created_at AS run_created_at,
        fs.student_key_json AS snapshot_student_key_json,
        fs.cutoff_day AS snapshot_cutoff_day,
        fs.schema_version AS snapshot_schema_version,
        fs.features_json AS snapshot_features_json
    FROM risk_predictions r
    LEFT JOIN prediction_runs pr ON pr.run_id = r.run_id
    LEFT JOIN feature_snapshots fs ON fs.snapshot_id = r.snapshot_id
    WHERE ...
    """, ...
).fetchall()

for row in rows:
    try:
        payload = json.loads(row["payload_json"])
        snapshot_key = json.loads(row["snapshot_student_key_json"])
        features = json.loads(row["snapshot_features_json"])
    except (json.JSONDecodeError, TypeError):
        continue  # <--- BỊ BỎ QUA TẠI ĐÂY KHI SNAPSHOT LÀ NULL!
```

#### Cơ chế sinh lỗi:
- Trong toàn bộ test suite cũ (`tests/test_api.py`, `tests/test_assistant_api.py`, `tests/test_assistant_streaming.py`, `tests/test_assistant_transactions.py`), các bài test khởi tạo prediction bằng cách gọi:
  ```python
  prediction = RiskPrediction(
      prediction_id="pred-1",
      student_key=StudentKey("s-1", "AAA", "2014J"),
      cutoff_day=CUTOFF_DAY,
      status="READY",
      feature_snapshot_id="snap-1",  # <-- ID giả lập, không có bản ghi trong bảng feature_snapshots!
      ...
  )
  insert_predictions(db, [prediction], ...)
  ```
- Bảng `feature_snapshots` hoàn toàn **không có bản ghi `snap-1`**. Khi câu lệnh `LEFT JOIN feature_snapshots fs` chạy, trường `fs.student_key_json` và `fs.features_json` trả về `NULL` (`None` trong Python).
- Lệnh `json.loads(None)` quăng ngoại lệ `TypeError`.
- Khối `except (json.JSONDecodeError, TypeError): continue` âm thầm bỏ qua tất cả các dòng dữ liệu tìm được.
- Kết quả: `matches` rỗng $\rightarrow$ `_student_prediction(...)` **luôn luôn trả về `None`**!

#### Hậu quả dây chuyền:
1. **Endpoint tạo Brief (`make_brief`):**
   Tại `src/learnguard/api.py:488`:
   ```python
   prediction = _student_prediction(..., prediction_id=prediction_id)
   if prediction is None:
       return jsonify(error="insufficient_data"), 422
   ```
   Vì trả về `None`, API ném lỗi `422 (insufficient_data)` thay vì `201 Created`. Điều này đánh sập test trong `test_api.py` và toàn bộ 5 test trong `test_assistant_transactions.py:AdvisorWriteTransactionTests`.
2. **Endpoint gửi tin nhắn Chat Trợ lý AI (`send_thread_message`):**
   Vì `pred_data` luôn là `None`, chat API không bao giờ vào nhánh gọi LLM / Gemini Provider / Mock Provider. Hệ thống lập tức rơi vào nhánh Fallback cứng:
   `"Hiện chưa tìm thấy hồ sơ dự báo rủi ro cho sinh viên ... tại mốc Ngày 27."` với `validation_status="no_prediction"` và `citations=[]`.
3. **8 ERRORS ném `IndexError` trong `AssistantMultiTurnTests`:**
   Các bài test multi-turn cài đặt mock provider để thu thập prompt được gửi đi (`self.prompts.append((context, prompt))`). Vì `pred_data` là `None`, mock provider không bao giờ được gọi $\rightarrow$ mảng `self.prompts` bị rỗng `[]` $\rightarrow$ lệnh `self._last_prompt()` gọi `self.prompts[-1][1]` ném lỗi `IndexError: list index out of range`.
4. **Các bài test Streaming & Citation:**
   Không thể test được streaming token hay trích xuất citation vì API bị chặn từ trước khi vào pipeline AI.

---

### Nhóm 2: URL Gọi API LLM Bị Biến Thành Markdown Link
> **Mức độ: NGHIÊM TRỌNG (Gây lỗi HTTP Adapter và fail Unit Test của Provider)**  
> **Tệp liên quan:** `src/learnguard/advisor.py`

#### Vị trí lỗi:
- Dòng 458 (`_chat_gemini`):
  ```python
  url = (
      f"[https://generativelanguage.googleapis.com/v1beta/models/](https://generativelanguage.googleapis.com/v1beta/models/)"
      f"{model}:generateContent?key={api_key}"
  )
  ```
- Dòng 494 (`_chat_claude`): `response = requests.post("[https://api.anthropic.com/v1/messages](https://api.anthropic.com/v1/messages)", ...)`
- Dòng 552 (`_chat_openai_responses_json`): `response = requests.post("[https://api.openai.com/v1/responses](https://api.openai.com/v1/responses)", ...)`
- Dòng 596 (`_invoke_chat`): `base_url="[https://api.openai.com/v1](https://api.openai.com/v1)"`
- Dòng 809 (`_stream_gemini`): `url = "[https://generativelanguage.googleapis.com/...](...)"`
- Dòng 846 (`_stream_claude`): `response = requests.post("[https://api.anthropic.com/v1/messages](https://api.anthropic.com/v1/messages)", ...)`
- Dòng 884 (`_stream_chat`): `base_url=base_url or "[https://api.openai.com/v1](https://api.openai.com/v1)"`

#### Cơ chế sinh lỗi:
- Trong quá trình soạn thảo/refactor, ai đó đã dùng công cụ thay thế chuỗi tự động khiến định dạng link Markdown `[url](url)` bị nhét vào mã nguồn Python thay vì giữ nguyên string URL thông thường.
- Khi thư viện `requests.post(url)` thực thi với chuỗi bắt đầu bằng `[https://...`, nó báo lỗi:
  `requests.exceptions.InvalidSchema: No connection adapters were found for '[https://...'`
- Trong test: `test_configured_gemini_assistant_provider_sends_prompts` kiểm tra URL mock nhận được và quăng assertion:
  ```text
  AssertionError: '[https://generativelanguage.googleapis.co[121 chars]-key' != 'https://generativelanguage.googleapis.com[61 chars]-key'
  ```

---

### Nhóm 3: Thay Đổi Chuỗi Thông Báo Fallback `no_prediction`
> **Mức độ: TRUNG BÌNH (Làm gãy Contract Test)**  
> **Tệp liên quan:** `src/learnguard/api.py:1470-1475` và `tests/test_assistant_api.py:783`

#### Cơ chế sinh lỗi:
- Trong `src/learnguard/api.py`, chuỗi thông báo fallback khi không có prediction được sửa thành:
  ```text
  Hiện chưa tìm thấy hồ sơ dự báo rủi ro cho sinh viên {student_id} tại mốc Ngày 27.

  Cố vấn nên kiểm tra lại mã sinh viên, chọn sinh viên từ danh sách theo dõi hoặc liên hệ trực tiếp với sinh viên để nắm bắt tình hình học tập thực tế.
  ```
- Tuy nhiên, trong `tests/test_assistant_api.py` (`_no_prediction_message`), contract kiểm tra mong đợi chuỗi gốc:
  ```text
  Hiện chưa tìm thấy hồ sơ dự báo rủi ro cho sinh viên {student_id} tại mốc Ngày 27.

  Cố vấn nên liên hệ trực tiếp với sinh viên để nắm bắt tình hình học tập thực tế.
  ```
- Điều này khiến 5 test cases trong `AssistantPredictionIdentityTests` bị fail do lệch câu chữ.

---

### Nhóm 4: Bắt Buộc SHAP Metadata nhưng Fixture Cũ Không Có
> **Mức độ: TRUNG BÌNH**  
> **Tệp liên quan:** `src/learnguard/api.py:76-89, 396-405` và `tests/test_api.py:320-330`

#### Cơ chế sinh lỗi:
- Hàm `_get_shap_direction(shap_value, metadata_valid)` mới được đưa vào yêu cầu `metadata_valid == True` mới diễn giải chiều rủi ro `"increases_risk"` hoặc `"decreases_risk"`. Nếu thiếu metadata, nó trả về `"undetermined"`.
- Trong `tests/test_api.py:test_enriched_evidence_and_actor_identity`, fixture `pred-1` được tạo từ lớp `RiskPrediction` nhưng không truyền trường `shap` (giá trị là `None`).
- Kết quả: `metadata_valid = False` $\rightarrow$ API trả về `risk_direction: "undetermined"`.
- Test cũ assert: `self.assertEqual(item["risk_direction"], "increases_risk")` $\rightarrow$ **FAIL**.

---

### Nhóm 5: Vi Phạm Quy Chuẩn Lint & Format (Ruff)
> **Mức độ: BLOCKER TRÊN CI**  
> **Tệp liên quan:** `api.py`, `assistant_context.py`, `advisor.py`

1. **`src/learnguard/api.py:27:5`**: `F401 [*] .contracts.PREDICTION_SCHEMA_VERSION imported but unused` (import biến hằng số nhưng không dùng).
2. **`src/learnguard/api.py:76:37`**: `PYI041 [*] Use float instead of int | float` trong type annotation của `_get_shap_direction`.
3. **`src/learnguard/assistant_context.py:277:13 & 289:13`**: `TRY004 Prefer TypeError exception for invalid type` (dùng `raise ValueError(...)` khi kiểm tra type của biến thay vì `TypeError`).
4. **Formatting:** Cả 3 tệp đều có nhiều khối mã vượt quá 88/100 ký tự và thụt lề tham số nhiều dòng chưa đạt chuẩn của Ruff Formatter.

---

## 3. Hướng Dẫn Sửa Chi Tiết Từng Bước (Action Plan)

### Bước 1: Sửa các lỗi URL và chuẩn hóa `advisor.py` (Thuộc sở hữu của Đạt)
1. Trong `src/learnguard/advisor.py`:
   - Xóa bỏ toàn bộ định dạng `"[https://...](https://...)"`, thay bằng URL thuần:
     - Dòng 458: `url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"`
     - Dòng 494: `requests.post("https://api.anthropic.com/v1/messages", ...)`
     - Dòng 552: `requests.post("https://api.openai.com/v1/responses", ...)`
     - Dòng 596: `base_url="https://api.openai.com/v1"`
     - Dòng 809: `url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:streamGenerateContent?alt=sse&key={api_key}"`
     - Dòng 846: `requests.post("https://api.anthropic.com/v1/messages", ...)`
     - Dòng 884: `base_url=base_url or "https://api.openai.com/v1"`
2. Kiểm tra nhanh:
   ```bash
   python -m unittest tests.test_assistant_llm -v
   ```
   *Kết quả mong đợi:* Tất cả các test adapter và provider trong `test_assistant_llm.py` phải PASS 100%.

---

### Bước 2: Khắc phục Data Contract `_student_prediction` trong `api.py` (Phối hợp Đạt + Công Anh)
Để vừa bảo đảm nguyên tắc Data Provenance (yêu cầu của AI-01) vừa tương thích ngược với các test fixtures và dữ liệu hiện hữu:
1. **Trong `src/learnguard/api.py` hàm `_student_prediction()`**:
   - Nếu bản ghi trong `risk_predictions` có `snapshot_id` và bảng `feature_snapshots` có dữ liệu: thực hiện validate đầy đủ 33 features và provenance snapshot.
   - Nếu `fs.snapshot_id` bị `NULL` (trường hợp test mock hoặc dữ liệu cũ chỉ có payload):
     - Không được ném exception hay `continue` bỏ qua bản ghi.
     - Đọc trực tiếp `student_key`, `cutoff_day`, `risk_factors` từ `payload_json` của prediction.
     - Chỉ yêu cầu snapshot nghiêm ngặt khi `ENVIRONMENT == "production"` hoặc thêm cờ graceful cho unit tests.
   - Ví dụ xử lý an toàn:
     ```python
     snapshot_key = None
     features = None
     if row["snapshot_student_key_json"]:
         try:
             snapshot_key = json.loads(row["snapshot_student_key_json"])
             features = json.loads(row["snapshot_features_json"])
         except (json.JSONDecodeError, TypeError):
             pass
     ```
2. **Khôi phục / Thống nhất chuỗi thông báo `no_prediction`:**
   - Trong `src/learnguard/api.py`, đưa câu trả lời fallback không có prediction về đúng contract gốc:
     ```python
     content = (
         f"Hiện chưa tìm thấy hồ sơ dự báo rủi ro cho sinh viên {student_id} tại mốc Ngày 27.\n\n"
         "Cố vấn nên liên hệ trực tiếp với sinh viên để nắm bắt tình hình học tập thực tế."
     )
     ```
3. **Cập nhật SHAP Metadata trong Fixture `test_api.py`:**
   - Trong `tests/test_api.py:test_enriched_evidence_and_actor_identity`, bổ sung metadata SHAP chuẩn cho prediction `pred-1`:
     ```python
     shap={
         "explained_class": "at_risk",
         "output_space": "raw",
         "base_value": 0.35,
         "contribution_scope": "all_features"
     }
     ```
   - Điều này giúp `_validate_shap_metadata` trả về `True`, cho phép tính hướng `increases_risk` đúng logic nghiệp vụ.

---

### Bước 3: Sửa lỗi Exception Type trong `assistant_context.py` (Đạt phụ trách)
Tại các dòng kiểm tra tính hợp lệ của kiểu dữ liệu:
- Dòng 277: Thay `raise ValueError(f"invalid feature value: {name}")` bằng `raise TypeError(...)`.
- Dòng 289: Thay `raise ValueError("invalid evidence record")` bằng `raise TypeError(...)`.

---

### Bước 4: Sửa Lint và Chạy Tự Động Format Toàn Dự Án
1. Xóa import thừa trong `src/learnguard/api.py:27`: Xóa `PREDICTION_SCHEMA_VERSION`.
2. Sửa type hint ở `src/learnguard/api.py:76`: Sửa `shap_value: int | float | None` thành `shap_value: float | None`.
3. Chạy lệnh tự động sửa và format:
   ```bash
   python -m ruff check --fix src/learnguard tests scripts
   python -m ruff format src/learnguard tests scripts
   ```
4. Xác nhận linter hoàn toàn sạch:
   ```bash
   python -m ruff check src/learnguard tests scripts
   python -m ruff format --check src/learnguard tests scripts
   ```

---

### Bước 5: Chạy Toàn Bộ Test Suite Xác Minh
Chạy lệnh kiểm tra hồi quy:
```bash
python -m unittest discover -s tests -v
```
*Mục tiêu nghiệm thu:*
- 0 failures, 0 errors.
- Toàn bộ 135+ tests (ngoại trừ các test PostgreSQL skip do thiếu môi trường cục bộ) đều đạt trạng thái **PASS**.

---

## 4. Phân Định Trách Nhiệm Thực Hiện
- **Đạt (LLM Engineer):** Sửa lỗi URL trong `advisor.py`, sửa exception trong `assistant_context.py`, giữ logic Context Builder và chạy format code phần AI.
- **Công Anh (Backend Lead):** Cập nhật `_student_prediction` trong `api.py` để hỗ trợ graceful fallback cho các fixtures không có snapshot, đồng bộ chuỗi thông báo contract với test suite.
- **Nguyên tắc:** Đạt không tự ý sửa đè các hàm truy vấn DB trong `api.py` mà không thống nhất trước với Backend Lead để tránh làm gãy transaction và audit contract của hệ thống.
