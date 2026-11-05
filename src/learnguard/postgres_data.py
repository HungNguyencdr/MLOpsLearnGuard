"""PostgreSQL storage for a checksum-versioned OULAD source bundle.

One row of ``oulad.imports`` identifies one dataset: the SHA-256 fingerprint of
the six source files, a deterministic version label, the expected row count and
a checksum over the canonical stored rows. Repeating the same import is a no-op,
and readers can verify that the rows they load are exactly the stored dataset.
"""

from __future__ import annotations

import csv
import hashlib
import json
import logging
from pathlib import Path

from .data import (
    REQUIRED,
    _sha,
    bundle_content_sha256,
    canonical_row_json,
    dataset_fingerprint,
    dataset_version,
    digest_stored_rows,
)

logger = logging.getLogger(__name__)
CHUNK_SIZE = 1000
INSERT_ROWS = (
    "INSERT INTO oulad.source_rows"
    "(dataset_sha256, source_table, row_number, payload) "
    "VALUES (:hash, :table, :row_no, CAST(:payload AS jsonb)) "
    "ON CONFLICT DO NOTHING"
)


def _postgres_url(database_url: str) -> str:
    return database_url.replace("postgres://", "postgresql+psycopg://", 1).replace(
        "postgresql://", "postgresql+psycopg://", 1
    )


def _file_checksums(source_dir: Path) -> tuple[dict[str, dict], dict[str, str], str]:
    files: dict[str, dict] = {}
    checksums: dict[str, str] = {}
    for name in REQUIRED:
        path = source_dir / f"{name}.csv"
        if not path.is_file():
            raise FileNotFoundError(path)
        digest = _sha(path)
        checksums[path.name] = digest
        files[path.name] = {"sha256": digest, "rows": 0}
    return files, checksums, dataset_fingerprint(checksums)


def _validate_header(path: Path, name: str) -> None:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        header = next(csv.reader(stream), None)
    if header is None:
        raise ValueError(f"{name}: header is missing")
    missing = set(REQUIRED[name]) - set(header)
    if missing:
        raise ValueError(f"{name}: required OULAD columns are missing: {sorted(missing)}")


def _stored_counts(conn, fingerprint: str) -> dict[str, int]:
    from sqlalchemy import text

    rows = conn.execute(
        text(
            "SELECT source_table, COUNT(*) FROM oulad.source_rows "
            "WHERE dataset_sha256=:hash GROUP BY source_table"
        ),
        {"hash": fingerprint},
    ).all()
    return {table: int(count) for table, count in rows}


def _verify_counts(counts: dict[str, int], files: dict[str, dict], version: str) -> None:
    expected = {name: details["rows"] for name, details in files.items()}
    mismatched = [
        name
        for name in expected
        if counts.get(name.removesuffix(".csv"), 0) != expected[name]
    ]
    if mismatched:
        raise RuntimeError(
            f"Stored OULAD row counts do not match the source files for {version}: "
            f"{sorted(mismatched)}"
        )


def _copy_table(conn, source_dir: Path, name: str, fingerprint: str) -> tuple[int, str]:
    from sqlalchemy import text

    insert = text(INSERT_ROWS)
    digest = hashlib.sha256()
    count = 0
    batch: list[dict] = []
    with (source_dir / f"{name}.csv").open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        for row_number, row in enumerate(reader, start=1):
            payload = canonical_row_json(row)
            digest.update(payload.encode("utf-8"))
            digest.update(b"\n")
            batch.append(
                {
                    "hash": fingerprint,
                    "table": name,
                    "row_no": row_number,
                    "payload": payload,
                }
            )
            count = row_number
            if len(batch) >= CHUNK_SIZE:
                conn.execute(insert, batch)
                batch.clear()
    if batch:
        conn.execute(insert, batch)
    if count == 0:
        raise ValueError(f"{name}: CSV has no data rows")
    return count, digest.hexdigest()


def _stored_digests(conn, fingerprint: str) -> tuple[dict[str, int], dict[str, str]]:
    from sqlalchemy import text

    counts: dict[str, int] = {}
    digests: dict[str, str] = {}
    for name in REQUIRED:
        result = conn.execution_options(stream_results=True).execute(
            text(
                "SELECT row_number, payload FROM oulad.source_rows "
                "WHERE dataset_sha256=:hash AND source_table=:table ORDER BY row_number"
            ),
            {"hash": fingerprint, "table": name},
        )
        counts[name], digests[name] = digest_stored_rows(result, name)
    return counts, digests


def _import_manifest(
    fingerprint: str,
    version: str,
    files: dict[str, dict],
    counts: dict[str, int],
    table_sha256: dict[str, str],
) -> dict:
    return {
        "source": "OULAD",
        "storage": "postgresql",
        "dataset_sha256": fingerprint,
        "dataset_version": version,
        "row_count": sum(counts.values()),
        "content_sha256": bundle_content_sha256(table_sha256),
        "table_sha256": table_sha256,
        "files": files,
    }


