"""Create and validate a consistent SQLite online backup."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import tempfile
from pathlib import Path

from dotenv import load_dotenv


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def row_count(db: sqlite3.Connection, table: str) -> int:
    identifier = '"' + table.replace('"', '""') + '"'
    return db.execute(f"SELECT COUNT(*) FROM {identifier}").fetchone()[0]


def validate(path: Path) -> dict:
    with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as db:
        result = db.execute("PRAGMA integrity_check").fetchone()[0]
        if result != "ok":
            raise RuntimeError("backup integrity check failed")
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        required = {"schema_migrations", "risk_predictions", "audit_events"}
        if not required.issubset(tables):
            raise RuntimeError("database schema is incomplete")
        schema_version = db.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0]
        counts = {
            table: row_count(db, table)
            for table in sorted(tables)
            if not table.startswith("sqlite_")
        }
        return {"schema_version": schema_version, "table_counts": counts}


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--db", type=Path, default=Path(os.getenv("LEARNGUARD_DB", "learnguard.db"))
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source, output = args.db.resolve(), args.output.resolve()
    manifest_path = output.with_suffix(output.suffix + ".manifest.json")
    if not source.is_file() or source == output or output.exists() or manifest_path.exists():
        parser.error("source DB must exist and output must be a new, different path")
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{output.name}.", suffix=".tmp", dir=output.parent)
    os.close(fd)
    temp = Path(temp_name)
    try:
        with (
            sqlite3.connect(f"file:{source}?mode=ro", uri=True) as src,
            sqlite3.connect(temp) as dst,
        ):
            src.backup(dst)
        manifest = validate(temp)
        os.chmod(temp, 0o600)
        os.replace(temp, output)
    finally:
        temp.unlink(missing_ok=True)
    digest = sha256_file(output)
    manifest.update({"backup_sha256": digest, "backup_bytes": output.stat().st_size})
    manifest_temp = manifest_path.with_suffix(manifest_path.suffix + ".tmp")
    manifest_temp.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    os.chmod(manifest_temp, 0o600)
    os.replace(manifest_temp, manifest_path)
    print(f"backup=ok schema_version={manifest['schema_version']} sha256={digest} integrity=ok")


if __name__ == "__main__":
    main()
