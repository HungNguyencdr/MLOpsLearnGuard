# LearnGuard — kế hoạch tích hợp và kiểm chứng trong 48 giờ


## 1. Mục tiêu và giới hạn

Tạo bản demo khởi chạy lại được, đi từ Dashboard → hồ sơ → bằng chứng → Advisor Brief → review/case decision. Đến cuối đợt phải có log test, kết quả CI và ba tình huống: bình thường, AI lỗi/fallback, Backend gián đoạn rồi phục hồi.

**Nguy cơ temporal leakage hiện hữu:** engine LightGBM đã cung cấp nhận 33 feature, gồm assess_cma_avg_score. Code lọc bài theo date_submitted từ ngày 0–27, nhưng OULAD không cho biết ngày công bố điểm. Không gọi dự báo này là hoàn toàn an toàn tại ngày 27. Giữ hai model .pkl hiện có; **không huấn luyện lại** trong 48 giờ. Việc bỏ điểm đòi hỏi model và đánh giá mới, phải có quyết định riêng sau demo.

### Đã có trong repository — không dựng lại

| Thành phần | Bằng chứng | Giới hạn cần xác minh |
|---|---|---|
| Data/ML | src/learnguard/data.py tạo cohort và 33 feature; ml_service.py kiểm schema và chấm `model_pipeline.joblib` kèm SHAP; CLI có prepare/batch-predict. | Thời điểm điểm được công bố, SHAP output space/class/base value, nguồn chi tiết của evidence, chất lượng trên cohort mới. |
| Backend | Flask, SQLite, token advisor/admin, prediction/evidence/brief/review/case/intervention/follow-up/audit/health API trong src/learnguard/api.py. | Phân quyền theo từng sinh viên, staging, review trên DB thật và incident runtime. |
| AI | src/learnguard/advisor.py có context, validator, provider adapter và fallback. LLM mặc định tắt. | Chưa có bằng chứng brief live được đánh giá; chưa có chat API. |
| Frontend | Next.js ở src/web có Dashboard, Students, Profile, Evidence Drawer, Brief/Review và Case Workflow. AI Chat là placeholder disabled. | Drawer dùng risk_factors từ prediction, chưa tải raw source qua Evidence API. |
| Test/CI | Lượt kiểm tra gần nhất: 19 Python unittest, 27 frontend unit tests đạt; CI đã khai báo lint/typecheck/unit/build/Playwright. | 10 Mock E2E mới được liệt kê, chưa chạy runtime tại máy Windows do spawn EPERM. PR CI và System E2E chưa xác minh. |

Số liệu OULAD/import trong [progress.md](../operations/progress.md) là kết quả đã ghi trước đây, không chứng minh DB demo hiện tại có dữ liệu thật. seed-demo chỉ tạo **SYNTHETIC DEMO**. Muốn gọi là dự báo OULAD, phải có sáu CSV nguồn, manifest/checksum, prepare, batch-predict và model version.

## 2. Contract dùng cho đợt này

