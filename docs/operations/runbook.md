# Runbook backend LearnGuard

## Phạm vi và môi trường hỗ trợ

Đã có đường chạy local bằng Docker Compose với một PostgreSQL database. Schema `oulad` lưu dữ liệu OULAD nguồn dạng JSONB kèm dataset fingerprint SHA-256, dataset version, số hàng và content checksum; bảng System và dự báo nằm trong `public`. `prepare` đọc OULAD từ PostgreSQL, kiểm tra lại checksum/số hàng của đúng bản được chọn rồi mới dựng snapshot; batch inference ghi feature snapshots, predictions, evidence, dataset version/model/schema/cutoff/thời điểm chạy và audit trong System DB. Host local có thể bỏ `LEARNGUARD_DATABASE_URL` để dùng SQLite. Compose chỉ bind UI/API/DB vào loopback. OIDC, TLS, backup off-host và khôi phục trên staging/production chưa được xác minh; Flask development server không phù hợp production multi-user.

## Cấu hình và secrets

1. Local/dev token mode: sao chép `.env.example` thành `.env`, đặt quyền file chỉ user đọc được (`chmod 600 .env`). Tạo mật khẩu DB migration/runtime độc lập bằng `openssl rand -hex 32`; đặt `LEARNGUARD_MIGRATOR_DB_PASSWORD` và `LEARNGUARD_RUNTIME_DB_PASSWORD`. Tạo admin/advisor/API token độc lập bằng `python -c "import secrets; print(secrets.token_urlsafe(48))"`; mỗi token ít nhất 32 ký tự, admin/advisor không được giống nhau. Đặt advisor token vào cả `LEARNGUARD_ADVISOR_TOKEN` và `LEARNGUARD_API_TOKEN`. Tạo `LEARNGUARD_SESSION_SECRET` riêng. Điền `LEARNGUARD_ENV=development`, `LEARNGUARD_AUTH_MODE=token`. Shared token không tự hết hạn; đặt ngày kết thúc rõ ràng cho pilot, thay token khi đến ngày đó hoặc khi có dấu hiệu lộ rồi restart dịch vụ. Không commit, ghi log, đưa token vào URL, issue hoặc browser. Không dùng token mode ngoài local/development.
2. OIDC mode: đặt `LEARNGUARD_ENV=production`, `LEARNGUARD_AUTH_MODE=oidc`; điền `LEARNGUARD_OIDC_ISSUER`, `LEARNGUARD_OIDC_AUDIENCE`, `LEARNGUARD_OIDC_JWKS_URL`, role claim (mặc định `roles`) và giá trị role `advisor`/`admin`. Ở web đặt cùng issuer, client ID/secret, `LEARNGUARD_OIDC_SCOPE`, `AUTH_URL` canonical HTTPS và `LEARNGUARD_SESSION_SECRET` ngẫu nhiên ít nhất 32 ký tự. Đăng ký redirect URI `https://<host>/api/auth/callback/organization` tại IdP. Access token phải là JWT ký RS256/ES256, chứa `sub`, `iss`, `aud`, `iat`, `exp` và role claim; audience phải khớp backend. Không điền shared token trong OIDC mode.
3. Trước lần đăng nhập đầu tiên, provision admin subject trên host tin cậy với `LEARNGUARD_DATABASE_URL='<postgres-url>' python -m learnguard.cli set-oidc-user-active --subject '<OIDC_SUB>' --active true`. Trong Compose: `docker compose exec backend python -m learnguard.cli set-oidc-user-active --subject '<OIDC_SUB>' --active true`. Thay đổi được audit và có hiệu lực ở request kế tiếp.
4. Auth.js giữ session cookie mã hóa `HttpOnly`, `Secure`, `SameSite=Lax`; access token không được trả từ session endpoint và chỉ được chuyển tiếp server-side tới backend. Session tối đa một giờ, không tự refresh access token; khi access token hết hạn, người dùng cần đăng nhập lại. Đăng xuất xóa session cookie; thu hồi tài khoản qua trạng thái active ở backend.
5. Mặc định LLM không được gọi cho tới khi đủ ba cờ approval. Để dùng model open-source local qua Ollama với Docker Compose, cài Ollama trên host, chạy `ollama pull qwen2.5:3b`, rồi đặt `LEARNGUARD_LLM_PROVIDER=opensource`, `LEARNGUARD_OPENSOURCE_BASE_URL=http://host.docker.internal:11434/v1`, `LEARNGUARD_OPENSOURCE_MODEL=qwen2.5:3b` và `LEARNGUARD_OPENSOURCE_TIMEOUT_SECONDS=240`. Khi chạy backend trực tiếp trên host, dùng `http://127.0.0.1:11434/v1`. Timeout hỗ trợ giá trị từ 1 đến 600 giây; model local có thể cần thêm thời gian ở lần tải lạnh. Chỉ đặt `LEARNGUARD_LLM_PROVIDER_APPROVED=true`, `LEARNGUARD_LLM_DATA_SHARING_APPROVED=true` và `LEARNGUARD_LLM_GUIDELINES_APPROVED_VERSION=local-provisional-v1` sau khi được phê duyệt; Ollama local không cần API key. Brief, chat và streaming đều kiểm tra các cờ này trước khi gửi prompt tới provider.
6. Compose yêu cầu `LEARNGUARD_POSTGRES_DB`, hai mật khẩu DB, `LEARNGUARD_ENV`, `LEARNGUARD_AUTH_MODE` và `AUTH_URL`; không có mật khẩu DB mặc định. Mật khẩu DB trong URI nên là chuỗi hex URL-safe. Local Compose dùng `learnguard_migrator` để bootstrap; staging/production phải cấp riêng DBA provisioning URL (`LEARNGUARD_DB_ADMIN_URL`) và migration URL của role `learnguard_migrator` không phải superuser. URL DBA chỉ được đưa vào migration job, không đưa vào backend. Hạn chế quyền đọc `.env`, DB, backup và thư mục `data/`; dùng secret manager và mã hóa volume/backup ở staging/production. Không lưu secrets trong image. Đổi `LEARNGUARD_SESSION_SECRET` sẽ vô hiệu phiên Auth.js hiện tại; thay credential IdP theo quy trình rotation của tổ chức.

