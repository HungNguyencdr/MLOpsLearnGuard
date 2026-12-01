# LEARNGUARD — KẾ HOẠCH VẬN HÀNH (OPS PLAN V2.0)

**Trạng thái:** đề xuất để nhóm duyệt, chưa phải báo cáo triển khai  
**Căn cứ hiện trạng:** kiểm tra lại repository tại commit `71de2da` trên `main` ngày 27/11/2026. Việc kiểm tra là đọc code, cấu hình và tài liệu; không chạy lại test, CI, Compose hoặc hệ thống thật.

**Cập nhật sau mốc kế hoạch:** `prepare` hiện tạo `drift_report.json` và block `drift_monitoring` trong manifest (xem [runbook](runbook.md#kiểm-tra-drift-sau-prepare)). Những dòng bên dưới ghi “chưa có drift report” phản ánh baseline `71de2da`, không phải trạng thái mã hiện tại. Xem [trạng thái hiện tại](progress.md) trước khi chọn việc còn phải làm.

> **Đọc tài liệu như thế nào?** Mọi thành viên đọc mục 1–8 để hiểu mục tiêu và công việc. Người phụ trách Ops dùng thêm [Phụ lục kỹ thuật](OPS_TECHNICAL_GUIDE.md) khi viết code, cấu hình, kiểm thử và xử lý sự cố. Hai tài liệu V2 này phải tự đủ thông tin cần thiết; file `docs/LEARNGUARD_OPS_PLAN.md` được nhắc trong bản nháp V2 cũ hiện không có trong checkout.

## Đọc nhanh trong 2 phút

| Câu hỏi | Câu trả lời |
|---|---|
| Mục tiêu là gì? | Chạy được LearnGuard, phát hiện bất thường, xử lý an toàn và khôi phục được khi gặp sự cố. |
| Bắt đầu từ đâu? | Thống nhất công việc với nhóm, chốt dữ liệu giám sát, sau đó dựng monitoring bằng dữ liệu giả. |
| Dùng công nghệ gì? | Giữ Compose, PostgreSQL, GitHub Actions; **đề xuất** thêm JSON logs, Prometheus và Python drift report sau khi nhóm duyệt. |
| Phải chờ model và LLM hoàn thành không? | Không. Phase A/B làm trước; Phase C/D tích hợp và kiểm thử với hệ thống thật. |
| Điều gì quan trọng nhất? | Không dùng dữ liệu sau cutoff; model và threshold phải được xác minh; cố vấn vẫn là người quyết định. |
| Khi nào coi là xong? | Có release chạy được, cảnh báo hoạt động, backup/rollback kiểm chứng và ba tình huống demo có bằng chứng. |


## 1. Ops là gì? Vì sao LearnGuard cần Ops?

LearnGuard hỗ trợ cố vấn học tập phát hiện sinh viên có nguy cơ không hoàn thành học phần. Hệ thống sử dụng OULAD, mô hình ML, giải thích SHAP, LLM tạo Advisor Brief và giao diện để cố vấn xem xét trước khi quyết định hỗ trợ.

Xây được model tốt chưa có nghĩa là sản phẩm hoạt động tốt. Ví dụ, nếu database bị lỗi, LLM không phản hồi hoặc model nhận nhầm dữ liệu sau tuần 4 thì hệ thống vẫn có thể thất bại dù điểm F1 trên tập kiểm thử rất cao.

**Ops (Operations)** là các công việc giúp hệ thống được triển khai, giám sát, duy trì và phục hồi một cách đáng tin cậy. Monitoring (giám sát) là một phần của Ops.

| Công việc | Hiểu đơn giản | Ví dụ LearnGuard |
|---|---|---|
| Deployment | Đưa hệ thống vào môi trường chạy được | Khởi động backend, frontend và PostgreSQL bằng Docker Compose |
| CI/CD | Tự động kiểm tra code và hỗ trợ phát hành | GitHub Actions chạy test khi có pull request; nhóm duyệt bản deploy |
| Logging | Ghi lại những gì đã xảy ra | LLM timeout, batch inference thất bại, mã truy vết |
| Monitoring | Theo dõi tình trạng và chỉ số | API lỗi bao nhiêu, bao nhiêu brief dùng fallback, phân phối điểm risk thay đổi không |
| Alerting | Cảnh báo khi có bất thường | Database mất kết nối trong thời gian quy định |
| Incident handling | Tìm nguyên nhân và xử lý sự cố | Tạm ngừng ghi dữ liệu khi DB không sẵn sàng |
| Rollback/Recovery | Quay về bản tốt hoặc khôi phục dịch vụ | Dùng model đã duyệt trước đó, khôi phục DB từ backup đã kiểm tra |
| Versioning | Ghi nhận phiên bản để truy vết và tái lập | Biết risk score dùng model, dữ liệu và threshold nào |

**Mục tiêu của Ops trong đồ án:** nhóm có thể chạy LearnGuard từ một bản release xác định, biết hệ thống có hoạt động đúng không, phát hiện lỗi, xử lý an toàn và chứng minh khả năng phục hồi trong demo. Ops không thay thế công việc huấn luyện ML, phát triển LLM hay xây giao diện.

## 2. LearnGuard đang ở đâu?

Bảng sau dựa trên code/config hiện có và báo cáo vận hành của nhóm. “Có code” không có nghĩa đã chạy thành công trong lượt kiểm tra này; không chạy test, CI hay Docker Compose.

| Thành phần | Bằng chứng code/config hiện tại | Việc cần làm liên quan Ops |
|---|---|---|
| Data Pipeline | Có `build_snapshots()` và `prepare()` trong `src/learnguard/data.py:253,346`; snapshot dùng ngày 0–27, nhưng manifest ghi `assessment_score_availability_verified: false` tại dòng 380 | Chứng minh tính khả dụng của điểm, kiểm dữ liệu và chặn batch sai |
| ML/SHAP | Có `src/learnguard/model_pipeline.joblib`, `ml_service.predict_rows()` và SHAP trong `src/learnguard/ml_service.py:146,197-225,300-373`; benchmark trong model card chưa tái chạy độc lập cho artifact phục vụ | Theo dõi batch/lỗi/drift; kiểm artifact và threshold manifest |
| Backend và DB | Có Flask `/live`, `/ready` (`src/learnguard/api.py:240-252`), SQLite/PostgreSQL, migrations `0001`–`0003`; Compose dùng PostgreSQL | Bổ sung telemetry, kiểm thử tích hợp, restore PostgreSQL |
| LLM Advisor | Có `generate_brief()`, `validate_candidate()` và rule fallback (`src/learnguard/advisor.py:156,204,223`) | Theo dõi lỗi/latency/fallback; xử lý nội dung streaming chưa validate |
| Next.js frontend/BFF | Có `src/web/package.json`, routes trong `src/web/src/app/` và proxy `src/web/src/app/api/v1/[...path]/route.ts` | Truyền mã truy vết; kiểm khả dụng Web và trạng thái lỗi thực |
| Human Review | Có review/case decision/audit (`src/learnguard/api.py:457-620`, `src/learnguard/db.py:386`) | Kiểm quyền, audit completeness và hàng chờ cố vấn |
| CI/Deployment | Có `compose.yaml`, hai Dockerfile và `.github/workflows/ci.yml` chạy Python/Web tests; chưa có release/deploy job | Thêm build/smoke/release gate, diễn tập rollback |
| Monitoring | API đã ghi JSON request log (`src/learnguard/api.py:148-169`) và có admin JSON `/api/v1/metrics` (`:709-741`); chưa có Prometheus/Grafana/drift/alert config | Thêm phép đo theo thời gian và cảnh báo sau khi duyệt thiết kế |

**Lưu ý kiến trúc:** frontend hiện tại là Next.js + BFF; backend là Flask và Compose sử dụng PostgreSQL. Không đổi framework trong kế hoạch Ops. Nếu code thay đổi sau commit trên, kiểm tra lại trước khi viết code.

### 2.1. Các vấn đề phải giải quyết trước khi release hợp lệ

| Vấn đề do audit báo cáo | Vì sao quan trọng? | Ai xử lý? |
|---|---|---|
| `assess_avg_score` chưa chứng minh điểm đã có trước ngày 27 | Nộp bài trước ngày 27 không đồng nghĩa điểm đã được công bố. Có nguy cơ temporal leakage. | Data/ML: chứng minh tính khả dụng hoặc bỏ feature, train và đánh giá lại. Ops: chặn release khi chưa đạt. |
| Artifact/model threshold chưa thống nhất (`0.4004` runtime, `0.411109` benchmark) | Không biết chắc model đang chạy tương ứng kết quả đánh giá nào. Hai giá trị khác nhau chưa tự chứng minh có lỗi. | ML: xác minh, phê duyệt cặp artifact–threshold–schema. Ops: kiểm manifest. |
| Streaming validation có thể diễn ra sau khi nội dung đã gửi | Nội dung chưa kiểm chứng có thể xuất hiện trên UI. | LLM/Backend: xác minh luồng nhạy cảm, buffer và validate trước hiển thị hoặc tắt streaming ở luồng đó. |
| UI báo “Đã gửi email” nhưng chưa thấy thao tác gửi thật | Demo có thể khiến người xem hiểu nhầm hành động đã xảy ra. | Web/Backend: xác minh; ghi rõ mô phỏng nếu chưa gửi thật. |

Các vấn đề này là phát hiện từ audit, không phải lỗi đã được tái hiện trong lần viết v2. Ops được phép làm việc song song bằng dữ liệu giả lập; không được dùng điều đó để tuyên bố model đã đủ điều kiện release. Nếu blocker chưa giải quyết, chỉ trình diễn prototype có giới hạn được công bố, không đánh dấu normal case với model hợp lệ là PASS.

## 3. Phạm vi công việc: làm vừa đủ, không ôm tất cả

### P0 — Bắt buộc cho bản demo đồ án hoàn chỉnh (MVP)

- Chạy được hệ thống bằng Compose từ commit/image đã xác định; có CI và kiểm thử smoke (kiểm tra nhanh chức năng chính).
- Có logging thống nhất, version dữ liệu/model/prompt/config và mã truy vết.
- Có monitoring tối thiểu cho Next.js, Backend, DB, Data Pipeline, ML, LLM và human review; có một báo cáo drift theo batch và một cảnh báo tự động có thể diễn tập. Web cần smoke/probe lặp lại được, không suy ra Web khỏe từ API metrics.
- Có kiểm tra cutoff, schema, artifact và quyền cố vấn; không publish prediction sai hoặc tự can thiệp sinh viên.
- Có phương án fallback rõ trạng thái, backup/restore PostgreSQL trên môi trường cô lập, rollback bản release đã kiểm tra.
- Demo đủ 3 tình huống: normal, AI failure/uncertainty, production incident; lưu bằng chứng kiểm thử.

### P1 — Nâng chất lượng sau khi P0 ổn định

Dashboard Grafana đẹp hơn; cảnh báo gửi đến kênh thông báo; nhiều feature/slice drift; báo cáo model quality khi có ground truth; fairness monitoring mở rộng; theo dõi CPU/RAM, ngân sách và hàng chờ chi tiết; tự động hóa backup theo lịch. Các yêu cầu đo model quality, fairness, chi phí LLM của đề bài vẫn do các nhóm liên quan thực hiện/báo cáo, không bị loại bỏ vì dashboard mở rộng là P1. Chi phí LLM cơ bản cần ghi ở P0 nếu có usage; nếu không có phải báo `UNKNOWN`.

### P2 — Không cần trong phạm vi hiện tại

Kubernetes, Kafka, microservices mới, MLflow registry riêng, OpenTelemetry phân tán, auto-retraining, auto-deployment production. Chỉ xem xét nếu có nhu cầu thực tế và người bảo trì. Drift không tự kích hoạt retraining hay thay threshold.

### Demo khác pilot thật

| Demo đồ án (mục tiêu hiện tại) | Pilot có cố vấn/sinh viên thật (ngoài phạm vi cam kết) |
|---|---|
| Compose trên máy/host kiểm soát, OULAD hoặc synthetic fixture, provider giả lập hoặc được duyệt. | Cần phê duyệt dữ liệu, identity/RBAC, TLS, chính sách provider và retention, năng lực vận hành. |
| Diễn tập sự cố, backup/restore, rollback và đo SLO trong cửa sổ demo. | Cần kiểm chứng liên tục, bảo vệ dữ liệu, lịch backup, người trực và mục tiêu phục hồi được phê duyệt. |

Cả hai vẫn phải tuân thủ nguyên tắc không dùng dữ liệu tương lai, không tạo thông tin sinh viên thiếu căn cứ, không tự can thiệp và bảo vệ dữ liệu/log. Đồ án không bắt buộc tích hợp LMS thật hay chứng minh giảm tỷ lệ bỏ học thực tế.

## 4. Kiến trúc Ops và công nghệ đề xuất

```mermaid
flowchart TD
    DATA[OULAD và Data Pipeline] --> ML[ML batch inference và SHAP]
    ML --> DB[(PostgreSQL)]
    UI[Next.js và BFF] <--> API[Flask API và Orchestrator]
    API <--> DB
    API --> LLM[LLM Advisor / Validator / Fallback]
    UI --> REVIEW[Co van xem xet]
    REVIEW --> API
    DATA -. Batch report .-> DB
    ML -. Batch report .-> DB
    API -. Structured logs .-> LOG[Docker logs]
    LLM -. Structured logs .-> LOG
    DATA -. Structured logs .-> LOG
    ML -. Structured logs .-> LOG
    DB -. Aggregate batch va review .-> API
    API -. Proposed protected metrics .-> PROM[Prometheus de xuat]
    PROM --> ALERT[Alert rules va man hinh Prometheus]
    ALERT --> OPS[Ops / Runbook / Recovery]
    UI -. Web availability probe .-> OPS
    CI[GitHub Actions] --> RELEASE[Manual release gate]
    RELEASE --> API
```

Sơ đồ là thiết kế v2, không phải hạ tầng đã được triển khai. Luồng batch và web hiện có theo audit; telemetry mới, endpoint internal, Prometheus và release gates là phần cần bổ sung.

| Công nghệ | Dùng để làm gì? | Quyết định v2 đề xuất |
|---|---|---|
| Docker Compose | Chạy các service cùng nhau | Giữ lại |
| PostgreSQL | Lưu nghiệp vụ, audit và báo cáo batch | Giữ lại; SQLite chỉ cho local dev/test phù hợp |
| GitHub Actions | Chạy test, build và kiểm tra release | Mở rộng CI hiện có, deploy thủ công có duyệt |
| Python `logging` | Ghi log JSON có cấu trúc | Dùng chung giữa các module |
| Prometheus + `prometheus_client` | Thu thập metrics theo thời gian, phát hiện backend mất kết nối và đánh giá alert rule | **Đề xuất dùng cho P0** (một service độc lập, không cần tự xây hệ thống cảnh báo) |
| Python/pandas | So sánh dữ liệu theo batch để phát hiện drift | Dùng, không cần Evidently ở MVP |
| Grafana | Dashboard trực quan | P1; P0 dùng giao diện Prometheus + báo cáo batch |
| Manifest JSON + SHA-256 | Ghi phiên bản và kiểm tra artifact | Dùng thay model registry riêng ở MVP |

**Vì sao đề xuất Prometheus?** Repo hiện chưa có time-series store hay alert rules. V2 chọn Prometheus cho một cảnh báo demo có trạng thái firing/clear thay vì tự xây storage và evaluator. Đây là **lựa chọn chưa được triển khai hoặc duyệt**, thêm dependency `prometheus_client`, một service/volume và một endpoint. Nếu nhóm muốn MVP tối giản hơn, probe + Python evaluator có thể thay thế nhưng phải đáp ứng cùng acceptance criteria. Prometheus dự kiến scrape mỗi 15 giây; admin JSON `/api/v1/metrics` hiện có không phải endpoint Prometheus. Batch report phải được lưu bền vững, không dựa vào counter của CLI ngắn hạn. Chi tiết ở phụ lục.

Việc thêm Prometheus cần nhóm duyệt. Do `compose.yaml:70-71` đang publish backend trên host loopback, `/metrics` mới phải có listener riêng không publish hoặc xác thực riêng; xem phụ lục. Không mở metrics ra internet; không cần Grafana hoặc Alertmanager để chứng minh rule tự động chuyển trạng thái firing/clear trong demo.

## 5. Monitoring: theo dõi gì và làm gì khi lỗi?

Người mới nên nhớ ba câu hỏi: **Chỉ số nói lên điều gì? Khi nào bất thường? Ai làm gì khi bất thường?** Không cần bắt đầu với hàng chục biểu đồ.

| Thành phần | Chỉ số P0 | Khi bất thường / người xử lý |
|---|---|---|
| Next.js Web | HTTP availability và luồng BFF đọc cohort bằng smoke/probe theo lịch demo | Web/Ops kiểm web process, BFF→API và auth; không kết luận Web khỏe chỉ từ backend scrape |
| Backend + DB | Scrape up, DB readiness, request count, error rate, p95 latency | Ops/Backend kiểm logs, service, kết nối; ngừng write nếu không thể ghi an toàn |
| Data Pipeline | Trạng thái batch, missing rate, schema/duplicate/cutoff violation | Data kiểm nguồn; chặn batch vi phạm contract |
| ML + SHAP | Prediction failure/abstention, risk score distribution, at-risk rate, lỗi SHAP, feature/prediction drift | ML kiểm schema, artifact, cohort và threshold; không tự retrain |
| LLM Advisor | Latency, provider error, validation failure, fallback rate, token/cost nếu có | LLM kiểm lỗi, chuyển rule fallback có nhãn; không hiển thị claim chưa kiểm chứng |
| Human Review | Pending reviews, approve/edit/reject, audit completeness, oversight violations | Backend/Advisor kiểm hàng chờ và quyền; chặn hành động không có phê duyệt |

### 5.1. ML monitoring khác monitoring web thông thường thế nào?

LearnGuard dự báo vào cuối tuần 4 (ngày 0–27), nhưng kết quả học phần có sau đó. Risk score không phải ground truth.

| Biết ngay sau batch dự báo | Chỉ biết khi có nhãn kết quả hợp lệ |
|---|---|
| Dữ liệu có thiếu/sai không; model có chạy không; risk score và tỷ lệ at-risk thay đổi thế nào; data/prediction drift; số case chờ cố vấn | Precision, Recall, F1, PR-AUC, FPR/FNR, Precision@K/Recall@K và khoảng cách hiệu năng giữa các nhóm |

OULAD là dữ liệu lịch sử có thể dùng để mô phỏng thời điểm nhãn xuất hiện. Nếu replay kết quả cuối kỳ, ghi rõ `HISTORICAL_REPLAY` hoặc offline evaluation; không gọi đó là hiệu năng production thật. Ground truth chỉ vào luồng evaluation riêng, không vào inference. Advisor approve/reject không chứng minh model hay LLM đúng.

### 5.2. SLO và cảnh báo đơn giản

SLI là chỉ số đo được (ví dụ % request đọc thành công). SLO là mục tiêu cho chỉ số đó (ví dụ ≥98%). Ngưỡng dưới đây là **PROVISIONAL — đề xuất để đo và hiệu chỉnh**, ngoại trừ ràng buộc HARD. Chưa có số đo mới xác nhận đạt SLO.

| Tín hiệu | Ngưỡng khởi đầu / hành động |
|---|---|
| Backend scrape/DB readiness | Alert rule `for: 30s` **PROVISIONAL**; thời gian phát hiện thực còn phụ thuộc scrape/evaluation interval. Phục hồi khi probe ổn định và smoke pass |
| Next.js Web | P0 smoke/probe HTTP và BFF lặp lại được trong demo; lỗi Web phải có diagnosis riêng, kể cả khi backend `up=1` |
| Read API | Thành công ≥98%, p95 dưới 1 giây, chỉ đánh giá khi đủ 100 request/giờ |
| LLM fallback | Trên 20% khi đủ 20 lần tạo brief/giờ → điều tra; fallback vẫn là trạng thái suy giảm |
| Drift | PSI >0,2 với đủ mẫu và reference tương thích → điều tra, không tự kết luận model hỏng |
| Cutoff/target, artifact mismatch | HARD: phát hiện vi phạm → chặn run/release |
| Human oversight và audit | HARD: 0 intervention không được duyệt; 100% hành động thuộc phạm vi audit có bản ghi |

Khi thiếu dữ liệu hoặc monitoring lỗi, hiển thị `UNKNOWN`/`INSUFFICIENT_SAMPLE`, không biến thành 0% lỗi hoặc màu xanh. Ngưỡng demo ngắn phục vụ diễn tập, không phải cam kết uptime của pilot thật.

## 6. Phân công: mỗi người cần bàn giao gì?

Tên người thực tế do nhóm điền. Mỗi PR có một người thực hiện và người review; Ops không tự sửa model/prompt/UI của người khác mà chưa thống nhất.

| Vai trò | Việc trực tiếp phụ trách | Bàn giao cho Ops | Điều kiện nghiệm thu |
|---|---|---|---|
| Ops | Compose, CI/release, telemetry contract, Prometheus, alert rules, backup/rollback, tổng hợp demo | Config, scripts, dashboard/report, runbook | Người khác chạy lại được theo README, cảnh báo và phục hồi có bằng chứng |
| Data/ML | Cutoff, score availability, model/threshold approval, SHAP, reference drift | Dataset/model/schema manifest, batch counts/status, reference snapshot, test report | Không có leakage; artifact/version xác minh; batch invalid bị chặn |
| Backend/DB | API instrumentation, DB aggregate, error states, transaction audit, quyền | `/metrics` internal, request ID, batch/review queries, smoke API | Metrics đúng, DB unavailable không báo thành công, audit đầy đủ |
| LLM | Provider, validator, fallback, luồng streaming an toàn, rubric | Latency, lỗi, usage nếu có, validation/fallback reason, prompt version | Mock timeout chuyển fallback; claim chưa validate không xuất hiện trong luồng nhạy cảm |
| Web | Next.js/BFF, trạng thái UI và review flow | Forward request ID, màn hình lỗi/uncertainty/fallback, thông tin demo email | Không báo đã thực hiện hành động giả; người dùng nhận biết giới hạn |
| Nhóm/Advisor đại diện | Duyệt scope, threshold workload, rubric, dữ liệu/provider và release | Quyết định được ghi lại, sign-off | Ba tình huống demo được review; không còn blocker P0 chưa xử lý |

Telemetry contract là thỏa thuận nhỏ: mỗi module cần phát event bắt đầu/kết thúc/lỗi, thời gian chạy, status/error code, request ID hoặc run ID, version liên quan và số liệu tổng hợp. Ops chuẩn bị mẫu ngay; module owner gắn event vào code thật. Không log hồ sơ, prompt, API key hoặc nội dung nhạy cảm.

## 7. Roadmap triển khai từng bước

**Ưu tiên:** P0 phải xong trước P1. Bước có thể làm với mock không cần đợi toàn bộ thành phần. Các ID dưới đây thay thế roadmap gốc, không phải tiến độ đã hoàn thành.

| ID | Việc làm / owner chính | Cần gì trước? | Xong khi nào? |
|---|---|---|---|
| A1 | Chốt scope, stack, owner, telemetry/metric dictionary — Ops | Không; nhóm duyệt | Có contract và danh sách nhiệm vụ |
| A2 | Chốt release gate, manifest và ticket blocker — Ops + ML/LLM/Backend | A1; có thể mở ticket ngay | Người xử lý và điều kiện pass rõ ràng |
| B1 | Dựng Prometheus với mock metrics, alert rule và logging — Ops | A1 | Mock metric có lịch sử, alert firing/clear |
| B2 | Thêm CI image build và Compose smoke trên DB test — Ops | A2, CI hiện có | Chạy lại được, không cần API key thật |
| C1 | Xử lý cutoff/artifact/threshold và tích hợp batch report — Data/ML + Ops | A2; policy và artifact hợp lệ | Test chặn leakage, manifest và batch report pass |
| C2 | Gắn API/DB readiness, logs, review/audit metrics — Backend/DB + Ops | B1, schema thật | Scrape có số đo, quyền và audit test pass |
| C3 | Gắn LLM/fallback metrics, BFF/UI error states — LLM/Web + Ops | A1, B1; contract thực | Mock timeout/invalid output và review flow pass |
| C4 | Tích hợp drift report cơ bản — Data/ML + Ops | C1, reference hợp lệ | Có so sánh baseline/current; Cỡ mẫu N nhỏ báo không đủ mẫu |
| C5 | Backup/restore PostgreSQL, release manifest và rollback — Ops + DB | B2, DB test | Restore DB cô lập, kiểm dữ liệu/schema/smoke |
| D1 | Chạy E2E, đo SLO, diễn tập alert, rollback và 3 demo — cả nhóm | C1–C5, B2; P0 blockers đóng | Evidence bundle và sign-off |
| P1-1 | Delayed-label/fairness report mở rộng — ML | C1, nhãn hợp lệ hoặc replay | Báo cáo có phạm vi, N và phiên bản |
| P1-2 | Grafana, gửi thông báo và mở rộng metrics — Ops | D1 hoặc không ảnh hưởng P0 | Có nhu cầu/owner rõ ràng |

```mermaid
flowchart TD
    A1[Chot contract] --> A2[Gate va manifest]
    A1 --> B1[Monitoring mock]
    A2 --> B2[CI va smoke]
    A2 --> C1[Data/ML gate va batch]
    B1 --> C2[API/DB/audit metrics]
    B1 --> C3[LLM/Web integration]
    C1 --> C4[Drift report]
    B2 --> C5[Backup/rollback]
    C1 --> D1[Operational validation va final demo]
    C2 --> D1
    C3 --> D1
    C4 --> D1
    C5 --> D1
    B2 --> D1
    C1 -. Nhan den sau .-> P1[Delayed-label report P1]
```

Đường phụ thuộc quan trọng: xác minh cutoff/model → C1 → C4 → D1. Đây là chuỗi rủi ro chính, không phải critical path đã tính lịch chính thức. Ground truth cuối kỳ và Grafana không chặn D1. SLO nào thiếu mẫu thì ghi chưa đủ bằng chứng; riêng alert diễn tập P0 phải thực sự hoạt động.

### 7.1. Thời gian dự kiến cho phạm vi tinh gọn

| Giai đoạn | Giờ công Ops ước tính | Có thể bắt đầu khi nào? |
|---|---:|---|
| A — Chuẩn bị | 5–7 | Ngay |
| B — Hạ tầng và mock | 9–14 | Sau khi chốt contract |
| C — Tích hợp thật và backup | 13–21 | Khi module liên quan có interface ổn định |
| D — Kiểm thử, diễn tập, tài liệu | 7–13 | Khi P0 tích hợp đủ |
| **Tổng** | **34–55** | Không tính thời gian chờ hoặc sửa lỗi module khác |

Đây là **ước lượng sơ bộ cho phần việc do một Ops engineer trực tiếp làm**, không phải tổng effort của cả nhóm; chưa có breakdown giờ cho từng task và chưa tính thời gian chờ, sửa lỗi module, model retraining, tích hợp Backend/Web/LLM hoặc thiết lập host. Vì V2 thêm Prometheus, drift, restore và rehearsal, nhóm cần ước lượng bổ sung theo owner ở A1 và cập nhật sau Phase B. Nếu Ops cũng phải viết instrumentation/DB migration của module khác thì 34–55 giờ có thể không đủ.

### 7.2. Việc có thể bắt đầu hôm nay

- [ ] Cả nhóm duyệt stack, scope P0/P1/P2 và phân owner.
- [ ] Mở ticket về cutoff, model/threshold, streaming validation và email UI; không chờ Ops code xong.
- [ ] Chốt telemetry contract, metric definitions, release checklist.
- [ ] Dựng monitoring mock trong branch riêng và thử alert firing/clear.
- [ ] Kiểm tra CI hiện có; chuẩn bị smoke bằng synthetic fixture và provider giả.

## 8. Nghiệm thu: thế nào là làm xong Ops?

### 8.1. Ba tình huống bắt buộc trong final demo

| Tình huống | Cách làm | Bằng chứng cần có |
|---|---|---|
| Normal case | Dữ liệu hợp lệ → batch prediction/SHAP → brief → cố vấn review → audit | Version, log, metrics/report, audit và trạng thái đúng; model đã qua gate |
| AI failure/uncertainty | Chèn feature không hợp lệ hoặc mock LLM timeout/invalid brief | Input bị chặn hoặc abstain; fallback có nhãn; không claim giả, không auto intervention |
| Production incident | Dừng PostgreSQL trên Compose demo cô lập → alert → điều tra log → restart DB → smoke | Alert firing/clear, nguyên nhân, hành động, thời gian phục hồi, DB/audit còn nguyên |

Không dừng DB dùng chung, không xóa volume, không sử dụng thông tin sinh viên thật trong fault injection. Nếu thao tác DB không an toàn, chọn mock provider outage với alert rule đã kiểm tra; phân biệt với demo uncertainty bằng việc thể hiện trọn vòng detection–diagnosis–recovery.

### 8.2. Checklist cuối cùng

- [ ] Có release tag/image và hướng dẫn người khác khởi động từ môi trường sạch.
- [ ] CI và smoke pass; test có bằng chứng chặn future/target leakage và artifact mismatch.
- [ ] Prediction và brief truy vết được dữ liệu/model/threshold/prompt/config tương ứng.
- [ ] Metrics có mẫu số, cửa sổ thời gian, trạng thái thiếu dữ liệu; alert P0 được kích hoạt và tự clear khi điều kiện hết.
- [ ] Có batch data/prediction drift report cơ bản; không tự retrain; không dùng nhãn tương lai trong inference.
- [ ] LLM fallback, human review và audit invariant hoạt động an toàn; UI hiển thị trạng thái thật.
- [ ] Backup được restore vào DB cô lập, kiểm revision/counts/audit/smoke; rollback release được diễn tập.
- [ ] Ba tình huống demo có log/report/ảnh hoặc biên bản thực tế; số liệu mock ghi rõ synthetic, không nhận là production.
- [ ] Không còn blocker P0 chưa được giải quyết cho release hoàn chỉnh; những mục pilot/P1 chưa làm được ghi rõ.

## Glossary — thuật ngữ cần biết

| Từ | Nghĩa dễ hiểu |
|---|---|
| Batch inference | Chạy dự báo cho nhiều hồ sơ cùng lúc, thay vì mỗi lần người dùng mở trang |
| Telemetry / Observability | Dữ liệu giám sát / khả năng dùng dữ liệu đó để hiểu hệ thống đang xảy ra gì |
| Metric / Log / Audit | Chỉ số tổng hợp / nhật ký kỹ thuật / bằng chứng hành động nghiệp vụ |
| SLI / SLO | Chỉ số vận hành đo được / mục tiêu của chỉ số đó |
| Drift / PSI | Thay đổi phân phối dữ liệu / một chỉ số giúp đo mức thay đổi |
| Ground truth | Nhãn kết quả đã biết để đánh giá model, không phải confidence hay feedback |
| Cutoff / Leakage | Mốc dữ liệu được phép dùng / thông tin chưa khả dụng lọt vào input |
| Abstain / Fallback | Từ chối dự báo khi thiếu căn cứ / chuyển sang cách xử lý dự phòng an toàn |
| Manifest / SHA-256 | Hồ sơ phiên bản / dấu vân tay kiểm tra nội dung file |
| Correlation ID | Mã liên kết log của cùng request hoặc batch |
| BFF | Backend for Frontend: lớp phía Next.js gọi backend thay cho trình duyệt |
| Fail closed | Không tiếp tục hành động nếu không chứng minh được điều kiện an toàn |
| Incident / Runbook | Sự cố / hướng dẫn xử lý sự cố từng bước |
| Rollback / Restore | Quay về bản release đã duyệt / phục hồi dữ liệu từ backup |
| RPO / RTO | Mức mất dữ liệu tối đa tính theo thời gian / thời gian mục tiêu khôi phục |

## Nguồn và giới hạn

- Code và cấu hình hiện tại: `src/learnguard/{data,ml_service,advisor,api,db}.py`, `src/web/`, `compose.yaml`, `.github/workflows/ci.yml` và migrations. Bằng chứng chính được ghi ngay trong bảng mục 2; hướng dẫn kỹ thuật và incident scenarios nằm trong phụ lục V2.
- `docs/reference/CHỦ ĐỀ 4.docx`: day 0–27, cohort còn đăng ký, nhãn cuối kỳ, FR-02/08/09 và safety controls.
- `docs/reference/LEARNGUARD_IMPLEMENTATION_PLAN.md` và `docs/operations/runbook.md`: kế hoạch lịch sử và quy trình local; dùng để đối chiếu, không coi là bằng chứng triển khai production.
- `Group-projects.pdf` và `docs/LEARNGUARD_OPS_PLAN.md` **không có trong checkout hiện tại**. Không dẫn mục, số liệu hoặc yêu cầu từ hai file này như nguồn trực tiếp cho V2; nếu nhóm cung cấp lại thì rà soát riêng.

Đã kiểm tra lại đường dẫn/code/config nêu ở mục 2 trên checkout hiện tại; **chưa** chạy test, CI, Compose, model, provider, restore hoặc đo vận hành trong lượt này. Mọi lựa chọn mới trong V2 cần nhóm duyệt trước khi triển khai; tham chiếu kỹ thuật và hướng dẫn test ở [OPS_TECHNICAL_GUIDE.md](OPS_TECHNICAL_GUIDE.md).
