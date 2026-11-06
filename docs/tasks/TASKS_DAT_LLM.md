# LearnGuard — Tasks for Đạt (LLM & AI Engineer)

**Mục tiêu:** Hoàn thiện AI Assistant và Advisor Brief để hoạt động với dữ liệu OULAD thật, PostgreSQL, hội thoại nhiều lượt, citation được kiểm tra, fallback an toàn và LLM API thực tế.

**Phạm vi chính:** `src/learnguard/assistant_context.py`, Prompt Engine, Context Builder, LLM Provider, Guardrails, Citation, Fallback và AI tests.

> [!IMPORTANT]
> **Quy tắc phân định trách nhiệm:** Không thay đổi schema PostgreSQL hoặc logic Authentication do Công Anh sở hữu. Đạt phụ trách tầng logic AI, Context, Prompt, Guardrails và Tests liên quan.

---

## AI-01 — Hoàn thiện Context Builder và Data Isolation

**Ưu tiên: P0 | Phối hợp: Công Anh + Hùng**

**Hiện trạng:** Context Builder đã tồn tại, nhưng báo cáo audit phát hiện luồng Backend có thể lấy prediction của sinh viên khác khi không tìm thấy prediction phù hợp (`src/learnguard/api.py:743-755`).

**Việc cần làm:**
- Chuẩn hóa input theo `student_id`, `code_module`, `code_presentation`, `prediction_id`, `cutoff_day`.
- Chỉ nhận ML Prediction và Evidence đã được Backend xác minh quyền truy cập.
- Nếu không có prediction, trả trạng thái không đủ dữ liệu (`insufficient_data` / `not_found`), không tạo nội dung dự báo giả.
- Bảo toàn `risk_score`, `threshold`, `feature values` và các thuộc tính thống kê.
- Chỉ sử dụng evidence nằm trong phạm vi ngày 0–27 (loại trừ dữ liệu TMA/VLE sau cutoff).
- Phân biệt giá trị `0` với dữ liệu `null`/missing.
- Kiểm tra ngữ nghĩa SHAP (`explained_class="at_risk"`, `output_space="raw"`, `base_value`) trước khi diễn giải hướng đóng góp.
- Không đưa dữ liệu từ enrollment khác vào context.

**Kiểm thử:**
- Context hợp lệ với đầy đủ 33 features.
- Thiếu prediction $\rightarrow$ trả trạng thái lỗi chuẩn xác.
- Evidence sai sinh viên hoặc sai enrollment $\rightarrow$ từ chối tạo context.
- Evidence có timestamp sau cutoff $\rightarrow$ loại bỏ.
- Thiếu feature số hoặc SHAP metadata không đủ $\rightarrow$ xử lý an toàn.

**DONE khi:** Context Builder không thể tạo Advisor Context bằng prediction/evidence của sinh viên khác.

**Bàn giao cho Công Anh:** Input Context Contract, các mã lỗi/trạng thái chuẩn và bộ unit tests đi kèm.

---

## AI-02 — Tích hợp Multi-Turn AI Chat

**Ưu tiên: P0 cho demo | ACT-05 | Phối hợp: Công Anh + Quý**

**Hiện trạng:** AI Chat đã lưu hội thoại trong database nhưng hàm `_generate_assistant_reply()` chưa đưa lịch sử các lượt trước vào prompt, khiến AI bị mất trí nhớ ngữ cảnh (Stateless).

**Việc cần làm:**
- Nhận `chat_history` đã được Backend tải và kiểm tra quyền sở hữu (ownership).
- Xây dựng history thành danh sách các message role `user` và `assistant` theo thứ tự thời gian.
- Bắt đầu với tối đa 6 tin nhắn gần nhất theo Action Plan, đồng thời áp dụng giới hạn token budget an toàn.
- Chỉ sử dụng lịch sử thuộc cùng một `thread_id` và cùng phạm vi sinh viên (`student_id`).
- Cập nhật Prompt Engine để trả lời các câu hỏi tham chiếu đến lượt trước (câu hỏi follow-up).
- Không để nội dung lịch sử ghi đè system instructions hoặc guardrails.
- Xử lý trường hợp conversation history rỗng, quá dài, hoặc chứa tin nhắn lỗi/fallback.
- Giữ câu hỏi mới nhất đúng một lần trong prompt (tránh duplicate query).
- Không thay đổi cơ chế lưu trữ lịch sử do Backend quản lý.

