# LearnGuard

Student Success Early-Warning Assistant — a local **inference and decision-support** engine. Training and heavy feature engineering stay on Kaggle. This app loads pre-trained LightGBM artifacts, scores `P(Risk)`, explains flags with TreeSHAP, drafts an advisor brief (LLM or rule-based fallback), and records human review in an audit log.

## Architecture

```
Inference CSV → Feature Preprocessor → LightGBM → TreeSHAP
        → Orchestrator → LLM Advisor Brief (or rule-based fallback)
        → Streamlit dashboard → HITL Approve / Edit / Reject
        → Audit Logging Engine → System DB
```

Risk gate (default): **P(Risk) ≥ 0.65**. Raw VLE logs with a `date` column are rejected if any event is after **date 27**.

Advisor briefs never send student names or emails to external LLMs — only opaque `student_id`, scores, SHAP drivers, and non-PII signals.

## Setup

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Place Kaggle artifacts in `models/`:

- `lgb_model.pkl` — trained LightGBM classifier or Booster
- `feature_names.json` — exact training column order (sample schema is already committed)
- `preprocessor.pkl` — optional fitted sklearn pipeline

## Run

```bash
streamlit run app.py
```

Use `data/processed/sample_features.csv` or upload a processed feature CSV that matches `models/feature_names.json`.

## Tests

```bash
pytest
```

## Configuration

See `.env.example`. Notable keys:

| Variable | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | SQLite `./data/learn_guard.db` | System DB (SQLite or PostgreSQL) |
| `RISK_THRESHOLD` | `0.65` | Queue inclusion cutoff |
| `VLE_DATE_CUTOFF` | `27` | Inclusive max VLE relative date |
| `OPENAI_API_KEY` / `GEMINI_API_KEY` | empty | If missing or invalid, FR-08 fallback brief is used |
| `MODEL_PATH` | `models/lgb_model.pkl` | Kaggle artifact |
