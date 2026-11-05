"""Validate a SQLite backup and atomically restore it after stopping the service."""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from backup_db import sha256_file, validate
from dotenv import load_dotenv


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--db", type=Path, default=Path(os.getenv("LEARNGUARD_DB", "learnguard.db"))
    )
    parser.add_argument("--from-backup", type=Path, required=True)
    args = parser.parse_args()
    target, backup = args.db.resolve(), args.from_backup.resolve()
    if target == backup or not backup.is_file():
        parser.error("backup must exist and differ from target DB")
    manifest_path = backup.with_suffix(backup.suffix + ".manifest.json")
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        digest = sha256_file(backup)
        if digest != manifest.get("backup_sha256"):
            raise RuntimeError("backup checksum does not match its manifest")
    validate(backup)
    target.parent.mkdir(parents=True, exist_ok=True)
    safety_copy_created = target.exists()
    if safety_copy_created:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
        safety_copy = target.with_name(f"{target.name}.pre-restore-{stamp}")
        with (
            sqlite3.connect(f"file:{target}?mode=ro", uri=True) as src,
            sqlite3.connect(safety_copy) as dst,
        ):
            src.backup(dst)
        validate(safety_copy)
        os.chmod(safety_copy, 0o600)
    fd, temp_name = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".restore", dir=target.parent
    )
    os.close(fd)
    temp = Path(temp_name)
    try:
        with (
            sqlite3.connect(f"file:{backup}?mode=ro", uri=True) as src,
            sqlite3.connect(temp) as dst,
        ):
            src.backup(dst)
        validate(temp)
        os.chmod(temp, 0o600)
        Path(f"{target}-wal").unlink(missing_ok=True)
        Path(f"{target}-shm").unlink(missing_ok=True)
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)
    print(f"restore=ok integrity=ok safety_copy={'yes' if safety_copy_created else 'no'}")


if __name__ == "__main__":
    main()
