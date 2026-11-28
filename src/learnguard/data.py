"""Reproduce the 33 input features in scripts/ouladdataminer.ipynb."""

from __future__ import annotations

import csv
import hashlib
import json
from io import StringIO
from pathlib import Path

import pandas as pd

from .contracts import (
    ASSESSMENT_FEATURES,
    CUTOFF_DAY,
    FEATURE_SCHEMA_VERSION,
    FEATURES,
    STATIC_FEATURES,
    VLE_ACTIVITY_TYPES,
    VLE_FEATURES,
)
from .drift import format_drift_summary, write_drift_report

KEY = ["code_module", "code_presentation", "id_student"]
REQUIRED = {
    "studentInfo": KEY + list(STATIC_FEATURES[:-1]) + ["final_result"],
    "studentRegistration": KEY + ["date_registration", "date_unregistration"],
    "studentVle": KEY + ["id_site", "date", "sum_click"],
    "vle": ["id_site", "activity_type"],
    "studentAssessment": ["id_assessment", "id_student", "date_submitted", "score"],
    "assessments": ["id_assessment", "code_module", "code_presentation", "date", "assessment_type"],
}


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def dataset_fingerprint(files: dict[str, str]) -> str:
    """Single definition of OULAD dataset identity: SHA-256 of six file hashes.

    The raw-directory and PostgreSQL paths both call this helper so the same
    source bundle always produces the same dataset hash and version.
    """
    return hashlib.sha256(
        json.dumps(files, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def dataset_version(fingerprint: str) -> str:
    """Deterministic, human-readable version identifier derived from the checksum."""
    return f"oulad-{fingerprint[:16]}"


def canonical_row_json(payload: dict) -> str:
    """Stable JSON used to checksum stored OULAD rows across JSONB round-trips."""
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def bundle_content_sha256(table_sha256: dict[str, str]) -> str:
    """Checksum over the per-table row digests of one stored OULAD bundle."""
    return hashlib.sha256(
        json.dumps(table_sha256, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def digest_stored_rows(rows, table: str) -> tuple[int, str]:
    """Recompute one table's digest from ordered ``(row_number, payload)`` rows."""
    digest = hashlib.sha256()
    count = 0
    for row_number, payload in rows:
        if row_number != count + 1:
            raise ValueError(f"{table}: stored source rows are not contiguous from row 1")
        if isinstance(payload, str):
            payload = json.loads(payload)
        digest.update(canonical_row_json(payload).encode("utf-8"))
        digest.update(b"\n")
        count += 1
    return count, digest.hexdigest()


def load_oulad(raw_dir: str | Path) -> tuple[dict[str, pd.DataFrame], dict]:
    raw_dir = Path(raw_dir)
    frames = {}
    manifest = {"source": "OULAD", "cutoff_day": CUTOFF_DAY, "files": {}}
    for name, columns in REQUIRED.items():
        path = raw_dir / f"{name}.csv"
        if not path.is_file():
            raise FileNotFoundError(path)
        frame = pd.read_csv(path, na_values=["?"])
        missing = set(columns) - set(frame.columns)
        if missing:
            raise ValueError(f"{name}: missing columns {sorted(missing)}")
        frames[name] = frame
        manifest["files"][path.name] = {"sha256": _sha(path), "rows": len(frame)}
    for name, key in (
        ("studentInfo", KEY),
        ("studentRegistration", KEY),
        ("vle", ["id_site"]),
        ("assessments", ["id_assessment"]),
    ):
        if frames[name].duplicated(key).any():
            raise ValueError(f"{name}: duplicate key")
    fingerprint = dataset_fingerprint(
        {name: details["sha256"] for name, details in manifest["files"].items()}
    )
    manifest.update(
        {
            "dataset_sha256": fingerprint,
            "dataset_version": dataset_version(fingerprint),
            "storage": "filesystem",
        }
    )
    return frames, manifest


def load_oulad_postgres(
    database_url: str,
    dataset_version: str | None = None,
    dataset_sha256: str | None = None,
) -> tuple[dict[str, pd.DataFrame], dict]:
    """Load one checksum-versioned OULAD import and verify its stored content.

    Without a selector the most recent import is used; pass ``dataset_version``
    or ``dataset_sha256`` to pin the exact dataset a run must read.
    """
    from sqlalchemy import create_engine, text

    if dataset_version and dataset_sha256:
        raise ValueError("pin either dataset_version or dataset_sha256, not both")
    url = database_url.replace("postgres://", "postgresql+psycopg://", 1).replace(
        "postgresql://", "postgresql+psycopg://", 1
    )
    engine = create_engine(url, pool_pre_ping=True)
    try:
        with engine.connect() as conn:
            clauses = []
            params: dict[str, str] = {}
            if dataset_version:
                clauses.append("dataset_version = :version")
                params["version"] = dataset_version
            if dataset_sha256:
                clauses.append("dataset_sha256 = :hash")
                params["hash"] = dataset_sha256
            selected = conn.execute(
                text(
                    "SELECT dataset_sha256, dataset_version, imported_at, row_count, "
                    "content_sha256, manifest FROM oulad.imports"
                    + (" WHERE " + " OR ".join(clauses) if clauses else "")
                    + " ORDER BY imported_at DESC, dataset_sha256 DESC LIMIT 1"
                ),
                params,
            ).first()
            if selected is None:
                if clauses:
                    raise ValueError("Selected OULAD dataset version is not imported")
                raise ValueError(
                    "No OULAD dataset is imported into PostgreSQL; run import-oulad first"
                )
            stored_hash = selected.dataset_sha256
            stored_manifest = selected.manifest
            if isinstance(stored_manifest, str):
                stored_manifest = json.loads(stored_manifest)
            file_checksums = {
                name: details["sha256"]
                for name, details in stored_manifest.get("files", {}).items()
            }
            recomputed = dataset_fingerprint(file_checksums)
            if recomputed != stored_hash:
                raise ValueError(
                    "Stored OULAD manifest checksums do not match the dataset identity"
                )
            if not selected.content_sha256:
                raise ValueError(
                    "OULAD import predates content checksums; re-run import-oulad to record them"
                )

            frames: dict[str, pd.DataFrame] = {}
            table_rows: dict[str, int] = {}
            table_sha256: dict[str, str] = {}
            for name, columns in REQUIRED.items():
                result = conn.execution_options(stream_results=True).execute(
                    text(
                        "SELECT row_number, payload FROM oulad.source_rows "
                        "WHERE dataset_sha256=:hash AND source_table=:table "
                        "ORDER BY row_number"
                    ),
                    {"hash": stored_hash, "table": name},
                )
                output = StringIO()
                writer = csv.DictWriter(output, fieldnames=columns, extrasaction="ignore")
                writer.writeheader()
                digest = hashlib.sha256()
                count = 0
                expected_row = 1
                for row_number, payload in result:
                    if row_number != expected_row:
                        raise ValueError(
                            f"{name}: stored source rows are not contiguous from row 1"
                        )
                    expected_row += 1
                    count += 1
                    if isinstance(payload, str):
                        payload = json.loads(payload)
                    digest.update(canonical_row_json(payload).encode("utf-8"))
                    digest.update(b"\n")
                    writer.writerow(payload)
                if count == 0:
                    raise ValueError(f"OULAD table {name} is empty in PostgreSQL")
                expected_rows = stored_manifest.get("files", {}).get(name + ".csv", {}).get("rows")
                if expected_rows is not None and expected_rows != count:
                    raise ValueError(f"{name}: stored row count does not match its manifest")
                table_rows[name] = count
                table_sha256[name] = digest.hexdigest()
                output.seek(0)
                frame = pd.read_csv(output, na_values=["?"])
                missing = set(columns) - set(frame.columns)
                if missing:
                    raise ValueError(f"{name}: missing columns {sorted(missing)}")
                frames[name] = frame

            if selected.row_count is not None and selected.row_count != sum(table_rows.values()):
                raise ValueError("OULAD import row count does not match its stored rows")
            if bundle_content_sha256(table_sha256) != selected.content_sha256:
                raise ValueError("OULAD stored content checksum does not match this import")
        for name, key in (
            ("studentInfo", KEY),
            ("studentRegistration", KEY),
            ("vle", ["id_site"]),
            ("assessments", ["id_assessment"]),
        ):
            if frames[name].duplicated(key).any():
                raise ValueError(f"{name}: duplicate key")
        return frames, {
            "source": "OULAD",
            "dataset_sha256": stored_hash,
            "dataset_version": selected.dataset_version,
            "imported_at": selected.imported_at.isoformat(),
            "row_count": sum(table_rows.values()),
            "content_sha256": selected.content_sha256,
            "storage": "postgresql",
            "storage_verified": True,
            "cutoff_day": CUTOFF_DAY,
            "files": stored_manifest.get("files", {}),
        }
    finally:
        engine.dispose()


def build_snapshots(
    frames: dict[str, pd.DataFrame], source_fingerprint: str
) -> tuple[pd.DataFrame, dict]:
    """Match notebook cohort and feature calculations at the day-27 cutoff."""
    info = frames["studentInfo"]
    reg = frames["studentRegistration"]
    valid_reg = reg[reg.date_unregistration.isna() | (reg.date_unregistration > CUTOFF_DAY)]
    cohort = info.merge(
        valid_reg[KEY + ["date_registration"]], on=KEY, how="inner", validate="one_to_one"
    ).copy()
    cohort["target"] = cohort.final_result.isin(["Fail", "Withdrawn"]).astype(int)
    counts = {"cohort_rows": len(cohort)}

    clicks = frames["studentVle"]
    clicks = clicks[clicks.date.between(0, CUTOFF_DAY)].merge(
        frames["vle"][["id_site", "activity_type"]],
        on="id_site",
        how="left",
        validate="many_to_one",
    )
    general = (
        clicks.groupby(KEY)
        .agg(
            vle_total_clicks=("sum_click", "sum"),
            vle_active_days=("date", "nunique"),
            vle_distinct_resources=("id_site", "nunique"),
        )
        .reset_index()
    )
    activity = clicks.pivot_table(
        index=KEY, columns="activity_type", values="sum_click", aggfunc="sum", fill_value=0
    ).reindex(columns=VLE_ACTIVITY_TYPES, fill_value=0)
    activity.columns = [f"vle_click_{name}" for name in activity.columns]
    vle_features = general.merge(activity.reset_index(), on=KEY, how="left", validate="one_to_one")

    submitted = frames["studentAssessment"].merge(
        frames["assessments"][
            ["id_assessment", "code_module", "code_presentation", "date", "assessment_type"]
        ],
        on="id_assessment",
        how="inner",
        validate="many_to_one",
    )
    submitted = submitted[submitted.date_submitted.between(0, CUTOFF_DAY)].copy()
    submitted["days_late"] = submitted.date_submitted - submitted.date
    submitted["safe_score_cma"] = submitted["score"].where(submitted["assessment_type"] == "CMA")
    assessment_features = (
        submitted.groupby(KEY)
        .agg(
            assess_submitted_count=("id_assessment", "count"),
            assess_cma_avg_score=("safe_score_cma", "mean"),
            assess_avg_days_late=("days_late", "mean"),
        )
        .reset_index()
    )

    output = (
        cohort[KEY + ["target", *STATIC_FEATURES]]
        .merge(vle_features, on=KEY, how="left", validate="one_to_one")
        .merge(assessment_features, on=KEY, how="left", validate="one_to_one")
    )
    output[list(VLE_FEATURES) + list(ASSESSMENT_FEATURES)] = output[
        list(VLE_FEATURES) + list(ASSESSMENT_FEATURES)
    ].fillna(0)
    output["cutoff_day"] = CUTOFF_DAY
    output["schema_version"] = FEATURE_SCHEMA_VERSION
    output["snapshot_id"] = (
        output[KEY]
        .astype(str)
        .agg("|".join, axis=1)
        .map(
            lambda key: hashlib.sha256(
                f"{FEATURE_SCHEMA_VERSION}|{source_fingerprint}|{key}".encode()
            ).hexdigest()[:20]
        )
    )
    counts.update(
        {
            "snapshots": len(output),
            "zero_vle_activity": int(output.vle_active_days.eq(0).sum()),
            "assessment_history": len(assessment_features),
            "no_assessment_history": int(output.assess_submitted_count.eq(0).sum()),
            "missing_feature_values": {
                name: int(output[name].isna().sum())
                for name in FEATURES
                if output[name].isna().any()
            },
        }
    )
    return output[
        KEY + ["snapshot_id", "cutoff_day", "schema_version", *FEATURES, "target"]
    ], counts


def prepare(
    raw_dir: str | Path,
    output_dir: str | Path,
    database_url: str | None = None,
    dataset_version: str | None = None,
    dataset_sha256: str | None = None,
) -> tuple[Path, Path]:
    """Build day-27 snapshots from either raw CSVs or one pinned DB import."""
    frames, manifest = (
        load_oulad_postgres(database_url, dataset_version, dataset_sha256)
        if database_url
        else load_oulad(raw_dir)
    )
    source_fingerprint = dataset_fingerprint(
        {name: details["sha256"] for name, details in manifest["files"].items()}
    )
    if manifest.get("dataset_sha256") != source_fingerprint:
        raise ValueError("Loaded OULAD manifest does not match its source checksums")
    snapshots, counts = build_snapshots(frames, source_fingerprint=source_fingerprint)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "features_day27.csv"
    snapshots.to_csv(csv_path, index=False)
    manifest.update(
        {
            "feature_schema_version": FEATURE_SCHEMA_VERSION,
            "source_fingerprint": source_fingerprint,
            "source_dataset_sha256": source_fingerprint,
            "source_dataset_version": manifest.get("dataset_version"),
            "source_imported_at": manifest.get("imported_at"),
            "source_storage": manifest.get("storage"),
            "source_content_verified": bool(manifest.get("storage_verified")),
            "quality": counts,
            "output_sha256": _sha(csv_path),
            "assessment_score_availability_verified": False,
        }
    )
    # Drift monitoring runs on every prepare: one console line, summary in the manifest.
    drift_report_path = write_drift_report(snapshots, output_dir)
    drift_report = json.loads(drift_report_path.read_text(encoding="utf-8"))
    print(format_drift_summary(drift_report))
    manifest["drift_monitoring"] = {
        "status": drift_report["status"],
        "report_file": drift_report_path.name,
        "cohorts": drift_report.get("cohorts", {}),
    }
    manifest_path = output_dir / "data_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return csv_path, manifest_path
