"""Create and validate a consistent SQLite online backup."""

from __future__ import annotations

import argparse
import os
import sqlite3
import tempfile
from pathlib import Path

from dotenv import load_dotenv


def validate(path: Path) -> None:
    with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as db:
        result = db.execute("PRAGMA integrity_check").fetchone()[0]
        if result != "ok":
            raise RuntimeError("backup integrity check failed")
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        required = {"schema_migrations", "risk_predictions", "audit_events"}
        if not required.issubset(tables):
            raise RuntimeError("database schema is incomplete")


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path(os.getenv("LEARNGUARD_DB", "learnguard.db")))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source, output = args.db.resolve(), args.output.resolve()
    if not source.is_file() or source == output or output.exists():
        parser.error("source DB must exist and output must be a new, different path")
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{output.name}.", suffix=".tmp", dir=output.parent)
    os.close(fd)
    temp = Path(temp_name)
    try:
        with sqlite3.connect(f"file:{source}?mode=ro", uri=True) as src, sqlite3.connect(temp) as dst:
            src.backup(dst)
        validate(temp)
        os.chmod(temp, 0o600)
        os.replace(temp, output)
    finally:
        temp.unlink(missing_ok=True)
    print(f"backup=ok bytes={output.stat().st_size} integrity=ok")


if __name__ == "__main__":
    main()