| Luồng | Contract hiện hành |
|---|---|
| ML | Khóa (id_student, code_module, code_presentation), cutoff 27, đúng 33 cột trong src/learnguard/contracts.py; LightGBM mặc định, LR tùy chọn. |
| List/detail/evidence | GET /api/v1/cohorts; GET /api/v1/cohorts/{cohort_id}/predictions; GET /api/v1/risk-predictions/{id}; GET /api/v1/risk-predictions/{id}/evidence. |
| Brief/review | POST/GET /api/v1/risk-predictions/{id}/advisor-briefs; POST /api/v1/advisor-briefs/{id}/reviews với base_version, decision, reason, edited_text khi edit. |
| Case | POST/GET /api/v1/risk-predictions/{id}/case-decisions; intervention và follow-up được tạo thủ công. Review brief không tự tạo quyết định can thiệp. |
| Browser | Next route /api/* trong src/web/src/app/api làm proxy tới Flask. Mock E2E dùng page.route nên không kiểm chứng proxy/Flask/DB. |
| Status | Prediction: READY, INSUFFICIENT_DATA, PREDICTION_FAILED. Brief: BRIEF_VALIDATED, BRIEF_FALLBACK, BRIEF_FAILED. Không gọi template fallback là LLM validated. |

Không dùng các URL /api/v1/students, /api/v1/evidence/{evidence_id} hoặc advisor-brief:generate từ bản kế hoạch cũ như thể đã triển khai. JSON mẫu phải lấy từ [API contract](../contracts/api-contracts.md), contracts.py và response thật.

## 3. Backlog 48 giờ

| ID | Owner → người nhận | Công việc và tiêu chí nghiệm thu |
|---|---|---|
| **G1 · P0** | Công Anh → cả nhóm | Chốt một cohort OULAD và prediction_id demo; chạy lại prepare/batch-predict hoặc xác minh DB thật có manifest/checksum. Ghi model version, cutoff, số hồ sơ, is_demo và trạng thái LLM. Bàn giao lệnh chạy + API response. |
| **ML1 · P0** | Hùng → Công Anh/Đạt | Kiểm artifact/schema/threshold, cutoff test, 1–3 prediction cùng risk_factors; làm rõ SHAP semantics và source_refs. Giao test log, checksum, payload thật, giới hạn assess_cma_avg_score. Không train lại. |
| **BE1 · P0** | Công Anh → Quý/Đạt | Chạy Flask/DB demo; kiểm list/detail/evidence, brief, review 409, case/audit và health. Kiểm citation đúng prediction/scope. Giao HTTP log và DB state trước/sau review, kể cả sau reload. |
| **AI1 · P0** | Đạt → Công Anh/Quý | Test citation lạ, số liệu sai và provider timeout trên evidence thật. Nếu credential, guidelines và quyền gửi context được duyệt, thử một brief live và đánh giá thủ công; nếu chưa, giữ BRIEF_FALLBACK có nhãn. Giao brief JSON, validation status và test log. |
| **FE1 · P0** | Quý → Công Anh | Xác nhận CI Linux chạy npm ci, lint, typecheck, 27 unit tests, build và 10 Mock E2E; sửa lỗi browser nếu có. Giao link CI/log và trace khi fail. |
| **FE2 · P0** | Quý + Công Anh | Browser với API/DB thật: Dashboard → Profile → citation → brief → Edit/Approve hoặc Reject → reload; đối chiếu DB/audit. Phân biệt factor trong prediction với raw OULAD source. Giao record IDs, log và ảnh/video. |
| **OPS1 · P0** | Công Anh + Quý | Provider lỗi → fallback; Backend dừng → health/UI báo lỗi → khởi động lại → smoke pass. Giao timestamp, trạng thái và log. |
| **DOC1 · P0** | Công Anh tổng hợp; cả nhóm xác nhận | Báo cáo PASS/FAIL/NOT RUN, commit/PR/CI links và nhãn REAL OULAD / SYNTHETIC DEMO / MOCK API / FALLBACK / LIVE LLM. Nêu temporal leakage và test chưa chạy. |
| **NEXT1 · P1** | Đạt + Công Anh + Quý | Thiết kế chat API theo enrollment và citation sau khi P0 đạt. Placeholder hiện tại không tính là chat hoạt động. |

Nếu nhóm muốn loại feature điểm để xử lý temporal leakage, lập workstream riêng cho dữ liệu, model mới, split/evaluation và model card. Không gộp vào ML1.

## 4. Hai ngày và cổng kiểm tra

| Mốc | Trọng tâm | Cổng nghiệm thu |
|---|---|---|
| **Ngày 1, T+0–2h** | G1 chọn cohort/record; ML1 schema/checksum; BE1 endpoint; FE1 khởi chạy CI PR. | Có record OULAD + manifest/model version, API payload khớp contract, CI run ID. |
| **Ngày 1, T+2–4h** | AI1 fallback/validator; Quý đối chiếu UI với API; Hùng/Công Anh kiểm source_refs và temporal warning. | Citation đúng ID; không trình bày source metadata như raw evidence đã kiểm chứng. |
| **Ngày 1, T+4–8h** | Sửa lỗi tích hợp/CI; chạy Mock E2E trên Linux; chuẩn bị System E2E. | Python tests, web unit/build và Mock E2E có kết quả thật hoặc blocker cụ thể. |
| **Ngày 2, T+8–12h** | FE2 browser + DB review/reload; AI1 thử live brief nếu được phép; case decision tách review. | Normal demo đi hết luồng, có record đối chiếu. |
| **Ngày 2, T+12–14h** | OPS1 chạy AI failure và Backend outage/recovery. | Log ba kịch bản và smoke sau phục hồi. |
| **Ngày 2, T+14–16h** | DOC1 tổng hợp, chốt known issues, tập demo, freeze. | Cả nhóm xác nhận PASS/FAIL/NOT RUN, không gọi mock/fallback là live. |

Check-in tại T+0, T+4, T+8, T+12 và T+16 giờ làm việc. Mỗi owner báo kết quả có bằng chứng, blocker, người nhận và việc tiếp theo. Thay đổi contract phải cập nhật fixture/tests và báo người dùng contract trước merge.

## 5. Lệnh đúng theo repository

**Tại root** (sau khi cài dependency theo [README](../../README.md)):

    python -m ruff check src/learnguard tests scripts
    python -m ruff format --check src/learnguard tests scripts
    python -m unittest discover -s tests -q
    python -m learnguard.cli prepare
    python -m learnguard.cli batch-predict
    python scripts/smoke_test.py --cohort "CCC|2014J"

prepare cần sáu CSV OULAD trong data/raw; batch-predict dùng artifact có sẵn và DB đã init. Chọn cohort theo dữ liệu đã nhập, không mặc định CCC|2014J có ở mọi máy. Backend/Next.js phải chạy trước smoke. scripts/e2e_test.py kiểm API/proxy sau khi cấu hình URL/token; **không thay browser E2E**.

**Tại src/web:**

    npm ci
    npm run lint
    npm run typecheck
    npm run test:unit
    npm run build
    npx playwright install chromium
    npm run test:e2e:mock

Máy Windows ở lượt kiểm tra gần nhất chặn npm ci install script và browser process với spawn EPERM. npm ci --ignore-scripts và 27 unit tests qua shim cục bộ đã đạt. **CI Linux/PR phải chạy thật** để nghiệm thu. Không chuyển Mock E2E sang PASS chỉ vì Playwright liệt kê 10 tests.

## 6. Định nghĩa Demo Ready

| Tình huống | PASS khi | Giới hạn phải nói rõ |
|---|---|---|
| Normal | Prediction từ OULAD/.pkl có manifest; Next.js đọc qua Flask/DB; citation mở đúng factor/source metadata; review lưu/reload đúng; audit và case đối chiếu. | Source metadata hiện có chưa chứng minh từng raw OULAD row đã được truy vết trong UI. |
| AI failure | Provider timeout/invalid citation chuyển fallback hoặc lỗi có nhãn; prediction vẫn đọc được; không tạo review/case tự động. | Fallback không phải output LLM live validated. |
| Incident/recovery | Backend ngừng → health/UI báo lỗi; restart → smoke/workflow đọc được, có timestamp/log. | Unit test DB unavailable không thay demo outage runtime. |

**Bàn giao P0:** cổng test có log trên CI hoặc môi trường tái lập; ba tình huống có bằng chứng; temporal leakage, split theo dòng, local token, AI Chat placeholder và giới hạn raw evidence được ghi trong demo. Thiếu cổng nào thì ghi FAIL hoặc NOT RUN cùng owner/bước xử lý, không đánh dấu DONE.

## 7. Phụ thuộc sau 48 giờ

- Hùng → Công Anh/Đạt: prediction/model metadata, SHAP semantics và nguồn feature. Công Anh → Quý: API/DB record và evidence response. Đạt → Công Anh/Quý: brief status, citation validation và provider/fallback evidence.
- Auth hiện là token advisor/admin cho local demo; chưa có kiểm soát quyền theo từng sinh viên. Trước triển khai thực tế cần scope theo resource, identity provider và test 403.
- Sau demo: quyết định xử lý temporal leakage và đánh giá theo sinh viên/cohort; bổ sung raw evidence resolver; triển khai chat API có citation; đo hiệu năng/fairness/vận hành. Mỗi việc cần kế hoạch và test riêng.

[Master project plan](LEARNGUARD_MASTER_PROJECT_PLAN.md) là định hướng dài hạn. Khi khác biệt về route, schema, model hoặc trạng thái, ưu tiên code/contract hiện hành và ghi quyết định vào [decisions.md](../operations/decisions.md).
