# LearnGuard Ops v2.0 — Phụ lục kỹ thuật và hướng dẫn triển khai

Đọc sau [kế hoạch chính](LEARNGUARD_OPS_PLAN_V2.md). Dành cho Ops và các module owner. Các tên file, metrics, ngưỡng và câu lệnh mới là **đề xuất**, chưa triển khai hay chạy thử. Trạng thái code/config được đối chiếu trên checkout commit `71de2da` ngày 27/11/2026; không chạy lại hệ thống. Từ sau mốc này, `prepare` đã có báo cáo drift tự động; xem [runbook](runbook.md#kiểm-tra-drift-sau-prepare) và [trạng thái hiện tại](progress.md) trước khi thực hiện phần đề xuất về drift. Tài liệu audit `docs/LEARNGUARD_OPS_PLAN.md` không có trong checkout, nên phụ lục này không phụ thuộc vào nó. Không ghi kết quả giả hoặc sửa source của nhóm khi chưa duyệt.

## 1. Bắt đầu từ code đã có

| Khu vực | Vị trí code/config đã đối chiếu | Điểm tích hợp đề xuất |
|---|---|---|
| Data | `src/learnguard/data.py:253-380`, `postgres_data.py` | Validation và manifest trước snapshot; report khi prepare hoàn tất/thất bại |
| ML | `src/learnguard/ml_service.py`, `cli.py:155-201`, `model_pipeline.joblib` | Log batch begin/end, inference status, SHAP, kiểm SHA/schema/threshold |
| Flask | `src/learnguard/api.py:99-169,240-252,709-741` | Request counters/histogram, `/live`, `/ready`, `/metrics` internal mới |
| DB/audit | `src/learnguard/db.py`, `migrations/versions/0001`–`0003` | Run aggregate, audit reconciliation và quyền DB read-only cho metrics |
| LLM | `src/learnguard/advisor.py`, `assistant_context.py` | Provider latency, validation/fallback, prompt version, usage/cost nếu có |
| Web/BFF | `src/web/src/app/api/v1/[...path]/route.ts`, `src/web/src/components/cases/` | Forward request ID, phân biệt failure/fallback/stale và thao tác mô phỏng |
| CI & deployment | `.github/workflows/ci.yml`, `compose.yaml`, hai Dockerfile | Giữ test hiện có; thêm release candidate build, isolated smoke, monitoring service nếu được duyệt |
| Backup | `scripts/backup_db.py`, `scripts/restore_db.py`, `docs/operations/runbook.md` | Scripts hiện có phục vụ SQLite; PostgreSQL cần rehearsal riêng |

Các paths và symbols trong bảng được kiểm tra lại ở commit nêu trên; trạng thái test/CI hiện thời và deployment đích **chưa xác minh**. Bằng chứng code từng component nằm ở mục 2 của [kế hoạch chính](LEARNGUARD_OPS_PLAN_V2.md); trước PR cần kiểm lại branch, CI và những file đã thay đổi.

## 2. Cấu trúc triển khai gợi ý

```text
learnguard/
├── compose.yaml                         # hiện có: chỉ sửa khi cần
├── compose.monitoring.yaml              # đề xuất: Prometheus + volume
├── ops/
│   ├── prometheus/
│   │   ├── prometheus.yml               # scrape config
│   │   └── alerts.yml                   # alert rules
│   ├── drift/                          # batch comparison/report
│   ├── scripts/                        # smoke, backup/restore, demo
│   └── README.md
├── src/learnguard/                     # module hiện có
│   └── telemetry.py                    # đề xuất: logging + metrics helpers
├── tests/ops/                          # fixtures, alert/telemetry/recovery tests
├── .github/workflows/                  # CI hiện có + release-candidate nếu cần
└── docs/
    ├── operations/                      # runbook hiện có, checklist đề xuất
    └── LEARNGUARD_OPS_PLAN_V2/           # hai tài liệu v2 hiện tại
```

Không cần tạo toàn bộ folder ngay. Kiểm tra cấu trúc repo trước khi chọn vị trí; ưu tiên mở rộng module và workflow đã có, không thêm framework mới. Chia PR nhỏ theo A/B/C/D trong plan chính.

## 3. Telemetry contract tối thiểu

### 3.1. Structured log

Mỗi dòng là một JSON object UTC. Bắt buộc: `schema_version`, `ts`, `level`, `component`, `event`, `status`, `environment`, `correlation_id`, `config_version`. Event kết thúc có `duration_ms`; event lỗi có `error_code` từ danh sách cho phép. Thêm `request_id` (web/API) hoặc `run_id` (batch) và version liên quan theo từng luồng.

```json
{"schema_version":"ops-event-v1","ts":"2026-11-27T08:00:00Z","level":"INFO","component":"ml_inference","event":"ml_inference.batch.succeeded","status":"succeeded","environment":"demo","correlation_id":"run-demo-001","run_id":"run-demo-001","duration_ms":18400,"config_version":"demo-config-v1","model_version":"demo-model-v1","dataset_version":"demo-data-v1","feature_schema_version":"day27-v1","counts":{"ready":98,"abstained":2}}
```

Ví dụ **SYNTHETIC**, không phải log thực tế. Event status dùng `started`, `succeeded`, `failed`, `skipped`, `degraded`. Các error code cần chốt: `TEMPORAL_CUTOFF_VIOLATION`, `DATA_SCHEMA_INVALID`, `SCORE_AVAILABILITY_UNVERIFIED`, `FEATURE_SCHEMA_MISMATCH`, `MODEL_ARTIFACT_MISSING`, `INFERENCE_FAILED`, `SHAP_FAILED`, `DB_UNAVAILABLE`, `LLM_TIMEOUT`, `LLM_RATE_LIMIT`, `LLM_PROVIDER_ERROR`, `BRIEF_VALIDATION_FAILED`, `OVERSIGHT_VIOLATION`.

- BFF tạo/forward request ID có giới hạn ký tự/độ dài; Flask dùng ID đó cho log xuyên luồng. Batch có run ID riêng. Liên kết prediction/brief với run trong DB có quyền truy cập, không đưa ID cá nhân vào metrics.
- Log dùng route template, không raw path/query, body, prompt, response, feature row, actor/student ID, SQL parameters, credentials hoặc traceback chứa payload. Dùng allowlist field và error enum. Token usage là **số lượng**, không phải token nội dung/credential.
- Docker stdout logging có rotation giới hạn dung lượng (ví dụ `json-file`, `max-size: 10m`, `max-file: 3` cho demo, cần duyệt). Audit nghiệp vụ lưu ở DB; không thay thế bằng stdout.

### 3.2. Dữ liệu cần phát từ từng module

| Module | Phát lúc nào? | Dữ liệu tối thiểu |
|---|---|---|
| Data | import/prepare start, end, fail | dataset SHA, row/eligible/missing/duplicate/cutoff counts, schema, status |
| ML/SHAP | batch begin/end, inference/explanation fail | model/threshold/schema, duration, attempted/ready/abstained/failed counts, histogram risk score, explanation failure |
| API/BFF | cuối HTTP request | route template, method, status class, duration, request ID |
| LLM/Validator | provider call end; validator/fallback end | provider/model, latency, reason, status, token counts nếu có, prompt/guideline version |
| Review | sau transaction commit | aggregate review/decision counts, audit match, oversight violations; lưu audit gốc trong DB |

**Versioning:** raw/processed dataset SHA, snapshot/schema/cutoff, model + preprocessing SHA, validation threshold/policy, prompt/guidelines SHA, provider/model ID, Git commit/image digest, canonical non-secret config digest. Không băm hoặc log secret values. Prediction liên kết run/manifest; brief liên kết prediction và prompt/provider/config/validation; audit liên kết review/decision. Version khác benchmark phải xác minh trước promote, không tự gán số liệu đánh giá.

## 4. Monitoring stack: một cách triển khai cụ thể

### 4.1. Luồng thu thập

1. **Nếu nhóm duyệt Prometheus**, Flask instrument request counters và latency histogram qua dependency mới `prometheus_client`. Endpoint `/metrics` **chưa có**; giữ riêng admin JSON `/api/v1/metrics` hiện có. `compose.yaml:70-71` publish toàn bộ backend tại `127.0.0.1:5000` trên host, nên chỉ thêm Flask route **không** làm route đó thành “Compose-internal”. Trước khi merge, chọn và test một kiểm soát thực: listener metrics tách riêng không publish ra host, **hoặc** route yêu cầu bearer token chỉ cấp cho Prometheus qua secret file; không log token. Không để BFF/reverse proxy public forward `/metrics`; kiểm truy cập được từ monitor và bị từ chối ở đường host không có quyền.
2. Prometheus (chưa có trong Compose) chạy service riêng, scrape Flask mỗi 15 giây trong demo, tự scrape chính nó, lưu time series vào volume riêng; đề xuất retention 7 ngày cho demo. Giao diện Prometheus dùng nội bộ/loopback (ví dụ host port 9090 nếu còn trống). Không mở internet mặc định.
3. Health: `up{job="learnguard-api"}` báo scrape backend thành công hay không. Thêm DB readiness gauge bằng kiểm tra DB read-only, timeout ngắn, có thể cập nhật ở lúc scrape hoặc background probe có freshness. DB down phải vẫn trả metrics khi có thể, `db_ready=0`; không để lỗi truy vấn batch metrics làm chết cả endpoint. Nếu cả API chết, Prometheus vẫn có `up=0`. Không coi scrape thành công là toàn bộ API khỏe.
4. Batch ngắn hạn không dùng counter trong process CLI làm nguồn duy nhất. Sau mỗi run, lưu một bản aggregate có run ID, timestamp, version, status, counts, distribution/drift report vào DB hoặc bảng metadata đã có phù hợp (migration mới nếu cần). Backend đọc các aggregate này và expose gauge/report gần nhất của từng loại job; không trộn version/cohort. Nếu DB mất kết nối, đánh dấu unavailable và không trả dữ liệu cũ như mới. Ghi log start/fail và giữ kết quả failed/aborted bền vững khi có thể; nếu job bị kill, kiểm tra run stuck theo lịch đã duyệt hoặc kiểm tra thủ công khi demo.
5. P0 demo dùng một API process phục vụ metrics để tránh nhân đôi/split counters. Nếu có nhiều worker, thiết kế `prometheus_client` multiprocess đúng lifecycle hoặc collector tổng hợp đã kiểm chứng trước khi release; không tự dùng registry đơn process cho nhiều worker. Histograms dùng buckets phù hợp latency, counter có reset khi restart và query `increase`/`rate` theo window.
6. Dashboard P0: Prometheus expression/Alerts UI cho system/LLM; báo cáo batch và review dạng Markdown/JSON/HTML có timestamp và status. Grafana/Alertmanager là P1. Alert P0 là rule tự động firing/clear có owner theo dõi trong diễn tập; chưa cam kết gửi thông báo ngoài UI.
7. **Next.js là thành phần P0 cần kiểm riêng.** Trước và trong demo, chạy một probe HTTP lặp lại được đến `web:3000` hoặc host `127.0.0.1:3000`, rồi smoke luồng BFF đọc cohort với fixture và xác thực test phù hợp. Ghi timestamp, HTTP status, thời gian và kết quả; redirect/login page đơn thuần không chứng minh BFF dùng được. Có thể dùng script/CI smoke trước khi thêm exporter mới; nếu muốn alert Web tự động, phải bổ sung nguồn probe độc lập và test firing/clear. Backend `up=1` không chứng minh Web khỏe.
8. Monitoring cũng có thể hỏng: trước demo Ops kiểm Prometheus target/self-scrape, last scrape, rule load và volume; nếu không có data thì ghi `UNKNOWN`, dùng Docker logs/health để điều tra. Prometheus tự giám sát không chứng minh nó còn sống khi cả service/host chết.

### 4.2. Cấu hình minh họa (không phải config đã chạy)

```yaml
# ops/prometheus/prometheus.yml — SYNTHETIC TEMPLATE; chưa có service/route/token
global:
  scrape_interval: 15s
  evaluation_interval: 15s
rule_files:
  - /etc/prometheus/alerts.yml
scrape_configs:
  - job_name: learnguard-api
    metrics_path: /metrics
    scrape_timeout: 5s
    static_configs:
      - targets: ['backend:5000']  # chỉ sau khi /metrics có kiểm soát truy cập
  - job_name: prometheus
    static_configs:
      - targets: ['localhost:9090']
```

```yaml
# ops/prometheus/alerts.yml — demo rules, PROVISIONAL
groups:
  - name: learnguard-demo
    rules:
      - alert: LearnGuardBackendScrapeDown
        expr: up{job="learnguard-api"} == 0
        for: 30s
        labels:
          severity: critical
        annotations:
          summary: "Backend metrics scrape failed"
      - alert: LearnGuardDatabaseUnavailable
        expr: learnguard_db_ready{job="learnguard-api"} == 0
        for: 30s
        labels:
          severity: critical
        annotations:
          summary: "Database readiness check failed"
      - alert: LearnGuardTelemetryMissing
        expr: absent_over_time(up{job="learnguard-api"}[1m]) or ((up{job="learnguard-api"} == 1) unless on(job, instance) learnguard_db_ready{job="learnguard-api"})
        for: 30s
        labels:
          severity: warning
        annotations:
          summary: "Expected telemetry is missing"
```

Alert demo kiểm cả activation và recovery. Khi backend mất scrape, DB status phải là unknown chứ không tự gán DB healthy; dùng `up` để xác định dữ liệu còn đáng tin. Các rule trên chỉ là ví dụ minh họa, cần bổ sung cấu hình credential scrape nếu chọn route có token, sau đó chạy `promtool check config`, `promtool check rules`, fixture test và Compose thật. Chốt tên service, port, image version, network, volume và quyền trước khi merge. Không suy diễn alert ngay sau 30s chính xác vì còn scrape/evaluation interval.

## 5. Metric dictionary P0

Các tên dưới đây là hợp đồng đề xuất (prefix `learnguard_`). Counter = số tăng dần trong một process; gauge = giá trị hiện tại; histogram = phân bố; report = số liệu tổng hợp đã lưu. Không dùng `student_id`, `request_id`, `brief_id`, raw text làm labels. Labels giới hạn: route template, method, status class, reason enum, job, provider/model allowlist; batch/slice version dùng chủ yếu trong report. Không có mẫu thì không tính tỷ lệ; denominator bằng 0 trả `UNKNOWN`. Hard gate là kiểm tra trước publish/action, không chờ alert.

| Metric | Nguồn / loại | Công thức / cửa sổ và response |
|---|---|---|
| `up`, `learnguard_db_ready` | Prometheus / gauge đề xuất | scrape success và readiness; rule `for: 30s` PROVISIONAL, không bảo đảm phát hiện đúng 30 giây; verify 10 probe liên tiếp + smoke trước kết luận recovery |
| Next.js Web availability/BFF smoke | probe report (chưa có) | kiểm Web HTTP và BFF đọc dữ liệu fixture theo lịch demo; status `UNKNOWN` nếu probe không chạy; Ops/Web điều tra khi lỗi dù API `up=1` |
| `learnguard_http_requests_total` | Flask / counter | theo route/method/status; loại `/metrics`, health probes khỏi SLI read nghiệp vụ |
| `learnguard_http_request_duration_seconds` | Flask / histogram | p50/p95; read p95 <1s, ≥100 eligible requests/1h; p99 tham khảo khi đủ mẫu, không gate |
| Read success/error | derived counter | eligible read = 2xx+5xx cho contract demo (loại expected 4xx, health, redirect; unexpected 4xx theo dõi riêng); success=2xx/eligible, error=5xx/eligible; ≥98% success, >2% error WARN; N≥100/1h |
| `learnguard_batch_last_success_timestamp_seconds`, batch status | run report/gauge | mỗi run; nếu có lịch đã duyệt, trễ >30m hoặc job failed cảnh báo; không giả định batch chạy hàng ngày |
| schema/duplicate/cutoff violations | validation report | số vi phạm contract mỗi run; HARD >0 chặn batch hoặc quarantine theo contract, không publish invalid snapshots |
| missing rate | feature report | missing/eligible rows mỗi feature; reference +5 điểm % WARN, xem semantics trước xử lý |
| artifact/schema/score availability status | gate/report | thiếu/mismatch/không chứng minh availability → HARD chặn release/run liên quan |
| prediction failure, abstention | batch report | failed/attempted, abstained/attempted; count >0 điều tra, failure rate >1% cảnh báo cao; abstention >5% khi N≥100 WARN |
| SHAP failure | batch report | failed explanations/attempted explanations; count >0 điều tra, >1% cảnh báo cao; không hiển thị evidence lỗi |
| risk score, at-risk rate | batch histogram/report | flagged/ready (báo riêng abstained/failed trên attempted); thay đổi >10 điểm % với reference tương thích, N≥200 → ML/Advisor kiểm workload |
| feature/prediction drift | batch report | PSI >0,2 với N≥200 mỗi reference/current, cùng schema/cohort; investigation, không auto retrain |
| `learnguard_llm_provider_requests_total`, `learnguard_llm_provider_duration_seconds` | LLM adapter / counter, histogram | provider success/error/timeout, p50/p95; p95>30s hoặc timeout>5% khi N≥20/1h → LLM kiểm provider |
| `learnguard_brief_attempts_total`, terminal outcomes | brief orchestrator / counters | 1 logical attempt có 1 terminal status; validated/attempts là tỷ lệ brief được validate từ LLM (tách provider thật/mock/disabled trong báo cáo); (validated+safe fallback)/attempts là functional availability; fallback/attempts >20% khi N≥20/1h → WARN |
| validation failure | validator count / report | invalid candidate/checked candidate, N≥20/1h; >5% WARN; unsupported claim nghiêm trọng → safety review, không dựa solely vào schema validator |
| token/cost | usage metadata | token counts và estimated cost theo provider/model, ngày, price version; không có usage/giá thì UNKNOWN; không ghi 0 giả |
| pending reviews, review decisions | DB aggregate | pending = case eligible chưa review theo workflow đã chốt; counts approve/edit/reject theo ngày; capacity do Advisor duyệt |
| audit completeness, oversight violations | DB invariant/report | matched audit/committed required actions =100%, 0 unauthorized intervention; HARD, chặn transaction/action trước khi xảy ra và reconcile sau |

Tất cả ngưỡng số vận hành là **PROVISIONAL**, đề xuất để hiệu chỉnh, không phải kết quả đo. Dùng tỷ lệ failure và failure count tách biệt, không so counter với phần trăm. Thêm metrics freshness và coverage nếu có nhiều run/cohort; batch zero records không được xem là thành công bình thường nếu không có lý do hợp lệ. P1 gồm CPU/RAM, cost caps, review completion, delayed-label evaluation và slices sau khi P0 ổn định.

## 6. Drift detection từng bước (Data/ML + Ops)

**Ví dụ:** model được train trên sinh viên có số ngày active LMS tương đối cao, nhưng cohort mới có phân phối active_days thấp hơn. Có thể do hành vi thay đổi, học phần khác, hoặc nguồn LMS bị thiếu. Drift alert không xác định nguyên nhân.

1. Chọn reference snapshot từ dữ liệu train đã phê duyệt, giữ checksum/schema/cutoff/model/threshold; không dùng test để fit reference hoặc tuning. Với prediction drift, tạo reference risk scores từ cùng serving model, ghi nguồn; chú ý khác biệt in-sample/out-of-sample khi diễn giải.
2. Chọn một hoặc hai feature quan trọng đã có trong allowlist thực tế (ví dụ tổng click và active days nếu hợp lệ) cùng risk score. So cohort tương thích; không so data tuần 2 với tuần 4. Nếu cohort không tương thích, báo limitation thay vì kết luận drift.
3. PSI = tổng trên các bin của `(current proportion - reference proportion) × ln(current proportion / reference proportion)`. Fit bin boundaries từ reference (ví dụ quantiles; bỏ biên trùng, xử lý constant feature riêng); cố định bin cho current, có bin thiếu/ngoài phạm vi, smoothing epsilon nhỏ và normalize lại. Feature categorical dùng tập category reference và bin `OTHER`/`MISSING`. Ghi rõ phương pháp, binning, epsilon và N. Minimum N≥200 mỗi tập là đề xuất; thấp hơn báo `INSUFFICIENT_SAMPLE`.
4. Tính PSI và at-risk rate difference. Ghi report version, run ID, reference/current SHA, N, bin proportions, missingness, threshold và outcome `OK`, `INVESTIGATE`, `INSUFFICIENT_SAMPLE` hoặc `UNKNOWN`. Batch output giữ bền vững để truy vết. Không xuất student rows.
5. Tạo test fixture phân phối giống nhau và phân phối bị thay đổi; dữ liệu synthetic ghi nhãn rõ. Kỳ vọng PSI gần 0 với cùng phân phối, alert với shift đủ lớn, và no-data với N thấp. Đừng công bố synthetic test là drift thật.
6. Khi alert: Data kiểm missing/source/schema trước, ML kiểm cohort/model/threshold và Advisor workload. Có thể hold publish nếu input contract sai; drift hợp lệ chỉ đánh dấu cần review. Chỉ retrain khi có đánh giá, phê duyệt và model mới qua release gate.

Delayed-label report (P1) dùng outcome từ luồng riêng, khóa student–module–presentation và eligibility tại day27, ghép đúng model/run, báo label coverage/maturity, sample size và confusion matrix/Precision/Recall/F1/PR-AUC/FPR/FNR/Precision@K/Recall@K; fairness theo course/presentation hoặc nhóm được phép với minimum N. OULAD historical replay là offline simulation, không phải production performance. Đây không phải dependency của P0 alert hoặc final demo.

## 7. CI/CD, release và backup — làm theo thứ tự

**PR thường:** giữ Ruff/unittest, PostgreSQL fixture, Web lint/typecheck/unit/build/Playwright mock đang có theo audit. Bổ sung test telemetry redaction, cutoff/adversarial target, artifact/schema mismatch, fallback, permission/audit, drift small N và alert rule fixture. Không cần model retrain hoặc provider thật mỗi PR.

**Release candidate:** build image backend/web từ commit đã chọn, kiểm artifact SHA, chạy Compose với project name/volume/database riêng và synthetic fixture, migration, `/live`/`/ready`, `/metrics`, read/brief mock/review/audit smoke. Không nhầm smoke pass với full model evaluation. Thêm real provider/OIDC test chỉ khi được duyệt, dữ liệu synthetic và budget rõ.

**Trước deploy demo:** Data/ML xác minh cutoff, model và threshold; LLM/Web xử lý các blocker luồng nhạy cảm và UI; ghi release manifest bất biến, backup DB, rehearsal migration trên bản sao, deploy image đã duyệt, chạy smoke. Dùng tag/digest thực tế, không dùng `latest` làm cơ chế rollback.

**Backup PostgreSQL:** dùng `pg_dump` định dạng custom, ghi checksum và revision, lưu nơi hạn chế quyền truy cập; kiểm `pg_restore --list`, restore vào DB trống cô lập rồi so revision/FK/counts/audit và chạy smoke. Lấy lệnh, role và service name từ Compose/runbook repo; không copy credential vào lệnh/log, không khôi phục trực tiếp đè lên DB đang chạy. P0 cần một backup/restore rehearsal và backup trước migration/release có thay đổi DB. Pilot thật cần lịch, off-host retention và owner; RPO 24h/RTO 4h trong `docs/operations/runbook.md:90` là đề xuất provisional, chưa chứng minh. Đo recovery thực trong demo, không lấy thời gian restart làm toàn bộ RTO.

## 8. Runbook: sự cố ưu tiên diễn tập

Một runbook trả lời: phát hiện thế nào → tìm nguyên nhân → ngăn tác hại → phục hồi → kiểm chứng. Sau sự cố ghi timestamp, version, impact, action, owner và bài học. Không đưa dữ liệu sinh viên vào issue hoặc alert.

| Sự cố | Phát hiện / chẩn đoán | Xử lý và phục hồi | Kiểm chứng / owner |
|---|---|---|---|
| DB/backend unavailable | `up=0` hoặc DB readiness=0; xem Compose status, network, disk, logs | Ngừng write bị ảnh hưởng, không giả thành công; restart DB/service trên demo cô lập hoặc rollback image/config tương thích | Alert clear, 10 probe pass, smoke và DB/audit counts; Ops/Backend |
| Cutoff/target leakage | Validator/test hoặc score availability chưa chứng minh | Quarantine run/model; ML loại feature hoặc chứng minh availability, train/evaluate lại khi cần; không chỉ sửa log | Adversarial test 100% ca tiêm leakage bị chặn, manifest/model approval; Data/ML |
| Missing features/inference/SHAP fail | Batch invalid, failed, abstain, evidence missing | Không tạo score/evidence giả; hold run hoặc abstain; nếu chỉ SHAP lỗi, hiển thị giới hạn và không dùng evidence đó trong brief | Fixture, schema/SHA, status và sample evidence; ML/Backend |
| Drift/at-risk rate bất thường | PSI hoặc rate vượt ngưỡng với N đủ | Kiểm nguồn, cohort, version, threshold, workload; stale result chỉ dùng nếu cùng scope, đã duyệt và ghi rõ timestamp; không tự retrain | Báo cáo nguyên nhân/exception hoặc rerun hợp lệ; Data/ML/Advisor |
| LLM outage/timeout/invalid brief | Provider errors, timeout, validator/rubric fail | Rule fallback có nhãn, không sửa risk score; chặn unvalidated content, nếu cần tắt streaming; rollback prompt/provider đã duyệt | Validator/fallback tests, không claim thiếu nguồn, UI đúng; LLM/Backend |
| Oversight/audit violation | API/DB invariant hoặc reconciliation fail | Khóa action ảnh hưởng; giữ audit, thông báo owner; sửa transaction/permission, không xóa lịch sử | Negative tests, 0 violation, audit completeness 100%; Backend/Advisor |
| Release/model/schema mismatch | Smoke hoặc manifest gate fail | Dừng publish/writer; dùng cặp image/config/model/threshold/schema đã duyệt, chỉ nếu tương thích DB; nếu không thì forward-fix hoặc restore được duyệt | Smoke, schema/manifest, audit và release record; Ops/ML/DB |

### 8.1. Danh mục 15 sự cố để lập runbook chi tiết

Mỗi lần xử lý tuân theo **Detection → Diagnosis → Containment → Response → Recovery → Verification → Postmortem**. `S1` là vi phạm safety/oversight/dữ liệu, `S2` là mất chức năng chính, `S3` là suy giảm cần điều tra. Ngưỡng monitoring trong §5 còn provisional; hard gate về cutoff và human oversight không phụ thuộc ngưỡng. Bảng này là hướng dẫn phản ứng, chưa phải bằng chứng đã diễn tập.

| Sự cố; mức | Phát hiện và chẩn đoán | Containment/fallback; recovery và verification; owner |
|---|---|---|
| 1 Backend unavailable; S2 | `/live` hoặc scrape fail; kiểm Compose process, log, image tag | Dừng write/retry gây nhầm thành công; restart hoặc rollback image/config tương thích; `/live`,`/ready`, Web smoke pass; Ops/Backend |
| 2 DB connection failure; S2 | `/ready` 503 hoặc `db_ready=0`; kiểm DB process, network, disk, schema revision | Không ghi review/audit giả; khôi phục DB/credential hoặc restore bản sao đã kiểm; query/read/write synthetic và audit pass; Ops/DB |
| 3 Data Pipeline failure; S2 | `import-oulad`/`prepare` fail hoặc run trễ; kiểm manifest, SHA, schema/count | Giữ last good run có nhãn thời gian, không publish snapshot lỗi; sửa nguồn và rerun idempotent; đối chiếu SHA/count/cutoff; Data/Ops |
| 4 Future data/target leakage; S1 | Temporal test/availability gate fail; xác định cột và thời điểm khả dụng | Quarantine run/model; không dùng score cho pilot; Data/ML chứng minh availability hoặc loại feature và retrain/evaluate; adversarial tests + approval pass; Data/ML/Product |
| 5 Missing/corrupted features; S2 | Missing/invalid rate tăng, schema mismatch; so nguồn và null semantics | Abstain/hold, không bịa giá trị; tái tạo snapshot từ nguồn pin; schema/checksum/sample kiểm lại; Data/ML |
| 6 Significant data drift; S3 | PSI với đủ N/reference; kiểm cohort, schema, source và seasonality | Điều tra, có thể giữ run trước nếu phù hợp scope; sửa ETL nếu hỏng, không auto retrain; report nguyên nhân/exception được duyệt; Data/ML |
| 7 Abnormal at-risk rate; S2 | Flagged rate lệch reference; kiểm threshold/model/cohort/score histogram | Tạm dừng publish ưu tiên nếu workload không an toàn; quay lại cặp run/model được duyệt hoặc policy mới; rate/capacity review pass; ML/Advisor |
| 8 ML inference failure; S2 | Batch FAILED/exception; kiểm artifact SHA, schema, numeric input | Không sinh score giả; restore cặp artifact/schema approved, rerun; fixture inference + DB counts pass; ML/Ops |
| 9 SHAP explanation failure; S2 | Explanation count/failure hoặc evidence thiếu; kiểm preprocessor và feature mapping | Ẩn factor lỗi, brief không trích evidence thiếu; sửa/rollback model+SHAP path; sample evidence IDs pass; ML/Backend |
| 10 LLM provider unavailable; S3 | Provider errors; kiểm approval, network và provider status | Chuyển provider `none`, brief `rule_template` có nhãn; chỉ mở lại sau smoke/approval; validator và fallback pass; LLM/Ops |
| 11 LLM timeout/rate limit; S3 | Timeout/429 tăng; kiểm quota, retry, latency | Giới hạn calls và fallback, không retry vô hạn; phục hồi quota/provider approved; synthetic request + budget pass; LLM/Ops |
| 12 Invalid/unsupported Advisor Brief; S1 nếu đã hiển thị | Validator/rubric fail; kiểm prompt/evidence/version, riêng streaming hậu kiểm | Chặn nội dung chưa validate trong luồng nhạy cảm, fallback; rollback prompt/provider hoặc sửa validator; regression + human rubric pass; LLM/Product |
| 13 Excessive LLM cost; S3 | Usage/cost vượt ngân sách được duyệt; kiểm usage, price version, retries | Provider `none`/rate limit; mở lại theo budget approved; daily aggregate trong hạn, nếu usage không có ghi `UNKNOWN`; LLM/Ops |
| 14 Model/feature schema incompatibility; S2 | Load/validation fail; so schema/model/threshold manifest | Dừng batch; deploy cặp tương thích đã duyệt hoặc forward fix; fixture inference + smoke pass; ML/Ops |
| 15 Human oversight violation; S1 | Intervention thiếu case decision `intervene` hoặc audit mismatch; đối chiếu DB transaction | Khóa action liên quan, giữ audit bất biến; sửa invariant và reconcile theo quy trình; negative tests + audit completeness 100%; Backend/Product/Ops |

P0 **không** đòi diễn tập đủ 15 sự cố; phải diễn tập ba tình huống demo, backup/restore và rollback trên môi trường cô lập. Sau mỗi sự cố ghi incident ID, impact, phiên bản liên quan, thời điểm, quyết định, thời gian phục hồi và postmortem mà không đưa hồ sơ sinh viên vào issue/log.

### 8.2. Checklist diễn tập production incident (DB)

- [ ] Xác nhận project Compose demo riêng, không dùng DB shared; có backup và baseline smoke pass.
- [ ] Ops quan sát Prometheus targets/Alerts và API logs; ghi thời điểm bắt đầu.
- [ ] Dừng service PostgreSQL demo (tên thực tế lấy từ `compose.yaml`); không xóa volume.
- [ ] Kiểm `/ready`, DB readiness gauge, alert chuyển pending → firing; nếu API metrics cũng mất, quan sát scrape-down.
- [ ] Web hiển thị trạng thái lỗi phù hợp; không báo write/review thành công khi DB down. Ghi correlation ID, diagnosis và containment.
- [ ] Khởi động lại DB; kiểm readiness và alert clear, probe ổn định, smoke review/audit với fixture.
- [ ] So dữ liệu trước/sau, ghi thời gian phát hiện và phục hồi thực tế. Nếu thất bại, dùng runbook và không đánh dấu PASS.

### 8.3. Evidence bundle cuối kỳ

| Bằng chứng | Mục đích |
|---|---|
| Release manifest + CI links/logs | Tái lập bản đang demo |
| Data/ML validation và model evaluation report | Chứng minh cutoff, threshold, chất lượng model trong phạm vi đánh giá |
| Metrics snapshot + drift report | Quan sát được system và model; phân biệt synthetic/offline/operational |
| Alert firing/clear + incident timeline | Chứng minh phát hiện, xử lý và phục hồi |
| Backup/restore và rollback record | Chứng minh dữ liệu và release có thể khôi phục |
| Advisor brief/fallback + review/audit tests | Chứng minh human oversight và LLM safety |

## 9. Các quyết định cần nhóm duyệt trước khi triển khai

- Plan V2 **đề xuất mặc định** Prometheus cho alert demo P0; nhóm có thể chọn probe + Python evaluator nếu chứng minh cùng acceptance criteria. Nếu chọn Prometheus, duyệt dependency, host, port, retention, owner và kiểm soát truy cập `/metrics`. Grafana/Alertmanager là P1.
- Score availability, model/threshold provenance, schema inference tách khỏi evaluation (`target` được phép trong frame hiện tại theo audit nhưng không được vào model inputs); chỉ dùng artifact đã phê duyệt.
- Streaming policy, UI email mô phỏng, provider approval/data sharing, privacy và audit retention; capacity cố vấn.
- Baseline drift, thresholds/windows, giới hạn demo so với pilot. SLO chưa đo là provisional.
- Phân owner, effort, thứ tự PR và điều kiện sign-off. Không chờ ground truth để hoàn tất monitoring P0; đánh giá offline vẫn là yêu cầu ML riêng.

**Nguồn có trong checkout:** `src/learnguard/`, `src/web/`, `compose.yaml`, `.github/workflows/ci.yml`, `migrations/`, `docs/reference/CHỦ ĐỀ 4.docx`, `docs/reference/LEARNGUARD_IMPLEMENTATION_PLAN.md`, `docs/operations/runbook.md` và tài liệu ML/LLM trong `docs/`. `Group-projects.pdf` và `docs/LEARNGUARD_OPS_PLAN.md` không có, nên không dùng làm nguồn trực tiếp. Chưa chạy config, test, code, benchmark hoặc restore trong lượt chỉnh tài liệu này.
