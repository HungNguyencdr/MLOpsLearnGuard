"""Load Kaggle-trained LightGBM artifacts and score P(Risk)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from config.settings import Settings, get_settings

_MISSING_MODEL_HELP = """
LightGBM artifact not found at:
  {path}

Setup:
  1. Export the trained model from the Kaggle notebook (joblib dump of LGBMClassifier
     or LightGBM Booster.save_model / pickle).
  2. Place it at models/lgb_model.pkl (or set MODEL_PATH in .env).
  3. Place the exact training column order at models/feature_names.json.
  4. Optionally place a fitted scaler/encoder pipeline at models/preprocessor.pkl.
""".strip()


class ModelLoader:
    """Loads a pre-trained LightGBM model and returns binary risk probabilities."""

    def __init__(self, settings: Settings | None = None, model_path: Path | None = None) -> None:
        self.settings = settings or get_settings()
        self.model_path = Path(model_path) if model_path is not None else self.settings.resolved_model_path()
        self.model: Any = self._load_model()

    def _load_model(self) -> Any:
        if not self.model_path.exists():
            raise FileNotFoundError(_MISSING_MODEL_HELP.format(path=self.model_path))

        suffix = self.model_path.suffix.lower()
        if suffix in {".txt", ".lgb"}:
            import lightgbm as lgb

            return lgb.Booster(model_file=str(self.model_path))

        try:
            return joblib.load(self.model_path)
        except Exception:
            # Some Kaggle exports are pickled boosters rather than joblib dumps.
            import pickle

            with self.model_path.open("rb") as handle:
                return pickle.load(handle)

    def predict_risk(self, features: pd.DataFrame) -> np.ndarray:
        """Return P(Risk) for each row in `features` (FR-03)."""
        if features.empty:
            return np.array([], dtype=float)

        matrix = features.to_numpy(dtype=float)
        model = self.model

        if hasattr(model, "predict_proba"):
            proba = model.predict_proba(features)
            return np.asarray(proba[:, 1], dtype=float)

        if hasattr(model, "predict"):
            raw = np.asarray(model.predict(matrix), dtype=float)
            if raw.ndim == 2:
                return raw[:, 1] if raw.shape[1] > 1 else raw[:, 0]
            return raw

        raise TypeError(f"Unsupported model type for inference: {type(model)!r}")

    def booster(self) -> Any:
        """Return the underlying LightGBM Booster when available (for TreeSHAP)."""
        model = self.model
        if hasattr(model, "booster_"):
            return model.booster_
        return model
