"""Align inference frames with the Kaggle training schema (FR-01, FR-02)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from config.settings import Settings, get_settings

PII_COLUMNS = frozenset(
    {
        "name",
        "full_name",
        "student_name",
        "first_name",
        "last_name",
        "email",
        "email_address",
        "phone",
        "phone_number",
    }
)

ID_COLUMNS = ("student_id", "id_student")


class FeaturePreprocessor:
    """Missing-value fill, encoding, column order, and VLE date-cutoff checks."""

    def __init__(
        self,
        settings: Settings | None = None,
        feature_names: list[str] | None = None,
        feature_names_path: Path | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.feature_names = feature_names or self._load_feature_names(feature_names_path)
        self._pipeline = self._try_load_pipeline()

    def _load_feature_names(self, override: Path | None) -> list[str]:
        path = Path(override) if override is not None else self.settings.resolved_feature_names_path()
        if not path.exists():
            raise FileNotFoundError(
                f"Feature-order file not found at {path}. "
                "Export feature_names.json from the Kaggle training notebook into models/."
            )
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, dict) and "feature_names" in payload:
            names = payload["feature_names"]
        else:
            names = payload
        if not isinstance(names, list) or not all(isinstance(item, str) for item in names):
            raise ValueError("feature_names.json must be a JSON list of strings.")
        return names

    def _try_load_pipeline(self) -> Any | None:
        path = self.settings.resolved_preprocessor_path()
        if not path.exists():
            return None
        import joblib

        return joblib.load(path)

    def extract_student_ids(self, frame: pd.DataFrame) -> list[str]:
        """Return opaque student identifiers; synthesize row indexes if absent."""
        for column in ID_COLUMNS:
            if column in frame.columns:
                return [str(value) for value in frame[column].tolist()]
        return [str(i) for i in range(len(frame))]

    def transform(self, frame: pd.DataFrame) -> pd.DataFrame:
        """Return a numeric matrix whose columns match the training feature order."""
        working = frame.copy()
        self._enforce_vle_cutoff(working)
        working = self._drop_pii(working)

        if self._pipeline is not None:
            transformed = self._pipeline.transform(working)
            return self._frame_from_pipeline(transformed)

        encoded = self._encode_categoricals(working)
        aligned = self._align_columns(encoded)
        return aligned.apply(pd.to_numeric, errors="coerce").fillna(0.0)

    def _enforce_vle_cutoff(self, frame: pd.DataFrame) -> None:
        """Reject raw VLE logs that include activity after the training cutoff (FR-01/FR-02)."""
        if "date" not in frame.columns:
            return
        cutoff = self.settings.vle_date_cutoff
        dates = pd.to_numeric(frame["date"], errors="coerce")
        if dates.isna().all():
            raise ValueError("Column 'date' is present but contains no numeric VLE dates.")
        if (dates > cutoff).any():
            max_date = int(dates.max())
            raise ValueError(
                f"VLE log dates exceed the allowed cutoff date <= {cutoff} "
                f"(observed max={max_date}). Filter raw clicks before inference (FR-01/FR-02)."
            )

    @staticmethod
    def _drop_pii(frame: pd.DataFrame) -> pd.DataFrame:
        drop_cols = [col for col in frame.columns if col.lower() in PII_COLUMNS]
        if drop_cols:
            return frame.drop(columns=drop_cols)
        return frame

    def _encode_categoricals(self, frame: pd.DataFrame) -> pd.DataFrame:
        """One-hot encode object columns using training dummy names when possible."""
        working = frame.copy()
        object_cols = [c for c in working.columns if working[c].dtype == "object" and c not in ID_COLUMNS]
        if not object_cols:
            return working

        dummies = pd.get_dummies(working[object_cols], prefix=object_cols, prefix_sep="_")
        working = working.drop(columns=object_cols)
        return pd.concat([working, dummies], axis=1)

    def _align_columns(self, frame: pd.DataFrame) -> pd.DataFrame:
        numeric_source = frame.drop(columns=[c for c in ID_COLUMNS if c in frame.columns], errors="ignore")
        aligned = pd.DataFrame(index=numeric_source.index)
        for name in self.feature_names:
            if name in numeric_source.columns:
                aligned[name] = numeric_source[name]
            else:
                aligned[name] = 0.0
        return aligned

    def _frame_from_pipeline(self, transformed: Any) -> pd.DataFrame:
        array = np.asarray(transformed, dtype=float)
        if array.ndim != 2:
            raise ValueError("Preprocessor pipeline must return a 2D array.")
        if array.shape[1] != len(self.feature_names):
            raise ValueError(
                f"Pipeline output has {array.shape[1]} columns; "
                f"feature_names.json has {len(self.feature_names)}."
            )
        return pd.DataFrame(array, columns=self.feature_names)

    @property
    def expected_columns(self) -> list[str]:
        return list(self.feature_names)