## Khởi tạo, nhập batch và deploy

### Pilot bằng Docker Compose

1. Cài Docker Engine/Compose plugin trên một host được kiểm soát. Clone đúng release/tag, kiểm tra checksum model theo manifest và chuẩn bị CSV nguồn được phép sử dụng. Model đang có rủi ro temporal leakage từ `assess_cma_avg_score`; kết quả chỉ được trình bày theo giới hạn đã ghi trong model card/runbook, không dùng làm quyết định tự động.
2. Điền đủ các giá trị bắt buộc trong `.env`; không để mật khẩu `change-me` hoặc để trống. `docker compose config` có thể hiện secrets nên không lưu/chia sẻ output.
3. Khởi chạy bằng `docker compose up -d --build`. Compose chờ PostgreSQL healthcheck, chạy migration/bootstrap job một lần, rồi mới chạy backend; web đợi backend readiness. Nếu migration job lỗi, backend/web không được khởi động. Kiểm tra trạng thái bằng `docker compose ps -a`; chỉ xem log migration khi cần và rà soát trước khi chia sẻ, không bật SQL parameter logging. Runtime dùng `learnguard_runtime`; migration chạy bằng `learnguard_migrator`. `/live` kiểm tra process; `/ready` và alias tương thích `/health` kiểm tra DB/schema.
4. Đưa đúng sáu CSV `studentInfo`, `studentRegistration`, `studentVle`, `vle`, `studentAssessment`, `assessments` vào `data/raw`; giữ nguồn ngoài Git. Chạy `docker compose run --rm backend python -m learnguard.cli import-oulad --raw-dir /app/data/raw`, rồi `prepare` và `batch-predict`. Lệnh import in `dataset_sha256`, `dataset_version`, `row_count`; chạy lại cùng bộ file trả `already_imported=true`, `rows_written=0` và không tạo bản ghi trùng. `prepare` tạo snapshot 33 feature/checksum/missingness từ PostgreSQL và từ chối dữ liệu không khớp checksum đã lưu, đồng thời ghi `drift_report.json` cùng block `drift_monitoring` trong manifest (xem [kiểm tra drift](#kiểm-tra-drift-sau-prepare)); batch bắt buộc có `data_manifest.json` khớp CSV, kiểm tra artifact trước khi ghi prediction/evidence/dataset provenance trong một transaction. Lặp cùng model/dataset là idempotent, kể cả khi truyền idempotency key khác.
5. Local token mode: cấu hình `.env`, rồi chạy `python scripts/smoke_test.py --cohort 'CCC|2014J'`; script đọc token từ `.env` và chỉ in cohort/count, không in token hay student ID. OIDC mode: đăng nhập qua UI HTTPS trên môi trường có IdP, xác nhận `/api/session` trả authenticated, cohort/evidence tải được; thử user chưa provision và user revoked phải bị chặn. Ở cả hai mode kiểm tra brief fallback có nhãn, review/decision chỉ ghi sau hành động cố vấn, audit/metrics chỉ admin đọc được.
6. Xác minh quyền runtime (local, thay tên DB nếu khác mặc định):

   ```bash
   docker compose exec -T postgres psql -U learnguard_migrator -d learnguard <<'SQL'
   SELECT has_database_privilege('learnguard_runtime','learnguard','CREATE') AS runtime_can_create_objects,
          has_schema_privilege('learnguard_runtime','public','CREATE') AS runtime_can_create_schema,
          has_table_privilege('learnguard_runtime','audit_events','UPDATE') AS runtime_can_update_audit;
   SQL
   ```

   Cả ba cột phải là `false`. Bootstrap cũng dừng nếu runtime có role membership, sở hữu DB/schema/table hoặc có quyền superuser. Staging/production cần lặp lại kiểm tra bằng credential/quyền của dịch vụ PostgreSQL đích.

### Cutover từ SQLite sang PostgreSQL

Không xóa volume `state` hoặc chạy `docker compose down -v` trước khi hoàn tất chuyển đổi.

1. Dừng writer trên release SQLite. Tạo SQLite online backup bằng `scripts/backup_db.py`; ghi schema version, counts theo bảng và SHA-256. Nếu DB cũ nằm trong named volume Compose, tạo backup vào thư mục `data/migration` của host: `mkdir -p data/migration` rồi `docker compose run --rm --no-deps -v state:/legacy:ro --entrypoint python migrate scripts/backup_db.py --db /legacy/learnguard.db --output /app/data/migration/pre-cutover.db`. Với SQLite host, chạy `python scripts/backup_db.py --db "$LEARNGUARD_DB" --output data/migration/pre-cutover.db`. Giữ DB/backup cũ cho rollback.
2. Khởi động PostgreSQL: `docker compose up -d postgres`; tạo schema và role bằng `docker compose run --rm migrate`.
3. Import bộ OULAD đã duyệt bằng lệnh `import-oulad` phía trên.
4. Import SQLite backup vào PostgreSQL: `docker compose run --rm --no-deps migrate python -m learnguard.cli migrate-sqlite-to-postgres --sqlite-db /app/data/migration/pre-cutover.db`. Mount `./data:/app/data` của service migrate giúp lệnh đọc backup host đã tạo ở bước 1.
5. Lệnh copy giữ IDs, idempotency keys, timestamps, audit actors, versions và payload; kiểm tra số hàng/checksum theo bảng và FK prediction trong một transaction. Lỗi kiểm tra sẽ rollback toàn bộ; sửa nguyên nhân rồi retry.
6. Chạy backend/web, smoke test cohort/API đọc và so kết quả với SQLite trước khi cutover hoàn tất.

Rollback: dừng writer PostgreSQL, giữ DB đã chuyển để điều tra, rồi quay lại release SQLite và backup. Chưa có dual-write/reverse migration; thay đổi phát sinh sau cutover chưa được chép ngược. Diễn tập trên staging và xác định cửa sổ chấp nhận mất ghi nhận trước cutover thật.

### Pipeline local và SQLite local/dev

Với Compose/PostgreSQL, chạy pipeline từ DB:

```bash
docker compose run --rm backend python -m learnguard.cli import-oulad --raw-dir /app/data/raw
docker compose run --rm backend python -m learnguard.cli prepare --processed-dir /app/data/processed
docker compose run --rm backend python -m learnguard.cli prepare --processed-dir /app/data/processed \
  --dataset-version oulad-<16-hex>
docker compose run --rm backend python -m learnguard.cli batch-predict --snapshot-csv /app/data/processed/features_day27.csv
```

Import OULAD có fingerprint nên lặp cùng dataset không nhân bản; `--dataset-version` hoặc `--dataset-sha256` pin đúng bản cho `prepare` (mặc định lấy bản mới nhất). `batch-predict` yêu cầu `data_manifest.json` cùng thư mục với snapshot; `--allow-unverified-source` chỉ dùng cho điều tra đặc biệt và run sẽ không có dataset version. Host development không dùng container có thể bỏ `LEARNGUARD_DATABASE_URL` để chạy SQLite qua `init-db`, `prepare`, `batch-predict`, `serve` theo README.

### Kiểm tra drift sau `prepare`

`prepare` tự sinh `drift_report.json` cạnh snapshot và block `drift_monitoring` trong `data_manifest.json`; không có bước chạy riêng hay cờ bật. Ngay khi chạy, `prepare` in một dòng `Drift: <status> | <chi tiết>` trên terminal, ví dụ `Drift: INVESTIGATE | vle_total_clicks psi=0.31 INVESTIGATE, studied_credits psi=0.12 WARN`: phần trước `|` là status tổng, phần sau liệt kê từng feature bị `WARN`/`INVESTIGATE` kèm PSI (feature `OK` không hiện). Dòng này chỉ để nhìn nhanh trước khi `batch-predict`; khi cần `reference_mean`/`current_mean` hay năm cohort thì đọc hai file dưới đây:

```bash
docker compose run --rm backend python - <<'PY'
import json, pathlib
base = pathlib.Path("/app/data/processed")
manifest = json.loads((base / "data_manifest.json").read_text())
print(json.dumps(manifest["drift_monitoring"], indent=2))
report = json.loads((base / "drift_report.json").read_text())
for name, detail in report["features"].items():
    print(f"{name:26s} psi={detail['psi']:<8} {detail['status']}")
PY
```

Output chỉ gồm status, năm/số hàng mỗi cohort và PSI từng feature — không có student key hay hàng nguồn, nên dán vào ticket được. Với local SQLite, đọc đúng hai file trong `--processed-dir` của lần chạy.

Xử lý theo `drift_monitoring.status`:

- `OK`: tiếp tục `batch-predict` bình thường.
- `WARN` (0.1 ≤ PSI < 0.2 ở ít nhất một feature): vẫn được batch, nhưng ghi feature/năm vào biên bản run và so với lần `prepare` trước. Cùng một feature tăng dần qua nhiều cohort thì mở điều tra trước khi release model mới.
- `INVESTIGATE` (PSI ≥ 0.2): không công bố score mới từ snapshot này cho tới khi người phụ trách dữ liệu xem xét. Kiểm tra lần lượt: định nghĩa feature/nguồn OULAD có đổi không, có cohort năm mới ghi dữ liệu khác cách cũ không, và so `reference_mean`/`current_mean` của feature bị gắn cờ. Không tự retrain hay promote model để “chữa” drift — theo Technical Design, thay đổi model cần đánh giá và approval riêng.
- `INSUFFICIENT_SAMPLE` / `INSUFFICIENT_COHORTS`: không phải sự cố. Nghĩa là snapshot chưa đủ 50 hàng mỗi phía hoặc chỉ có một năm nên chưa kết luận được gì; ghi “chưa đánh giá”, không coi là `OK`.

Giữ `drift_report.json` cùng snapshot và manifest khi lưu artifact của run để còn so sánh giữa các lần; báo cáo sinh tự động nên không chỉnh tay.

Kiểm tra provenance sau khi batch (thay prediction ID thật; không in danh sách sinh viên):

```sql
SELECT p.prediction_id, p.model_version, r.dataset_version, r.source_dataset_sha256,
       r.feature_schema_version, r.cutoff_day, r.created_at,
       s.dataset_version AS snapshot_dataset_version,
       mv.manifest_json::jsonb->>'artifact_sha256' AS artifact_sha256
FROM risk_predictions p
JOIN prediction_runs r ON r.run_id = p.run_id
JOIN feature_snapshots s ON s.snapshot_id = p.snapshot_id
JOIN model_versions mv ON mv.model_version = p.model_version
WHERE p.prediction_id = '<prediction-id>';
```

## Health, logs, metrics và SLO pilot

`GET /live` trả 200 khi process còn chạy. `GET /ready` và alias cũ `/health` trả 200 khi DB/schema truy vấn được, 503 khi DB lỗi. Readiness không khẳng định đã import dữ liệu, artifact còn nguyên hay có cohort mục tiêu; smoke test sau import kiểm tra cohort riêng. Log request chỉ giữ request ID, route template, method, status, role và latency. Lệnh dữ liệu (`import-oulad`, `prepare`, `batch-predict`) chỉ in/ghi log checksum, dataset version, số hàng, run ID và đường dẫn output; không in hàng nguồn hay khóa sinh viên. Lỗi DB chỉ log mã lỗi cùng request ID, không ghi exception/SQL/value từ driver. Không ghi token, headers xác thực, student key, request body, evidence, nội dung brief hoặc provider response. Không chia sẻ nguyên văn `docker compose config` hoặc logs trước khi rà soát.

Admin xem `GET /api/v1/metrics`: tổng predictions theo trạng thái, briefs/reviews, fallback rate và p50/p95 latency. Đây là số tổng tích lũy hiện tại, không phải time series/alert; lấy snapshot định kỳ và so sánh theo ca/ngày. Không xuất dữ liệu hàng cá nhân để tính dashboard vận hành.

SLO khởi điểm đề xuất cho pilot nhỏ (cần product/ops phê duyệt):

- Uptime trong giờ pilot ít nhất 99% mỗi tuần, loại trừ cửa sổ bảo trì đã thông báo; DB/health 503 phải được xử lý ngay.
- API đọc cohort/prediction p95 dưới 1 giây với kích thước cohort pilot đã chốt; batch hoàn tất trong cửa sổ import đã thống nhất và không tạo duplicate khi retry.
- Brief fallback rule-based dưới 2 giây p95. Khi provider được phê duyệt/bật: timeout 15 giây; theo dõi fallback rate theo status. Provider đang tắt thì fallback 100% là hành vi mong đợi, không phải sự cố.
- Sau khi provider bật, đề xuất cảnh báo khi fallback do lỗi provider vượt 5% trong rolling 7 ngày hoặc timeout/error tăng đột biến; ngưỡng chỉ có ý nghĩa khi đủ lượt đánh giá. Không đánh giá chất lượng dự báo chỉ từ uptime/latency; workload cố vấn, recall, threshold, fairness và temporal leakage còn cần phê duyệt/đánh giá riêng.
- Mục tiêu khôi phục gợi ý: RPO 24 giờ và RTO 4 giờ cho pilot một host. Cần người phụ trách dữ liệu xác nhận retention backup, mã hóa, vị trí bản sao off-host và thời hạn xóa; hiện repo chưa cấu hình lịch/retention tự động.

## Backup và restore SQLite (host development/cutover nguồn)

Backup nhất quán bằng SQLite online backup API, không copy nóng file `.db`:

Với host local: `python scripts/backup_db.py --db "$LEARNGUARD_DB" --output /secure/backups/learnguard-<UTC>.db`. Script từ chối ghi đè, dùng SQLite online backup API, kiểm tra `PRAGMA integrity_check` và bảng cốt lõi, đặt quyền file/manifest 0600, đồng thời tạo sidecar `.manifest.json` có schema version, số bản ghi từng bảng, dung lượng và SHA-256. Manifest chỉ có metadata tổng hợp, không chứa student data; giữ backup và manifest cùng nhau. Restore sẽ kiểm tra checksum nếu manifest hiện diện. Nếu nguồn là named volume Compose cũ, xem bước 1 của cutover để mount volume chỉ đọc và lưu backup vào `data/migration`.

Ít nhất mỗi lần release và theo lịch retention được phê duyệt, diễn tập restore trên bản sao/staging:

1. Chỉ dùng cho SQLite host/dev. Dừng app/writer và xác nhận backup đọc được, integrity check đạt.
2. Chạy `python scripts/restore_db.py --db "$LEARNGUARD_DB" --from-backup /secure/backups/learnguard-<UTC>.db`. Script tạo safety copy, dựng DB tạm, kiểm integrity/schema rồi thay thế nguyên tử. Lệnh này không restore PostgreSQL.
3. Khởi động lại đúng app local, kiểm tra `/ready`, chạy smoke test, so sánh số run/prediction/audit tổng hợp với biên bản backup. Không ghi student ID vào biên bản.
4. Nếu restore thất bại, dừng service, giữ nguyên file backup và safety copy `.pre-restore-*`, điều tra nguyên nhân; không xóa bản tốt. Sau khi khôi phục, ghi thời điểm/RPO thực tế và thông báo người chịu trách nhiệm dữ liệu.

## PostgreSQL backup và restore pilot

Tạo custom-format dump, giữ file ở nơi an toàn và ghi checksum:

```bash
set -euo pipefail
umask 077
mkdir -p /secure/backups
backup="/secure/backups/learnguard-$(date -u +%Y%m%dT%H%M%SZ).dump"
tmp="${backup}.tmp"
docker compose exec -T postgres sh -c 'pg_dump -U learnguard_migrator -d "$POSTGRES_DB" --format=custom --no-owner' > "$tmp"
docker compose exec -T postgres pg_restore --list < "$tmp" >/dev/null
mv "$tmp" "$backup"
sha256sum "$backup"
```

Diễn tập restore vào một database trống riêng, không ghi đè database đang chạy:

```bash
docker compose exec postgres createdb -U learnguard_migrator learnguard_restore_test
docker compose exec -T postgres pg_restore -U learnguard_migrator -d learnguard_restore_test --no-owner < /secure/backups/learnguard-<UTC>.dump
```

Xác minh revision Alembic, counts, FK/unique constraints, `/ready`, API cohort/evidence; sau đó xóa DB thử nghiệm theo chính sách. Mã hóa và sao chép off-host theo retention đã duyệt. Diễn tập trên dịch vụ PostgreSQL đích trước khi dùng dữ liệu pilot thật.

Khi cần phục hồi dữ liệu pilot, giữ nguyên DB lỗi để điều tra. Tạo database mới có tên riêng, restore dump vào đó, xác minh revision/counts/FK rồi chạy readiness và smoke test:

```bash
restore_db=learnguard_recovered_YYYYMMDD
docker compose exec postgres createdb -U learnguard_migrator "$restore_db"
docker compose exec -T postgres pg_restore -U learnguard_migrator -d "$restore_db" --no-owner < /secure/backups/learnguard-<UTC>.dump
```

Sau khi xác nhận, đổi `LEARNGUARD_POSTGRES_DB` trong `.env`/secret deployment sang tên DB mới rồi khởi động release; Compose sẽ chạy migration job và backend bằng URL trỏ tới database mới. Không drop DB cũ cho tới khi chủ dữ liệu xác nhận khôi phục đạt. Trên staging/production, DBA phải tạo database và cấp quyền migration/runtime roles theo dịch vụ đích; không giả định quyền quản trị Compose tồn tại.

## Rollback release, model, config và schema

- **Release/config:** ghi lại image tag/commit và checksum cấu hình không bí mật trước deploy. Nếu health/smoke không đạt, dừng dịch vụ, quay lại image tag trước và khôi phục `.env`/secret version trước. Không rollback bằng cách in secrets vào terminal/log.
- **Model:** batch prediction đã import là dữ liệu bất biến theo run/model. Không ghi đè artifact trong cùng version. Chọn lại artifact+manifest khớp checksum, dùng version mới; rollback inference bằng cách deploy artifact/version trước rồi batch lại với idempotency key mới phù hợp. Không xóa prediction/audit cũ để “hoàn tác”.
- **Schema:** chạy Alembic bằng migration owner; ứng dụng runtime chỉ xác minh revision hiện hành (`0004_hot_path_indexes`) và không có DDL. Không downgrade tự động. Trước release tạo backup và thử nâng cấp/restore ở staging; ưu tiên forward-fix đã duyệt nếu schema mới đã có dữ liệu.
- **Provider:** đặt provider về `none`, xóa approval/key khỏi runtime secrets và restart. Brief fallback mới sẽ vẫn ghi rõ lý do; brief đã lưu không tự bị sửa.

## Xử lý sự cố

- **Backend unhealthy/503:** kiểm tra `docker compose ps`, disk còn trống và logs theo request ID; dừng batch/writer nếu nghi DB lỗi. Không xóa DB/WAL thủ công. Sao lưu nếu DB còn đọc được, phục hồi theo quy trình trên.
- **Batch thất bại:** giữ input, manifest và artifact; xác nhận checksum/schema/cohort/missingness; chỉ retry sau khi sửa nguyên nhân. Cùng dataset/model có thể retry idempotently; khác dataset/model cần key khác.
- **Brief fallback tăng:** xem metrics/status, provider setting/approval version, credential expiry, timeout/network. Provider tắt mặc định nên fallback 100% là dự kiến. Fallback không làm hỏng prediction và phải được cố vấn nhận biết.
- **Disk/backup:** kiểm tra dung lượng state/data và bản backup off-host; backup lỗi hoặc integrity fail thì không thay bản backup tốt. Diễn tập restore thay vì chỉ xác nhận file tồn tại.
- **Drift `WARN`/`INVESTIGATE` sau `prepare`:** mở `drift_report.json` cạnh snapshot, xem feature/năm bị gắn cờ cùng `reference_mean`/`current_mean`; xác nhận nguồn OULAD và bộ feature không đổi so với lần trước. Drift ở `vle_*` thường do cohort năm mới có hành vi VLE khác, còn ở `assess_cma_avg_score` phần lớn là dịch chuyển tỉ lệ sinh viên có bài CMA (giá trị 0 đã được `fillna`). Không sửa số liệu báo cáo bằng tay và không tự retrain/promote model; nếu vẫn dùng snapshot đó, ghi lý do chấp nhận vào biên bản run.
- **Model/policy:** model hiện có rủi ro temporal leakage vì OULAD không ghi thời điểm công bố điểm assessment. Threshold hiện không phải chính sách pilot đã xác nhận; không biến score thành quyết định tự động.

## Những gì chưa được xác minh

Các bước đã xác minh local trong lượt rà soát này: `docker compose ... config --quiet` với cấu hình kiểm tra không chứa secrets thật; SQLite backup/restore tạo manifest tổng hợp, kiểm tra checksum và từ chối backup bị sửa; Python compile và `git diff --check` đạt. Ngày 2026-11-05, OULAD import/readback và provenance được kiểm chứng trên PostgreSQL 16 dựng tạm với fixture CSV tổng hợp: import lặp không tạo bản ghi trùng, `prepare` đọc đúng dataset, batch-predict lặp là idempotent và mỗi dự báo truy được về dataset/model/schema/cutoff (chi tiết trong [rà soát nhập liệu](../data-ml/data-ingestion-review.md)). **Chưa** chạy lại toàn bộ OULAD thật, migration job Compose, `pg_dump/pg_restore` hay kiểm tra role thực tế. Trước staging/production cần chạy luồng clean DB, phục hồi dump, FK/unique, readiness, API cohort/evidence và xác minh runtime không có DDL trên đúng dịch vụ PostgreSQL đích. IdP thật, WSGI, TLS, secret manager, backup off-host/retention và môi trường deploy vẫn cần được xác minh.
