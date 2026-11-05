# Runbook backend LearnGuard

## Phạm vi và môi trường hỗ trợ

Tài liệu này mô tả pilot kín, một máy, Docker Compose, SQLite và dữ liệu OULAD được phép dùng theo quyết định của nhóm. Compose hiện chỉ bind UI/API vào `127.0.0.1`; không mở port ra mạng. Local token mode có thể chạy ngay. OIDC đã có adapter cấu hình tổng quát nhưng chưa kết nối/kiểm chứng với IdP tổ chức; cần cấu hình issuer/client/audience/claims và HTTPS ingress trước khi dùng OIDC qua mạng. Backend hiện chạy Flask development server nên vẫn chưa phải cấu hình production nhiều người dùng. PostgreSQL, production WSGI, TLS/ingress, identity, secrets manager và diễn tập trên môi trường đích là điều kiện trước production.

## Cấu hình và secrets

1. Local/dev token mode: sao chép `.env.example` thành `.env`; tạo hai token độc lập bằng `python -c "import secrets; print(secrets.token_urlsafe(48))"`; điền `LEARNGUARD_ADMIN_TOKEN`, `LEARNGUARD_ADVISOR_TOKEN` và sao chép advisor token vào `LEARNGUARD_API_TOKEN`. Mỗi token cần ít nhất 32 ký tự, không giống nhau. Đặt `LEARNGUARD_ENV=development`, `LEARNGUARD_AUTH_MODE=token`. Shared token không tự hết hạn; đặt ngày kết thúc rõ ràng cho pilot, thay token khi đến ngày đó hoặc ngay khi có dấu hiệu lộ, rồi restart dịch vụ để token cũ mất hiệu lực. Không commit/in log/đặt token vào URL hoặc browser. Không dùng mode này ngoài local/development.
2. OIDC mode: đặt `LEARNGUARD_ENV=production`, `LEARNGUARD_AUTH_MODE=oidc`; điền `LEARNGUARD_OIDC_ISSUER`, `LEARNGUARD_OIDC_AUDIENCE`, `LEARNGUARD_OIDC_JWKS_URL`, role claim (mặc định `roles`) và giá trị role `advisor`/`admin`. Ở web đặt cùng issuer, client ID/secret, `LEARNGUARD_OIDC_SCOPE`, `AUTH_URL` canonical HTTPS và `LEARNGUARD_SESSION_SECRET` ngẫu nhiên ít nhất 32 ký tự. Đăng ký redirect URI `https://<host>/api/auth/callback/organization` tại IdP. Access token phải là JWT ký RS256/ES256, chứa `sub`, `iss`, `aud`, `iat`, `exp` và role claim; audience phải khớp backend. Không điền shared token trong OIDC mode.
3. Trước lần đăng nhập đầu tiên, provision admin subject trên host tin cậy: `LEARNGUARD_DB=/path/to/learnguard.db python -m learnguard.cli set-oidc-user-active --subject '<OIDC_SUB>' --active true`. Trong Compose, dùng DB path `/state/learnguard.db` bằng lệnh `docker compose exec backend python -m learnguard.cli set-oidc-user-active --subject '<OIDC_SUB>' --active true`. Sau đó admin có thể activate/revoke subject qua `PUT /api/v1/admin/oidc-users/{subject}`; thay đổi được audit và có hiệu lực ở request kế tiếp. Subject chưa provision hoặc inactive bị từ chối.
4. Auth.js giữ session cookie mã hóa `HttpOnly`, `Secure`, `SameSite=Lax`; access token không được trả từ session endpoint và chỉ được chuyển tiếp server-side tới backend. Session tối đa một giờ, không tự refresh access token; khi access token hết hạn, người dùng cần đăng nhập lại. Đăng xuất xóa session cookie; thu hồi tài khoản qua trạng thái active ở backend.
5. Giữ `LEARNGUARD_LLM_PROVIDER=none`, API key/model trống và ba cờ approval false/trống. Chỉ bật sau khi phê duyệt provider, guidelines đúng phiên bản và quyền chia sẻ context.
6. Hạn chế quyền đọc `.env`, DB, backup và thư mục `data/`; dùng mã hóa volume/backup theo chính sách cơ sở. Không lưu secrets trong image. Đổi `LEARNGUARD_SESSION_SECRET` sẽ vô hiệu phiên Auth.js hiện tại; thay credential IdP theo quy trình rotation của tổ chức.

## Khởi tạo, nhập batch và deploy

### Pilot bằng Docker Compose

1. Cài Docker Engine/Compose plugin trên một host được kiểm soát. Clone đúng release/tag, kiểm tra checksum model theo manifest và chuẩn bị CSV nguồn được phép sử dụng. Model đang có rủi ro temporal leakage từ `assess_avg_score`; kết quả chỉ được trình bày theo giới hạn đã ghi trong model card/runbook, không dùng làm quyết định tự động.
2. Điền `.env`, rồi kiểm tra cấu hình đã resolve: `docker compose config`. Token mode từ chối startup nếu thiếu token; OIDC mode yêu cầu issuer/audience/JWKS và cấu hình Auth.js đầy đủ. Không chia sẻ output nếu đã nhập secrets.
3. Build và khởi chạy: `docker compose up -d --build`. Backend gọi `init_db` lúc tạo app; migration SQLite chạy tự động, idempotent và thêm cột theo cách giữ dữ liệu. Compose healthcheck gọi `/health`; UI chỉ khởi động sau khi backend healthy. Xem trạng thái bằng `docker compose ps` và log metadata bằng `docker compose logs --since=10m backend web` (không bật debug/trace chứa request body).
4. Đưa đúng sáu CSV `studentInfo`, `studentRegistration`, `studentVle`, `vle`, `studentAssessment`, `assessments` vào `data/raw`; giữ nguồn ngoài Git. Chạy pipeline trong backend: `docker compose exec backend python -m learnguard.cli prepare`, sau đó `docker compose exec backend python -m learnguard.cli batch-predict --model lgb`. `prepare` tạo snapshot 33 feature/checksum/missingness; batch kiểm tra artifact trước ghi, ghi prediction, evidence và dataset checksum trong transaction. Lặp cùng model/dataset là idempotent; không dùng lại idempotency key cho dataset/model khác.
5. Local token mode: chạy smoke sau deploy/import với cohort thật: `LEARNGUARD_API_URL=http://127.0.0.1:5000 LEARNGUARD_ADVISOR_TOKEN='<advisor-token>' python scripts/smoke_test.py --cohort 'CCC|2014J'`. OIDC mode: đăng nhập qua UI HTTPS, xác nhận `/api/session` trả authenticated, cohort/evidence tải được; thử user chưa provision và user revoked phải bị chặn. Ở cả hai mode kiểm tra brief fallback có nhãn, review/decision chỉ ghi sau hành động cố vấn, audit/metrics chỉ admin đọc được.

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

Repository và kiểm tra local hiện bao phủ SQLite, Compose, token mode và kiểm thử JWT/OIDC verifier bằng khóa test. Chưa kết nối với IdP thật hoặc diễn tập login callback/JWKS/refresh trên tổ chức; cũng chưa có PostgreSQL adapter, production WSGI, TLS/ingress, secrets manager, centralized metrics/alerts, lịch backup/retention, off-host encryption hay staging trên hạ tầng đích. Trước khi mở pilot thật, chủ sản phẩm/ops cần cấp issuer, client/audience/claims, chốt môi trường, quyền dữ liệu, retention, backup RPO/RTO và người trực; sau đó chạy nghiệm thu trên đúng hạ tầng.
