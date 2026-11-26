# Persistence, provenance và audit

**Ranh giới:** `src/learnguard/db.py` cung cấp kết nối/truy vấn cho Core API và CLI. PostgreSQL là DB của stack Compose; SQLite được giữ cho local/dev. `migrations/` dùng Alembic tạo/nâng schema PostgreSQL trước backend, xem [ADR 0004](../adr/0004-postgres-and-local-sqlite.md).

## Nhóm dữ liệu

| Nhóm | Bảng/quan hệ chính |
|---|---|
| Dữ liệu nguồn | `oulad.imports` → `oulad.source_rows`, checksum, dataset version và số hàng. |
| Dự báo | `model_versions` → `prediction_runs` → `risk_predictions`; mỗi prediction nối `feature_snapshots` và `risk_factors`. |
| Cố vấn | `advisor_briefs` → `advisor_reviews`; `case_decisions` → `interventions` → `follow_ups`. |
| Hội thoại | `assistant_threads` → `assistant_messages` → `assistant_feedback`. |
| Quản trị | `oidc_users`, `audit_events`, `alembic_version`. |

`risk_predictions.payload_json` và các payload hệ thống giữ hợp đồng JSON chung với SQLite; nguồn OULAD trong PostgreSQL dùng JSONB. `db.py` ghi snapshot/model/run khi import batch, đọc danh sách theo cohort, lưu brief, thread, message và feedback. Một prediction phải truy về run, snapshot, model version và dataset; evidence nối lại prediction/snapshot. Xem [data ingestion review](../../data-ml/data-ingestion-review.md) cho các checksum và giới hạn truy vết đã kiểm chứng.

## Transaction và bất biến

Thao tác nghiệp vụ và audit event tương ứng được ghi cùng transaction. Review brief kiểm tra `base_version`; tạo brief idempotent theo prediction. Case decision, intervention và follow-up là lịch sử bản ghi mới, không nên tự retry POST khi không biết lần trước đã thành công. PostgreSQL có runtime role giới hạn DDL/audit mutation và migration `0003_audit_immutability.py` bảo vệ audit append-only. SQLite dùng cơ chế tương ứng cho local nhưng không nên suy ra quyền DB production từ SQLite.

Mã nguồn: `src/learnguard/db.py`, `migrations/versions/`, `scripts/bootstrap_postgres.py`, `scripts/backup_db.py`, `scripts/restore_db.py`. Kiểm thử: `tests/test_postgres_compat.py`, `tests/test_postgres_oulad.py`, `tests/test_audit_postgres.py`, `tests/test_audit_sqlite.py`, `tests/test_assistant_transactions.py`. Việc có script backup/restore không thay cho một lần diễn tập phục hồi trên dữ liệu đích.
