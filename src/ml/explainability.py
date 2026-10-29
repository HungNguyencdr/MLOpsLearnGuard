"""Local TreeSHAP explanations for LightGBM risk scores (FR-05)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import shap

from src.ml.model_loader import ModelLoader

TOP_K_FEATURES = 3


class SHAPExplainerEngine:
    """Wraps shap.TreeExplainer around the loaded LightGBM artifact."""

    def __init__(self, model_loader: ModelLoader) -> None:
        self.model_loader = model_loader
        self.explainer = shap.TreeExplainer(model_loader.booster())

    def explain(
        self,
        features: pd.DataFrame,
        risk_scores: np.ndarray,
        student_ids: list[str],
        top_k: int = TOP_K_FEATURES,
    ) -> list[dict[str, Any]]:
        """Return per-student payloads with Top-K SHAP feature contributions."""
        if len(student_ids) != len(features):
            raise ValueError("student_ids length must match the feature matrix.")
        shap_values = self._compute_shap(features)
        payloads: list[dict[str, Any]] = []
        for index, student_id in enumerate(student_ids):
            row_values = np.asarray(shap_values[index], dtype=float)
            payloads.append(
                {
                    "student_id": student_id,
                    "risk_score": float(risk_scores[index]),
                    "top_shap_features": self._top_features(features, row_values, index, top_k),
                }
            )
        return payloads

    def explain_one(
        self,
        student_id: str,
        features: pd.DataFrame,
        risk_score: float,
        top_k: int = TOP_K_FEATURES,
    ) -> dict[str, Any]:
        """Explain a single student row."""
        return self.explain(features, np.array([risk_score], dtype=float), [student_id], top_k=top_k)[0]

    def _compute_shap(self, features: pd.DataFrame) -> np.ndarray:
        raw = self.explainer.shap_values(features)
        values = raw[1] if isinstance(raw, list) and len(raw) == 2 else raw
        array = np.asarray(values, dtype=float)
        if array.ndim == 3:
            array = array[:, :, 1]
        return array

    @staticmethod
    def _top_features(
        features: pd.DataFrame,
        shap_row: np.ndarray,
        row_index: int,
        top_k: int,
    ) -> dict[str, dict[str, float]]:
        order = np.argsort(np.abs(shap_row))[::-1][:top_k]
        ranked: dict[str, dict[str, float]] = {}
        for rank, feature_index in enumerate(order, start=1):
            name = str(features.columns[feature_index])
            ranked[name] = {
                "rank": float(rank),
                "shap_value": float(shap_row[feature_index]),
                "feature_value": float(features.iloc[row_index, feature_index]),
            }
        return ranked
