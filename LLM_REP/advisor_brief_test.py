"""Generate Advisor Briefs from the real Docker OULAD sample JSON."""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from dotenv import load_dotenv
from tqdm import tqdm

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from learnguard.advisor import configured_provider, context_from_prediction, generate_brief
from learnguard.contracts import FEATURE_SCHEMA_VERSION

SUPPORTED_PROVIDERS = {"none", "openai", "gemini", "claude", "opensource"}
PROVIDER_ALIASES = {"open_source": "opensource"}


def _canonical_provider(value: str) -> str:
    provider = value.strip().lower()
    provider = PROVIDER_ALIASES.get(provider, provider)
    if provider not in SUPPORTED_PROVIDERS:
        raise ValueError(
            f"unsupported provider {value!r}; choose from "
            f"{', '.join(sorted(SUPPORTED_PROVIDERS))} or open_source"
        )
    return provider


def _normalize_host_ollama_url() -> bool:
    if platform.system() != "Windows":
        return False
    configured_url = os.getenv("LEARNGUARD_OPENSOURCE_BASE_URL") or os.getenv(
        "LEARNGUARD_LLM_BASE_URL"
    )
    if not configured_url:
        return False
    parsed = urlsplit(configured_url)
    if parsed.hostname != "host.docker.internal":
        return False

    user_info = parsed.netloc.rsplit("@", 1)[0] + "@" if "@" in parsed.netloc else ""
    port = f":{parsed.port}" if parsed.port else ""
    os.environ["LEARNGUARD_OPENSOURCE_BASE_URL"] = urlunsplit(
        parsed._replace(netloc=f"{user_info}127.0.0.1{port}")
    )
    return True


def _load_students(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"cannot read student input JSON: {path}") from exc
    if not isinstance(payload, dict) or payload.get("real_student_records") is not True:
        raise ValueError("input must be the real Docker export from random_student.py")
    run = payload.get("run")
    students = payload.get("students")
    if (
        not isinstance(run, dict)
        or run.get("feature_schema_version") != FEATURE_SCHEMA_VERSION
        or not isinstance(students, list)
        or not students
    ):
        raise ValueError("input does not match the current prediction schema")

    seen_case_ids: set[str] = set()
    seen_students: set[str] = set()
    for item in students:
        if not isinstance(item, dict):
            raise TypeError("student record must be an object")
        case_id = item.get("case_id")
        student_key = item.get("student_key")
        prediction = item.get("prediction")
        if (
            not isinstance(case_id, str)
            or not isinstance(student_key, dict)
            or not isinstance(prediction, dict)
            or case_id in seen_case_ids
        ):
            raise ValueError("student record is missing a unique case ID or prediction")
        if student_key != prediction.get("student_key"):
            raise ValueError(f"{case_id}: exported student key differs from prediction")
        if student_key.get("id_student") in seen_students:
            raise ValueError("input contains duplicate student IDs")
        if item.get("risk_band") not in {"above_threshold", "below_threshold"}:
            raise ValueError(f"{case_id}: unsupported risk band")
        context_from_prediction(prediction)
        seen_case_ids.add(case_id)
        seen_students.add(student_key["id_student"])
    return payload, students


def _generate_briefs(
    students: list[dict[str, Any]], provider: Any
) -> list[dict[str, Any]]:
    briefs = []
    for item in tqdm(students, desc="Generating Advisor Briefs", unit="student"):
        prediction = item["prediction"]
        brief = generate_brief(prediction, provider=provider)
        brief_payload = asdict(brief)
        briefs.append(
            {
                "case_id": item["case_id"],
                "risk_band": item["risk_band"],
                "student_key": item["student_key"],
                "risk_score": prediction["risk_score"],
                "threshold": prediction["threshold"],
                "provider_model": brief.provider_model,
                "brief": brief_payload,
            }
        )
    return briefs


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    load_dotenv(ROOT / ".env")
    parser = argparse.ArgumentParser(
        description="Generate Advisor Briefs from random_student.py's Docker export."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=ROOT / "LLM_REP" / "random_students_oulad.json",
    )
    parser.add_argument(
        "--provider",
        help="none, openai, gemini, claude, opensource (or open_source); defaults to .env",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / "LLM_REP" / "output",
    )
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    provider_name = _canonical_provider(
        args.provider or os.getenv("LEARNGUARD_LLM_PROVIDER", "none")
    )
    input_path = args.input if args.input.is_absolute() else ROOT / args.input
    output_dir = args.output_dir if args.output_dir.is_absolute() else ROOT / args.output_dir
    brief_path = output_dir / f"advisor_briefs_{provider_name}.json"
    metadata_path = output_dir / f"advisor_briefs_{provider_name}_metadata.json"
    output_paths = (brief_path, metadata_path)
    existing = [path for path in output_paths if path.exists()]
    if existing and not args.overwrite:
        parser.error(
            "output already exists; pass --overwrite to replace: "
            + ", ".join(str(path) for path in existing)
        )

    try:
        source, students = _load_students(input_path)
    except (OSError, RuntimeError, ValueError, TypeError) as exc:
        parser.error(str(exc))

    os.environ["LEARNGUARD_LLM_PROVIDER"] = provider_name
    if provider_name == "opensource" and _normalize_host_ollama_url():
        print("Using 127.0.0.1 for the host-side Ollama endpoint.")
    provider = configured_provider()
    briefs = _generate_briefs(students, provider)
    fallback_count = sum(
        record["brief"]["generation_method"] != "llm" for record in briefs
    )
    fallback_reasons = Counter(
        record["brief"]["validation_status"]
        for record in briefs
        if record["brief"]["generation_method"] != "llm"
    )
    _write_json(
        brief_path,
        {
            "provider": provider_name,
            "source": source["source"],
            "run": source["run"],
            "count": len(briefs),
            "briefs": briefs,
        },
    )
    _write_json(
        metadata_path,
        {
            "provider": provider_name,
            "provider_model": next(
                (record["brief"]["provider_model"] for record in briefs
                 if record["brief"]["provider_model"]),
                None,
            ),
            "generated_cases": len(briefs),
            "fallback_cases": fallback_count,
            "fallback_reasons": dict(fallback_reasons),
            "cases": [
                {
                    "case_id": record["case_id"],
                    "status": record["brief"]["status"],
                    "generation_method": record["brief"]["generation_method"],
                    "validation_status": record["brief"]["validation_status"],
                    "latency_ms": record["brief"]["latency_ms"],
                }
                for record in briefs
            ],
        },
    )
    print(f"Advisor briefs: {brief_path}")
    print(f"Generation metadata: {metadata_path}")
    print(f"Fallback briefs: {fallback_count}/{len(briefs)}")
    if fallback_reasons:
        print(f"Fallback reasons: {dict(fallback_reasons)}")


if __name__ == "__main__":
    main()