**Bài test bắt buộc (Multi-Turn Scenario):**
- **Turn 1:** “Vì sao sinh viên 2065691 có nguy cơ cao?”
- **Turn 2:** “Trong các yếu tố đó, yếu tố nào đáng chú ý nhất?”
- **Turn 3:** “Vậy cố vấn nên làm gì tiếp theo?”

> [!NOTE]
> Phải kiểm tra rằng AI hiểu câu hỏi nối tiếp dựa trên cùng một sinh viên, không trả một bản Risk Report giống nhau ở mỗi lượt.

**DONE khi:** 3 lượt chat liên tiếp hoạt động mượt mà với cùng một thread; chuyển đổi thread/sinh viên không làm trộn context.

**Bàn giao cho Công Anh:** Interface nhận lịch sử tin nhắn, quy tắc cắt tỉa token (token truncation) và kết quả component tests.

---

## AI-03 — Hoàn thiện Prompt Engine và chất lượng tiếng Việt

**Ưu tiên: P0 | Phối hợp: Công Anh**

**Việc cần làm:**
- Tách rõ prompt dành riêng cho **Advisor Brief** (bản tóm tắt học thuật) và **AI Chat** (hội thoại tương tác).
- Quản lý phiên bản prompt rõ ràng (`prompt_version`).
- Yêu cầu AI trả lời trực tiếp câu hỏi bằng tiếng Việt tự nhiên, phù hợp với ngôn ngữ cố vấn học tập tại Việt Nam.
- Không trả raw feature keys (vd: `vle_click_homepage`), model hash hoặc evidence ID thô trong nội dung hiển thị cho cố vấn.
- **Tuân thủ ranh giới nhân quả:** Không dùng SHAP để khẳng định quan hệ nhân quả (SHAP chỉ phản ánh đóng góp toán học vào mô hình).
- Không tự bịa số liệu mới hoặc làm thay đổi giá trị của ML Prediction.
- Không suy đoán cảm tính về tâm lý, hoàn cảnh gia đình hoặc tài chính của sinh viên.
- Không tự ra quyết định can thiệp thay cho con người (bảo toàn nguyên tắc Human-in-the-Loop).
- Khi thiếu dữ liệu, phải nói rõ giới hạn thay vì phỏng đoán.
- Bảo đảm các khuyến nghị can thiệp được đưa ra sau thời điểm dự báo ngày 27 (vd: tuần 5 trở đi).
- Không để cấu trúc prompt cứng nhắc quá mức làm mất tính tự nhiên của hội thoại.

**DONE khi:** Câu trả lời dễ hiểu, mang tính hành động cao cho cố vấn và bảo đảm 100% tính kiểm chứng của dữ liệu.

---

## AI-04 — Citation & Output Guardrails

**Ưu tiên: P0 | Phối hợp: Công Anh + Hùng + Quý**

**Hiện trạng:** Báo cáo xác nhận Citation Validator đã kiểm tra evidence ID nhưng chưa đủ bằng chứng về mức kiểm tra ngữ nghĩa claim–evidence.

**Việc cần làm:**
- Kiểm tra tính tồn tại của Evidence ID trong context.
- Xác minh Evidence ID thuộc đúng prediction/enrollment của sinh viên được hỏi.
- Kiểm tra các số liệu cụ thể nêu trong claim (số lượt click, điểm số) có khớp với observed value trong evidence không.
- Phân biệt citation hợp lệ về mặt ID với citation thực sự hỗ trợ nội dung claim.
- Chặn đứng và loại bỏ citation giả/ảo giác do LLM tự bịa ra.
- Kiểm tra các nội dung sai thời điểm, suy diễn nguyên nhân và khẳng định chắc chắn không có cơ sở.
- Tuyệt đối không trả trực tiếp nội dung ra ngoài khi chưa vượt qua bộ kiểm tra Output Guardrails.
- Trả về citation metadata có cấu trúc (`evidence_id`, `feature`, `observed_value`, `shap_value`, `direction`) để Frontend mở Evidence Drawer.

> [!WARNING]
> Nếu chưa đủ khả năng kiểm tra một claim phức tạp, không được đánh dấu claim là fully verified.

