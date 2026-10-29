"""Shared fixtures for LearnGuard unit tests."""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
import pytest

from config.settings import Settings, get_settings
from src.core.database import init_db, reset_engine


FEATURE_NAMES = [
    "num_of_prev_attempts",
    "studied_credits",
    "sum_click",
    "avg_score",
    "late_submit_ratio",
]


@pytest.fixture()
def tmp_settings(tmp_path: Path) -> Settings:
    get_settings.cache_clear()
    reset_engine()

    feature_path = tmp_path / "feature_names.json"
    feature_path.write_text(json.dumps(FEATURE_NAMES), encoding="utf-8")

    rng = np.random.default_rng(42)
    x = pd.DataFrame(rng.normal(size=(80, len(FEATURE_NAMES))), columns=FEATURE_NAMES)
    y = (x["avg_score"] + 0.4 * x["late_submit_ratio"] - 0.3 * x["sum_click"] > 0).astype(int)
    model = lgb.LGBMClassifier(n_estimators=20, max_depth=3, verbose=-1)
    model.fit(x, y)
    model_path = tmp_path / "lgb_model.pkl"
    joblib.dump(model, model_path)

    settings = Settings(
        database_url=f"sqlite:///{(tmp_path / 'learn_guard.db').as_posix()}",
        model_path=model_path,
        feature_names_path=feature_path,
        openai_api_key="",
        gemini_api_key="",
        llm_provider="openai",
        risk_threshold=0.0,
    )
    init_db(settings)
    yield settings
    reset_engine()
    get_settings.cache_clear()
