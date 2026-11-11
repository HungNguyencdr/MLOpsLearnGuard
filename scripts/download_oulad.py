"""Download the public UCI OULAD archive and extract only required CSV files."""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import urllib.request
import zipfile
from pathlib import Path

URL = "https://archive.ics.uci.edu/static/public/349/open%2Buniversity%2Blearning%2Banalytics%2Bdataset.zip"
FILES = {
    "studentInfo.csv",
    "studentRegistration.csv",
    "studentVle.csv",
    "vle.csv",
    "studentAssessment.csv",
    "assessments.csv",
    "courses.csv",
}
RAW = Path("data/raw")


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    archive = RAW / "oulad-uci-349.zip"
    if not archive.exists():
        temporary = archive.with_suffix(".part")
        with urllib.request.urlopen(URL, timeout=120) as response, temporary.open("wb") as output:
            shutil.copyfileobj(response, output)
        temporary.replace(archive)
    found = set()

    def extract(source: zipfile.ZipFile) -> None:
        for member in source.infolist():
            name = Path(member.filename).name
            if name in FILES and name not in found:
                target = RAW / name
                with source.open(member) as incoming, target.open("wb") as outgoing:
                    shutil.copyfileobj(incoming, outgoing)
                found.add(name)
            elif name.lower().endswith(".zip"):
                with (
                    source.open(member) as nested_stream,
                    zipfile.ZipFile(io.BytesIO(nested_stream.read())) as nested,
                ):
                    extract(nested)

    with zipfile.ZipFile(archive) as source:
        extract(source)
    if found != FILES:
        raise ValueError(f"archive missing {sorted(FILES - found)}")
    manifest = {
        "source": URL,
        "citation": "Kuzilek et al. (2015), UCI DOI 10.24432/C5KK69",
        "license": "CC BY 4.0",
        "archive_sha256": digest(archive),
        "files": {name: digest(RAW / name) for name in sorted(FILES)},
    }
    (RAW / "source_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
