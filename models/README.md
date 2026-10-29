# Pre-trained artifacts

Copy the Kaggle-trained LightGBM model here:

- `lgb_model.pkl` — `joblib.dump` of `lightgbm.LGBMClassifier` or a pickled Booster
- `feature_names.json` — exact training column order (already stubbed with an OULAD-style schema)
- `preprocessor.pkl` — optional fitted sklearn pipeline

The application is inference-only. Training stays on Kaggle.
