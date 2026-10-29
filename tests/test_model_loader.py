"""Tests for LightGBM artifact loading and P(Risk) inference."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from config.settings import Settings
from src.ml.model_loader import ModelLoader
from src.ml.preprocessor import FeaturePreprocessor
from tests.conftest import FEATURE_NAMES


def test_missing_model_file_raises_setup_instructions(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.pkl"
    settings = Settings(model_path=missing, openai_api_key="")
    with pytest.raises(FileNotFoundError, match="Place it at models/lgb_model.pkl") as exc:
        ModelLoader(settings=settings, model_path=missing)
    assert "Kaggle" in str(exc.value)
    assert str(missing) in str(exc.value)


def test_predict_risk_returns_probabilities(tmp_settings: Settings) -> None:
    loader = ModelLoader(settings=tmp_settings)
    frame = pd.DataFrame(
        [[0.0, 60.0, 100.0, 40.0, 0.8]],
        columns=FEATURE_NAMES,
    )
    scores = loader.predict_risk(frame)
    assert scores.shape == (1,)
    assert 0.0 <= float(scores[0]) <= 1.0


def test_preprocessor_rejects_vle_dates_after_cutoff(tmp_settings: Settings) -> None:
    preprocessor = FeaturePreprocessor(settings=tmp_settings)
    raw = pd.DataFrame({"student_id": ["1"], "date": [28], "sum_click": [3]})
    with pytest.raises(ValueError, match="date <= 27"):
        preprocessor.transform(raw)