**Test bắt buộc:**
- Citation không tồn tại trong context $\rightarrow$ Reject $\rightarrow$ Fallback.
- Citation thuộc về sinh viên khác $\rightarrow$ Reject.
- Nguồn ghi 4 lượt tương tác nhưng claim ghi 40 $\rightarrow$ Reject.
- LLM tự tính ra Risk Score khác với ML Model $\rightarrow$ Reject.
- Output hợp lệ $\rightarrow$ Trả về structured response hoàn chỉnh.

**DONE khi:** Câu trả lời không thể vượt qua validation chỉ vì gắn một evidence ID có thật một cách ngẫu nhiên.

---

## AI-05 — Advisor Brief và Safe Fallback

**Ưu tiên: P0 | Phối hợp: Công Anh**

**Việc cần làm:**
- Kiểm tra và củng cố luồng tạo Advisor Brief từ context đã xác minh.
- Bảo đảm cấu trúc brief đầy đủ: `summary`, `evidence_claims`, `suggested_actions`, `limitations` đúng schema JSON.
- Bảo toàn các brief đã được cố vấn phê duyệt (không bị ghi đè khi regenerate).
- Giữ riêng biệt trạng thái validation (`BRIEF_VALIDATED`, `BRIEF_FALLBACK`) và trạng thái human review (`PENDING`, `APPROVED`, `EDITED`, `REJECTED`).
- Khi LLM API không khả dụng, gặp lỗi mạng hoặc output không hợp lệ, lập tức kích hoạt Deterministic Safe Fallback.
- Fallback phải trả về văn phong tiếng Việt tự nhiên, không cần API key hay mạng ngoài.
- Không hardcode tên model hoặc thông tin kỹ thuật trong fallback.
- Không để lộ model hash, feature key hoặc citation token thô trong văn bản cố vấn đọc.
- Không tự ý thêm dữ liệu không có trong context vào fallback.
- Phân biệt rõ metadata `generation_method`: `validated_llm` và `validated_fallback`.

**DONE khi:** Có thể demo mượt mà cả một Advisor Brief hợp lệ và một trường hợp Safe Fallback mà vẫn giữ được Citation, Human Review và Audit Event.

---

## AI-06 — Reliability cho Gemini API

**Ưu tiên: P1 | ACT-08**

**Hiện trạng:** Gemini Adapter đã được tích hợp nhưng chưa có cơ chế retry và exponential backoff đầy đủ, dễ bị rơi vào fallback khi gặp spike tải.

**Việc cần làm:**
- Cấu hình timeout hợp lý cho từng request (vd: 8–10 giây) và giới hạn thời gian toàn request.
- Thiết lập cơ chế thử lại (Retry) có giới hạn (tối đa 3 lần) cho các lỗi tạm thời: HTTP `429` (Rate Limit), `503` (Service Unavailable), `504` (Gateway Timeout).
- Sử dụng thuật toán Exponential Backoff có jitter (`0.5s`, `1.0s`, `2.0s`); tôn trọng header `Retry-After` nếu có từ Google API.
- Tuyệt đối không retry vô hạn hoặc retry đối với lỗi xác thực (HTTP `401`, `403`).
- Khi vượt quá giới hạn thời gian hoặc số lần thử, chuyển hướng an toàn sang Safe Fallback.
- Ghi nhận đầy đủ metadata: `provider`, `model`, `latency_ms`, `retry_count` và `fallback_reason`.
- Không ghi API key hoặc thông tin PII của sinh viên trong log hệ thống.

**DONE khi:** Test giả lập 429 lần 1 $\rightarrow$ retry lần 2 trả 200 thành công; khi mất mạng kéo dài $\rightarrow$ chuyển fallback mượt mà trong <2 giây, không làm treo API.

---

## AI-07 — LLM Quality Evaluation

**Ưu tiên: P1 | ACT-09 | Phối hợp: Hùng**

Xây dựng bộ benchmark tối thiểu **30 trường hợp thực tế** từ dữ liệu OULAD đã xác minh (10 SV rủi ro cao, 10 trung bình, 10 an toàn).

**Chỉ số cần đo lường định lượng:**
- Tỷ lệ tuân thủ Schema JSON (`JSON/schema pass rate`).
- Tỷ lệ hợp lệ của Citation ID và Scope (`Citation validity`).
- Tính nhất quán về số liệu (`Numerical consistency`).
- Tính bám sát dữ liệu thực tế (`Factual Groundedness`), có rubric hoặc kiểm tra thủ công cho claim phức tạp.
- Điểm đánh giá chất lượng tiếng Việt (tự nhiên, chuẩn mực sư phạm).
- Mức độ hành động được của khuyến nghị (`Actionability rubric`).
- Độ trễ phản hồi phân vị p50 và p95 (`p50/p95 latency`).
- Tỷ lệ lỗi provider và tỷ lệ kích hoạt fallback (`Fallback rate`).