def import_oulad_source(raw_dir: str | Path, database_url: str) -> dict:
    """Store the six OULAD CSVs once per dataset fingerprint.

    The import is atomic: a failure anywhere rolls back the import record and all
    stored rows. Repeated or concurrent imports of the same fingerprint insert no
    duplicate rows; legacy imports without dataset metadata are repaired in place.
    """
    from sqlalchemy import create_engine, text

    source_dir = Path(raw_dir)
    files, checksums, fingerprint = _file_checksums(source_dir)
    version = dataset_version(fingerprint)
    for name in REQUIRED:
        _validate_header(source_dir / f"{name}.csv", name)

    engine = create_engine(_postgres_url(database_url), pool_pre_ping=True)
    try:
        with engine.begin() as conn:
            # Serialize concurrent imports of the same dataset before checking.
            conn.execute(
                text("SELECT pg_advisory_xact_lock(hashtext(:hash))"),
                {"hash": fingerprint},
            )
            existing = conn.execute(
                text(
                    "SELECT dataset_version, row_count, content_sha256 "
                    "FROM oulad.imports WHERE dataset_sha256=:hash"
                ),
                {"hash": fingerprint},
            ).first()
            if existing is not None:
                if (
                    existing.dataset_version is None
                    or existing.row_count is None
                    or existing.content_sha256 is None
                ):
                    counts, table_sha256 = _stored_digests(conn, fingerprint)
                    for name in REQUIRED:
                        files[name + ".csv"]["rows"] = counts[name]
                    manifest = _import_manifest(
                        fingerprint, version, files, counts, table_sha256
                    )
                    conn.execute(
                        text(
                            "UPDATE oulad.imports SET dataset_version=:version, "
                            "row_count=:rows, content_sha256=:content, "
                            "manifest=CAST(:manifest AS jsonb) "
                            "WHERE dataset_sha256=:hash"
                        ),
                        {
                            "version": version,
                            "rows": manifest["row_count"],
                            "content": manifest["content_sha256"],
                            "manifest": json.dumps(manifest),
                            "hash": fingerprint,
                        },
                    )
                    logger.info(
                        "Repaired metadata for OULAD dataset %s (%s rows)",
                        version,
                        manifest["row_count"],
                    )
                    return {
                        "dataset_sha256": fingerprint,
                        "dataset_version": version,
                        "row_count": manifest["row_count"],
                        "rows_written": 0,
                        "already_imported": True,
                        "metadata_repaired": True,
                    }
                counts = _stored_counts(conn, fingerprint)
                for name in REQUIRED:
                    files[name + ".csv"]["rows"] = counts.get(name, 0)
                _verify_counts(counts, files, version)
                return {
                    "dataset_sha256": fingerprint,
                    "dataset_version": existing.dataset_version,
                    "row_count": int(existing.row_count),
                    "rows_written": 0,
                    "already_imported": True,
                    "metadata_repaired": False,
                }

            placeholder = {
                "source": "OULAD",
                "storage": "postgresql",
                "dataset_sha256": fingerprint,
                "dataset_version": version,
                "files": files,
            }
            conn.execute(
                text(
                    "INSERT INTO oulad.imports"
                    "(dataset_sha256, dataset_version, row_count, content_sha256, manifest) "
                    "VALUES (:hash, :version, 0, '', CAST(:manifest AS jsonb))"
                ),
                {
                    "hash": fingerprint,
                    "version": version,
                    "manifest": json.dumps(placeholder),
                },
            )
            counts: dict[str, int] = {}
            table_sha256: dict[str, str] = {}
            for name in REQUIRED:
                counts[name], table_sha256[name] = _copy_table(
                    conn, source_dir, name, fingerprint
                )
                files[name + ".csv"]["rows"] = counts[name]

            _verify_counts(_stored_counts(conn, fingerprint), files, version)
            manifest = _import_manifest(fingerprint, version, files, counts, table_sha256)
            conn.execute(
                text(
                    "UPDATE oulad.imports SET row_count=:rows, content_sha256=:content, "
                    "manifest=CAST(:manifest AS jsonb) WHERE dataset_sha256=:hash"
                ),
                {
                    "rows": manifest["row_count"],
                    "content": manifest["content_sha256"],
                    "manifest": json.dumps(manifest),
                    "hash": fingerprint,
                },
            )
    finally:
        engine.dispose()
    logger.info(
        "Imported OULAD dataset %s from %s tables (%s rows)",
        version,
        len(REQUIRED),
        manifest["row_count"],
    )
    return {
        "dataset_sha256": fingerprint,
        "dataset_version": version,
        "row_count": manifest["row_count"],
        "rows_written": manifest["row_count"],
        "already_imported": False,
        "metadata_repaired": False,
    }
