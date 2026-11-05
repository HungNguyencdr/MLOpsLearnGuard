# Runbook backend LearnGuard

## Phạm vi và môi trường hỗ trợ

Tài liệu này mô tả pilot kín, một máy, Docker Compose, SQLite và dữ liệu OULAD được phép dùng theo quyết định của nhóm. Repository chưa chốt hạ tầng triển khai chính thức. Compose hiện chỉ bind UI/API vào `127.0.0.1`; không mở port ra mạng hoặc đặt sau proxy công khai. Backend hiện dùng Flask development server và hai bearer token dùng chung; đây không phải cấu hình production nhiều người dùng. Nếu môi trường đích yêu cầu PostgreSQL, OIDC/định danh cố vấn cá nhân, nhiều replica hoặc phục vụ internet thì đó là điều kiện chặn triển khai cho đến khi có adapter/migration, identity, WSGI/proxy, secrets và diễn tập tương ứng.

## Cấu hình và secrets

1. Sao chép `.env.example` thành `.env`. Tạo hai token độc lập bằng `python -c "import secrets; print(secrets.token_urlsafe(48))"`; điền `LEARNGUARD_ADMIN_TOKEN` và `LEARNGUARD_ADVISOR_TOKEN`. Mỗi token cần ít nhất 32 ký tự, không giống nhau. Không commit, in vào log, đặt trong URL hoặc gửi xuống browser. Chỉ cấp admin cho người vận hành; advisor token được dùng bởi Next.js server-side.
2. Nếu chạy Next.js ngoài Compose, đặt `LEARNGUARD_API_TOKEN` trong `src/web/.env.local` bằng advisor token. Không dùng biến `NEXT_PUBLIC_`.
3. Giữ `LEARNGUARD_LLM_PROVIDER=none`, API key/model trống và ba cờ approval false/trống. Chỉ bật sau khi có phê duyệt provider, guidelines đúng phiên bản và quyền chia sẻ context; Compose chuyển tiếp các cờ approval nhưng không tự phê duyệt.
4. Hạn chế quyền đọc `.env`, DB, backup và thư mục `data/`; dùng mã hóa volume/backup theo chính sách cơ sở. Không lưu secrets trong image. Thay token bằng cách dừng dịch vụ, cập nhật secret ở nơi lưu an toàn và khởi động lại; credential hiện dùng chung nên rotation sẽ làm người đang dùng credential cũ phải đăng nhập lại.

## Khởi tạo, nhập batch và deploy

### Pilot bằng Docker Compose

1. Cài Docker Engine/Compose plugin trên một host được kiểm soát. Clone đúng release/tag, kiểm tra checksum model theo manifest và chuẩn bị CSV nguồn được phép sử dụng. Model đang có rủi ro temporal leakage từ `assess_avg_score`; kết quả chỉ được trình bày theo giới hạn đã ghi trong model card/runbook, không dùng làm quyết định tự động.
2. Điền `.env`, rồi kiểm tra cấu hình đã resolve và thiếu token sẽ bị từ chối: `docker compose config`. Không chia sẻ output nếu đã nhập giá trị secrets (Compose thường thay biến trong output).
3. Build và khởi chạy: `docker compose up -d --build`. Backend gọi `init_db` lúc tạo app; migration SQLite chạy tự động, idempotent và thêm cột theo cách giữ dữ liệu. Compose healthcheck gọi `/health`; UI chỉ khởi động sau khi backend healthy. Xem trạng thái bằng `docker compose ps` và log metadata bằng `docker compose logs --since=10m backend web` (không bật debug/trace chứa request body).
4. Đưa đúng sáu CSV `studentInfo`, `studentRegistration`, `studentVle`, `vle`, `studentAssessment`, `assessments` vào `data/raw`; giữ nguồn ngoài Git. Chạy pipeline trong backend: `docker compose exec backend python -m learnguard.cli prepare`, sau đó `docker compose exec backend python -m learnguard.cli batch-predict --model lgb`. `prepare` tạo snapshot 33 feature/checksum/missingness; batch kiểm tra artifact trước ghi, ghi prediction, evidence và dataset checksum trong transaction. Lặp cùng model/dataset là idempotent; không dùng lại idempotency key cho dataset/model khác.
5. Chạy smoke sau mỗi deploy/import, dùng cohort có thực trong DB: `LEARNGUARD_API_URL=http://127.0.0.1:5000 LEARNGUARD_ADVISOR_TOKEN='<advisor-token>' python scripts/smoke_test.py --cohort 'CCC|2014J'`. Thay cohort theo response `/api/v1/cohorts`. Script kiểm tra health, auth và có prediction trong cohort; nó không tạo/sửa dữ liệu. Xác minh thêm UI mở được tại `http://127.0.0.1:3000`, prediction detail/evidence hiển thị, brief fallback có nhãn, review/decision chỉ ghi sau khi cố vấn chủ động thực hiện, và audit/metrics chỉ admin đọc được.