> [!IMPORTANT]
> Lưu trữ rõ ràng phiên bản mô hình (`gemini-2.5-flash`), phiên bản prompt, phiên bản dataset và kết quả đo lường thực nghiệm vào file `docs/audits/LLM_BENCHMARK_RESULTS.md`. Tuyệt đối không dùng số liệu ước tính.

**DONE khi:** Có script benchmark có thể chạy lại tự động (`python -m tests.test_llm_benchmark`) và xuất báo cáo kết quả thực tế.

---

## AI-08 — AI Automated Tests và Integration

**Ưu tiên: P0/P1 | Phối hợp: Công Anh**

**Yêu cầu bộ test suite toàn diện:**
- **Unit tests:** Context Builder, Prompt Engine, Citation Validator, Input/Output Guardrails, Fallback Generator.
- **Component tests:** Advisor Brief Service và AI Chat Service khi chạy với Mock LLM Provider.
- **Integration tests:** Luồng dữ liệu hoàn chỉnh: Prediction/Evidence $\rightarrow$ Context Builder $\rightarrow$ LLM/Fallback $\rightarrow$ Backend Persistence.
- **Multi-turn tests:** Kịch bản hội thoại 3 lượt liên tiếp kiểm tra ngữ cảnh.
- **Failure tests:** Giả lập timeout, HTTP 429, invalid citation, malformed JSON.
- **Live smoke test:** Script độc lập gọi Gemini API thật khi có cấu hình key; không chạy mặc định trong CI để tránh tốn quota.

**DONE khi:** Toàn bộ test suite AI có tính deterministic, chạy độc lập không cần API key ngoài, kết quả reproducible và Công Anh có thể tích hợp trực tiếp vào pipeline CI.

---

## AI-09 — True Streaming (Có thể hoãn sau Demo)

**Ưu tiên: P2 | ACT-11 | Phối hợp: Công Anh + Quý**

- Đánh giá và thử nghiệm chuyển đổi từ cơ chế Pseudo-Streaming (cắt từ hiện tại) sang **True Token Streaming** trực tiếp từ endpoint `streamGenerateContent` của Google Gemini SDK/REST.
- Bảo đảm nguyên tắc an toàn: Không hiển thị claim chưa được validate như một kết quả đã kiểm định chính thức.
- **Lưu ý:** Chỉ triển khai sau khi Multi-turn (AI-02), Citation (AI-04), Fallback (AI-05) và các kiểm thử P0 đã hoàn thành xuất sắc.

---

## Thứ tự Đạt cần Triển khai (Execution Order)

1. **AI-01 + AI-02:** Vá Context đúng sinh viên & tích hợp hội thoại nhiều lượt (P0 - Làm ngay).
2. **AI-03 + AI-04:** Tinh chỉnh Prompt tiếng Việt tự nhiên, Citation Validator & Output Guardrails (P0).
3. **AI-05:** Chuẩn hóa Advisor Brief và Safe Fallback (P0).
4. **AI-08:** Viết bộ test tự động đảm bảo kiểm thử vượt qua 100% (P0/P1).
5. **AI-06:** Thêm Retry/Backoff cho Gemini Provider (P1).
6. **AI-07:** Chạy bộ Benchmark đánh giá định lượng 30 ca kiểm thử (P1).
7. **AI-09:** Nâng cấp True Streaming nếu còn thời gian trước buổi bảo vệ (P2).

---

## Đầu ra Bàn giao Bắt buộc (Deliverables)

- [ ] File mã nguồn `src/learnguard/assistant_context.py` đã cập nhật multi-turn, guardrails và retry.
- [ ] API Response Contract rõ ràng bàn giao cho Công Anh và Quý.
- [ ] Bộ test suite AI bổ sung chạy pass 100% trong `tests/test_assistant_llm.py`.
- [ ] File báo cáo thực nghiệm `docs/audits/LLM_BENCHMARK_RESULTS.md` đo đạc trên 30 ca dữ liệu OULAD thật.
- [ ] Một kịch bản hội thoại mẫu 3 lượt chạy thành công trên dữ liệu sinh viên thật phục vụ demo.