### Local không dùng container

Cài project theo README, tạo `.env`, chạy `python -m learnguard.cli init-db`, `prepare`, `batch-predict`, rồi `python -m learnguard.cli serve`. Lệnh `serve` sử dụng Flask development server; chỉ dùng cho local/pilot kín, không đại diện cho cấu hình production.

## Health, logs, metrics và SLO pilot

`GET /health` là liveness/readiness tối thiểu: 200 khi DB/schema truy vấn được, 503 khi DB lỗi. Nó không khẳng định đã import dữ liệu, artifact còn nguyên hay có cohort mục tiêu. Smoke test sau import kiểm tra cohort riêng. Log request chỉ nên giữ request ID, route template, method, status, role và latency; không ghi token, headers xác thực, student key, request body, evidence, nội dung brief hoặc provider response. Lỗi DB hiện có thể log stack trace; quyền truy cập log phải giới hạn, và cần rà soát không để exception message chứa SQL/data trước khi vận hành rộng.

Admin xem `GET /api/v1/metrics`: tổng predictions theo trạng thái, briefs/reviews, fallback rate và p50/p95 latency. Đây là số tổng tích lũy hiện tại, không phải time series/alert; lấy snapshot định kỳ và so sánh theo ca/ngày. Không xuất dữ liệu hàng cá nhân để tính dashboard vận hành.

SLO khởi điểm đề xuất cho pilot nhỏ (cần product/ops phê duyệt):

- Uptime trong giờ pilot ít nhất 99% mỗi tuần, loại trừ cửa sổ bảo trì đã thông báo; DB/health 503 phải được xử lý ngay.
- API đọc cohort/prediction p95 dưới 1 giây với kích thước cohort pilot đã chốt; batch hoàn tất trong cửa sổ import đã thống nhất và không tạo duplicate khi retry.
- Brief fallback rule-based dưới 2 giây p95. Khi provider được phê duyệt/bật: timeout 15 giây; theo dõi fallback rate theo status. Provider đang tắt thì fallback 100% là hành vi mong đợi, không phải sự cố.
- Sau khi provider bật, đề xuất cảnh báo khi fallback do lỗi provider vượt 5% trong rolling 7 ngày hoặc timeout/error tăng đột biến; ngưỡng chỉ có ý nghĩa khi đủ lượt đánh giá. Không đánh giá chất lượng dự báo chỉ từ uptime/latency; workload cố vấn, recall, threshold, fairness và temporal leakage còn cần phê duyệt/đánh giá riêng.
- Mục tiêu khôi phục gợi ý: RPO 24 giờ và RTO 4 giờ cho pilot một host. Cần người phụ trách dữ liệu xác nhận retention backup, mã hóa, vị trí bản sao off-host và thời hạn xóa; hiện repo chưa cấu hình lịch/retention tự động.

## Backup và restore SQLite

Backup nhất quán bằng SQLite online backup API, không copy nóng file `.db`:

```bash
docker compose exec backend python scripts/backup_db.py --output /state/learnguard-$(date -u +%Y%m%dT%H%M%SZ).db
```

Với host local: `python scripts/backup_db.py --db "$LEARNGUARD_DB" --output /secure/backups/learnguard-<UTC>.db`. Script từ chối ghi đè, kiểm tra `PRAGMA integrity_check` và bảng cốt lõi, đặt quyền file 0600 rồi mới công bố file. Backup trong named volume vẫn nằm cùng host; ngay sau đó sao chép/mã hóa sang nơi dự phòng được phê duyệt, hạn chế quyền truy cập và ghi lại thời điểm, release/model/schema version cùng checksum (không kèm student data vào log).

Ít nhất mỗi lần release và theo lịch retention được phê duyệt, diễn tập restore trên bản sao/staging:

1. Dừng writer: `docker compose stop web backend`. Xác nhận backup đọc được và integrity check đạt.
2. Restore bằng script; script tạo safety copy của DB hiện tại, dựng DB mới tạm, kiểm integrity/schema rồi thay thế nguyên tử. Trong Compose: `docker compose run --rm --no-deps backend python scripts/restore_db.py --from-backup /state/learnguard-<UTC>.db`. Host local: `python scripts/restore_db.py --db "$LEARNGUARD_DB" --from-backup /secure/backups/learnguard-<UTC>.db`.
3. `docker compose up -d`, chờ backend healthy, chạy smoke test trên cohort, kiểm tra schema migration version, số run/prediction/audit tổng hợp so với biên bản backup, rồi xác minh admin audit endpoint. Không ghi danh sách student IDs vào biên bản.
4. Nếu restore thất bại, dừng service, giữ nguyên file backup và safety copy `.pre-restore-*`, điều tra nguyên nhân; không xóa bản tốt. Sau khi khôi phục, ghi thời điểm/RPO thực tế và thông báo người chịu trách nhiệm dữ liệu.

Backup/restore phải được kiểm tra trong staging trước khi dựa vào nó cho production. SQLite cần một writer/host; không mount DB qua filesystem mạng hoặc scale nhiều backend replica.

## Rollback release, model, config và schema

- **Release/config:** ghi lại image tag/commit và checksum cấu hình không bí mật trước deploy. Nếu health/smoke không đạt, dừng dịch vụ, quay lại image tag trước và khôi phục `.env`/secret version trước. Không rollback bằng cách in secrets vào terminal/log.
- **Model:** batch prediction đã import là dữ liệu bất biến theo run/model. Không ghi đè artifact trong cùng version. Chọn lại artifact+manifest khớp checksum, dùng version mới; rollback inference bằng cách deploy artifact/version trước rồi batch lại với idempotency key mới phù hợp. Không xóa prediction/audit cũ để “hoàn tác”.
- **Schema:** migration hiện tự chạy khi app khởi động; schema thay đổi phải theo hướng additive và có backup trước release. Không có migration downgrade tự động. Nếu schema mới đã ghi dữ liệu, khôi phục DB từ backup trước migration và dùng image cũ; nếu không thể chấp nhận mất các ghi nhận sau backup thì cần migration forward-fix được duyệt thay vì restore. Tập staging cần kiểm tra cả nâng cấp và rollback.
- **Provider:** đặt provider về `none`, xóa approval/key khỏi runtime secrets và restart. Brief fallback mới sẽ vẫn ghi rõ lý do; brief đã lưu không tự bị sửa.

## Xử lý sự cố

- **Backend unhealthy/503:** kiểm tra `docker compose ps`, disk còn trống và logs theo request ID; dừng batch/writer nếu nghi DB lỗi. Không xóa DB/WAL thủ công. Sao lưu nếu DB còn đọc được, phục hồi theo quy trình trên.
- **Batch thất bại:** giữ input, manifest và artifact; xác nhận checksum/schema/cohort/missingness; chỉ retry sau khi sửa nguyên nhân. Cùng dataset/model có thể retry idempotently; khác dataset/model cần key khác.
- **Brief fallback tăng:** xem metrics/status, provider setting/approval version, credential expiry, timeout/network. Provider tắt mặc định nên fallback 100% là dự kiến. Fallback không làm hỏng prediction và phải được cố vấn nhận biết.
- **Disk/backup:** kiểm tra dung lượng state/data và bản backup off-host; backup lỗi hoặc integrity fail thì không thay bản backup tốt. Diễn tập restore thay vì chỉ xác nhận file tồn tại.
- **Model/policy:** model hiện có rủi ro temporal leakage vì OULAD không ghi thời điểm công bố điểm assessment. Threshold hiện không phải chính sách pilot đã xác nhận; không biến score thành quyết định tự động.

## Những gì chưa được xác minh

Repository và kiểm tra local chỉ bao phủ SQLite/Compose. Chưa có PostgreSQL adapter, production WSGI, OIDC/danh tính cá nhân, TLS/ingress, secrets manager, centralized metrics/alerts, lịch backup/retention, off-host encryption, SLA của nhà cung cấp hoặc staging diễn tập trên hạ tầng đích. Trước khi mở pilot thật, chủ sản phẩm/ops cần chốt môi trường đích, quyền dữ liệu, retention, backup RPO/RTO và người trực; sau đó chạy nghiệm thu trên đúng hạ tầng đó.
