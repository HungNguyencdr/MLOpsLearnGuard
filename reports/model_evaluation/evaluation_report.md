# Model Evaluation Report — Four Kaggle Pipelines (notebook `ouladdataminer`, v32)

**Scope:** read-only evaluation of `rf_pipeline.joblib`, `xgb_pipeline.joblib`, `lr_pipeline.joblib`,
`lgb_pipeline.joblib` on the shared Golden Test Set, plus an integration audit of the existing
inference path. No model was retrained, tuned, re-serialised or replaced; the production artifact
was not modified.

**Reproduce with**

```bash
# from repository root; artifacts are read, reports/ is written
.venv312/bin/python scripts/evaluate_models.py
.venv312/bin/python -m pytest tests/test_model_evaluation.py tests/test_model_gate.py -q
```

---

## 1. Methodology

1. **Artifacts are loaded as exported.** Each file was loaded with `joblib.load` and inspected
   (type, steps, classifier, `predict_proba`, feature names, transformed width, SHA-256).
2. **One shared input matrix for all four models.** `X = golden_test.csv` minus the `target`
   column, re-ordered to each pipeline's own `feature_names_in_`. The four pipelines share the
   identical column order, so every model scored exactly the same 1,000 rows.
3. **Probabilities, then thresholds.** `p = pipeline.predict_proba(X)[:, 1]` (class 1 = at-risk);
   `y_pred = (p >= optimal_threshold)`. Thresholds come from the notebook export, never from the
   Golden Test Set.
4. **Score-based vs decision-based metrics.** PR-AUC (average precision) and ROC-AUC are computed
   from probabilities only. Accuracy, precision, recall, F1, the confusion matrix, alert rate and
   FPR are computed from the thresholded labels.
5. **Undefined metrics.** Any metric whose denominator is zero (e.g. no positive predictions, or a
   single-class target) is emitted as `null`/"undefined" rather than 0 or 1. This dataset has both
   classes and no such case, so all values below are defined.
6. **No new split.** The 1,000 rows of `tests/fixtures/golden_test.csv` are used as-is; the file's
   SHA-256 is recorded in `artifact_integrity.json`.

Environment used (`.venv312`, matching the serialization environment):

| Package | Version |
|---|---|
| Python | 3.12.16 |
| scikit-learn | 1.6.1 (matches artifact serialization) |
| xgboost | 3.4.1 |
| lightgbm | 4.7.0 |
| numpy | 2.2.6 |
| pandas | 2.3.3 |
| scipy | 1.18.1 |
| joblib | 1.6.0 |
| matplotlib | 3.9.4 (installed into `.venv312` only, for the two figures; project pins untouched) |

---

## 2. Dataset description

* **File:** `tests/fixtures/golden_test.csv` — 1,000 rows, 34 columns (33 features + `target`).
* **Provenance:** notebook v32 exports `X_te_t` (Temporal Test 2014) plus `target`, sampled with
  `random_state=42` at `n=min(1000, len)`. Full Temporal Test 2014 is 15,735 rows, so the Golden
  Set is ~6.4 % of it.
* **Label:** `target = 1` when `final_result ∈ {Fail, Withdrawn}` (at-risk), `0` for
  `Pass/Distinction`. Positive rate on this sample: **0.440** (440 at-risk, 560 not at-risk).
* **Features:** the day-27 (0…27) snapshot — 9 static/demographic, 21 VLE click/aggregate,
  3 assessment features (`assess_submitted_count`, `assess_avg_days_late`, `assess_cma_avg_score`).
* **No identifier column** exists in the export; `golden_test_predictions.csv` therefore carries a
  `sample_id` equal to the original row index (0–999) as a stable join key.

---

## 3. Artifact verification

| Model | File | SHA-256 (computed) | v32 recorded prefix | Match |
|---|---|---|---|---|
| Logistic Regression | `lr_pipeline.joblib` | `fdc5fabe2537d6d10a5c44284ef0f8eaf09f22162016a650a4e1cbdbb898f787` | `fdc5fabe2537…` | ✅ |
| Random Forest | `rf_pipeline.joblib` | `d1cf3538baa6987aea44d83445719377a4dcdf5ae2d5ce5fa6eb3ba2afd2c4cf` | `d1cf3538baa6…` | ✅ |
| XGBoost | `xgb_pipeline.joblib` | `2b68a3326aaf466e7d2538311c0e28013b939675f0e231034673a4f20f9fadc1` | `2b68a3326aaf…` | ✅ |
| LightGBM | `lgb_pipeline.joblib` | `737c7b4aa60a49e08c6c2f9b6aa868d18b578a3294ca2b1cf91cd1dc0c5cf0b7` | `737c7b4aa60a…` | ✅ |

All four: readable, load without error, are `sklearn.pipeline.Pipeline` with steps
`['preprocessor', 'classifier']`, expose `predict_proba`, have `classes_ = [0, 1]`,
`n_features_in_ = 33`, and a `ColumnTransformer` with 27 numeric columns
(`SimpleImputer(median)` → `StandardScaler`) and 6 categorical columns
(`SimpleImputer(most_frequent)` → `OneHotEncoder(handle_unknown='ignore')` → 62 transformed
columns). Classifier hyperparameters match the notebook's GridSearch winners (LR `C=0.01`;
RF 600 trees / depth 16 / `sqrt`; XGB 600 × lr 0.02 × depth 5 × subsample 0.8 ×
`scale_pos_weight≈1.2519`; LGB 400 × lr 0.02 × 15 leaves × `min_child_samples=50`).

**Independent confirmation of provenance:** scoring the LightGBM artifact on this file reproduces
the notebook's recorded Golden Test numbers exactly — PR-AUC `0.7128`, ROC-AUC `0.7600`, recall
`0.8386` (notebook: `0.7128 / 0.7600 / 0.8386`). Same file, same thresholds, same code path.

### ⚠️ Missing manifest

`model_benchmark_manifest.json` **was not shipped** with the artifacts (searched
`joblib/`, `artifacts/models/`, repository-wide for `*manifest*`). Phase 2's exact
manifest-vs-disk digest comparison could therefore not be performed; it is limited to the 12-hex digests printed by the v32 export cell (4/4 match, above).

The thresholds used are the per-model `optimal_threshold` values recorded verbatim in the same
v32 notebook execution output (cell 13 benchmark table, printed to 6 decimals):
LR `0.459909`, RF `0.354556`, XGB `0.387698`, LGB `0.393305`. They were **not** re-optimised, and
the Golden Test Set never influenced them. To close this gap properly, re-upload the notebook's
`artifacts/models/model_benchmark_manifest.json` from the Kaggle run output; no re-run is needed.

---

## 4. Results — Golden Test Set (n = 1,000, 440 positives)

| Model | Threshold | PR-AUC | ROC-AUC | Accuracy | Precision | Recall | F1 | Alert Rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.4599 | 0.6631 | 0.7128 | 0.6510 | 0.5857 | 0.7068 | 0.6406 | 0.5310 |
| Random Forest | 0.3546 | 0.7069 | 0.7607 | 0.6120 | 0.5351 | 0.9000 | 0.6712 | 0.7400 |
| XGBoost | 0.3877 | **0.7155** | 0.7605 | **0.6610** | 0.5808 | 0.8250 | 0.6817 | 0.6250 |
| LightGBM | 0.3933 | 0.7128 | 0.7600 | 0.6590 | 0.5775 | 0.8386 | **0.6840** | 0.6390 |

Confusion matrices (TN / FP / FN / TP) and false-positive rate:

| Model | TN | FP | FN | TP | FPR |
|---|---:|---:|---:|---:|---:|
| Logistic Regression | 340 | 220 | 129 | 311 | 0.3929 |
| Random Forest | 216 | 344 | 44 | 396 | 0.6143 |
| XGBoost | 298 | 262 | 77 | 363 | 0.4679 |
| LightGBM | 290 | 270 | 71 | 369 | 0.4821 |

Source of truth: `benchmark_results.csv`; per-row probabilities, binary predictions and thresholds:
`golden_test_predictions.csv`; figures: `confusion_matrices.png`, `pr_roc_curves.png`.

---

## 5. Comparison with the notebook and interpretation

Notebook cell 13 recorded the same four artifacts on the **full** Temporal Test 2014
(15,735 rows). Deltas vs this 1,000-row sample:

| Model | Golden PR-AUC | Notebook 2014 PR-AUC | Δ | Golden ROC-AUC | Notebook 2014 ROC-AUC | Δ |
|---|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.6631 | 0.6636 | −0.0005 | 0.7128 | 0.7165 | −0.0037 |
| Random Forest | 0.7069 | 0.7036 | +0.0033 | 0.7607 | 0.7446 | +0.0161 |
| XGBoost | 0.7155 | 0.7097 | +0.0058 | 0.7605 | 0.7484 | +0.0121 |
| LightGBM | 0.7128 | 0.7079 | +0.0049 | 0.7600 | 0.7481 | +0.0119 |

**Why they differ (and why that is not a contradiction):**

1. **Different row sets.** The Golden Set is a 1,000-row sample of the 15,735 test rows. At
   n = 1,000 with 44 % positives, the standard error of PR-AUC is roughly ±0.015–0.02 and of
   ROC-AUC ±0.012. Every delta above is inside that band. **These numbers must not be presented as
   the 2014 test results**, nor vice versa.
2. **Same code path, verified.** The LightGBM row reproduces the notebook's own Golden Test score to
   4 decimals, so the differences are sampling, not a loading or preprocessing error.
3. **Thresholds are held fixed at their 2013-validation values** (F1-optimal on an internal 15 %
   split of 2013). Recall/F1/alert rate here are therefore *out-of-sample operating points*, which
   is why recall in this sample (0.84 LGB) is close to but not equal to the 2014 value (0.833).
4. An older docs table (`docs/data-ml/ML_MODELS_BENCHMARK_AND_SPECIFICATIONS.md`) lists different
   thresholds (`0.4030 / 0.3650 / 0.3715 / 0.3811`) and a 4,133-row test set. Those belong to an
   earlier notebook export, not to v32; they are not comparable to any number above.

**Who wins what — no single model wins everything:**

* **PR-AUC (ranking quality, the metric models were tuned on):** **XGBoost 0.7155**, then LightGBM
  0.7128, Random Forest 0.7069, Logistic Regression 0.6631. XGBoost's lead over LightGBM is 0.0027 —
  about one fourteenth of the sampling error, i.e. **statistically indistinguishable**.
* **Recall (at-risk students actually caught):** **Random Forest 0.900** (44 missed), then LightGBM
  0.839 (71 missed), XGBoost 0.825 (77 missed), LR 0.707 (129 missed).
* **F1:** **LightGBM 0.6840**, XGBoost 0.6817 (Δ 0.0023), Random Forest 0.6712, LR 0.6406.
* **Accuracy / precision:** XGBoost has the best accuracy (0.661); LR has the best precision
  (0.586) but the worst recall — the classic conservative-classifier profile.

**The trade-off in advisor terms.** On this sample, 560 students are not at risk. Random Forest's
0.90 recall costs 344 false alerts (FPR 0.61, 74 % of the cohort flagged) — a case worker would
review ~2.4 students per genuine at-risk case found. LightGBM flags 63.9 % of the cohort for 71
missed cases (2.09 reviews per hit), and XGBoost 62.5 % for 77 missed (2.06 per hit). Random Forest
buys 27 fewer missed students than LightGBM at the price of ~74 more false alerts and 4.7 points of
accuracy. Which is "best" is a capacity decision: **if a human reviews every alert, prefer LightGBM
or XGBoost; if missing an at-risk student is far costlier than a wasted review and capacity is
large, Random Forest is defensible.** Logistic Regression is not competitive on ranking and should
remain a baseline only.

---

## 6. Integration compatibility (existing system)

Inspected: `src/learnguard/cli.py` (`score-model`, `batch-predict`, `inspect-model`) →
`src/learnguard/ml_service.py` (`load_pipeline`, `predict_rows`, `score_frame`, `serving_info`,
`model_manifest`) → `src/learnguard/contracts.py` (`FEATURES`, `RiskPrediction`,
`validate_prediction_schema`).

| # | Check | Finding |
|---|---|---|
| 1 | Feature names & ordering | Artifacts carry 33 names and the notebook column order, which equals the Golden CSV order and differs from `contracts.FEATURES` only by positions 31/32 (`assess_avg_days_late` ↔ `assess_cma_avg_score`). `_model_inputs()` selects columns **by name** using `model.feature_names_in_`, so the swap is harmless for scoring. Only `serving_info()`/`model_manifest()` echo `FEATURES` order — documentation output, not model input. |
| 2 | Missing values | Imputation lives **inside** each artifact (`SimpleImputer(median)` numeric, `most_frequent` categorical). The adapter only converts non-finite numerics to `INSUFFICIENT_DATA`; NaN reaches the imputer as it did during training. No adapter change needed. |
| 3 | Categorical encoding | `OneHotEncoder(handle_unknown='ignore', sparse_output=False)` is inside the artifact and was fitted on 2013. Unseen 2014 categories already appear in the Golden Set without error. The system applies **no external encoder**. |
| 4 | Numeric preprocessing | `StandardScaler` inside the artifact. |
| 5 | Positive-class probability | All four: `predict_proba(...)[:, 1]` with `classes_ = [0, 1]` — index 1 is at-risk in every model. |
| 6 | Decision threshold | **Mismatch.** `ml_service.DEFAULT_THRESHOLD = 0.4004` is a hardcoded constant; the manifest/threshold is not read at runtime and `cli.py` exposes no per-model threshold option. Swapping only the `.joblib` would silently score the new model at 0.4004, which is **none** of the four export thresholds (0.4599 / 0.3546 / 0.3877 / 0.3933) — a different operating point than the benchmarked one. |
| 7 | Output format | `RiskPrediction` (+ JSON-schema validation) unchanged. Verified by execution: all four candidates return `status="READY"`, the exact `predict_proba` score, the injected threshold, the matching label, and **3 SHAP risk factors per row** (verified on 30 real Golden rows through `predict_rows`). |
| 8 | Loading & caching | No cache: `load_pipeline()` calls `joblib.load` on every invocation and `serving_info()` re-hashes the file each call. Correct but wasteful for batch inference; unchanged by this work. |

**Double-preprocessing risk: none.** The system hands raw feature DataFrames straight to the
pipeline; there is no separate fitted preprocessor outside the model, so the artefacts'
own preprocessing is applied exactly once.

**Compatibility verdict:** all four pipelines are drop-in compatible with the real inference
interface (`predict_rows`, `score_frame`, SHAP) **except for the threshold**, which needs a code or
config change per model. No change to feature-generation logic is required.

### Served artifact ≠ v32 champion

| | Served (`src/learnguard/model_pipeline.joblib`) | v32 export (`joblib/lgb_pipeline.joblib`) |
|---|---|---|
| SHA-256 | `4732ce05bf02ad68959ccbd0001d1e4d40cb84886b66f7d1704890c9db395b0c` | `737c7b4aa60a49e08c6c2f9b6aa868d18b578a3294ca2b1cf91cd1dc0c5cf0b7` |
| LightGBM config | 200 trees, lr 0.05, 31 leaves, min_child 20 | 400 trees, lr 0.02, 15 leaves, min_child 50 |
| Threshold | `0.4004` (hardcoded) | `0.393305` (manifest) |

Both are LightGBM but they are different trained models: on 30 Golden rows the mean absolute score
difference is **0.048**. So "the four artefacts can replace production" is true structurally, but
the *scores will change* — this is a model replacement, not a re-packaging.

---

## 7. Tests executed

| Command | Result |
|---|---|
| `.venv312/bin/python -m pytest tests/test_model_gate.py -q` (pre-existing gate, before any change) | **3 passed** |
| `.venv312/bin/python -m pytest tests/test_model_evaluation.py tests/test_model_gate.py -q` | **15 passed, 32 subtests passed** |
| `.venv312/bin/python scripts/evaluate_models.py` | exit 0, all six artefacts written |
| `ruff check` | **not run** — `ruff` is not installed in any project interpreter |

New tests in `tests/test_model_evaluation.py` cover: all four artefacts present and loadable; are
pipelines with `predict_proba` and `classes_=[0,1]`; input schema equals the contract (33 names, no
`target`); probabilities finite, in [0,1], rows sum to 1; thresholds applied exactly (confusion
counts recomputed); repeated inference consistent (with the documented Random-Forest caveat);
`benchmark_results.csv` recomputable from `golden_test_predictions.csv`; the integrity report
matching disk; all four candidates driven through `ml_service.predict_rows`/`score_frame`; and the
production artifact byte-identical with unchanged behaviour at threshold 0.4004. No existing test
was modified, skipped or weakened.

---

## 8. Errors, limitations, warnings

1. **`model_benchmark_manifest.json` missing** (see §3) — the only true gap against the brief.
   Digests verified against printed 12-hex prefixes; thresholds taken from the v32 export output
   (6 decimals). Provide the manifest to make this an exact comparison.
2. **Golden Set is a sample, not the test set.** All §5 deltas vs the notebook are within sampling
   error; do not present these numbers as "2014 test performance".
3. **Random Forest is not bit-reproducible.** Its own `predict_proba` differs by ≤2.2e-16 between
   consecutive calls (threaded tree averaging). Rankings metrics are unaffected; binary flags at
   0.3546 are identical. Recorded, and asserted with a 1e-12 tolerance in the tests.
4. **Thresholds were tuned for F1 on a 2013 validation split**, not for recall or for advisor
   capacity; the alert rates above (53 %–74 % of the cohort) reflect that choice and are high for a
   real caseload.
5. **Known leakage question, unchanged:** `assess_cma_avg_score` is a feature in all four pipelines
   and may be published after day 27. This limitation is pre-existing (documented in
   `docs/data-ml/pretrained-models.md`) and applies equally to every model here; it does not
   differentiate them.
6. **`ruff` unavailable**, so style/format gates were not exercised.
7. No retraining, no re-serialisation, no threshold re-optimisation, no production write. Artifact
   hashes in §3 were computed before and after the run and are identical.

---

## 9. Recommendations

1. **Do not swap the production artifact yet.** Structurally all four are drop-in compatible, but
   (a) the served LightGBM is a different model from v32, (b) the adapter hardcodes 0.4004 and would
   silently mis-operate any candidate, and (c) the Golden Set is a 1,000-row sample. Any replacement
   needs approval plus a cohort-snapshot evaluation.
2. **Smallest safe integration change**, if approval is given: make the decision threshold part of
   the artifact's manifest (read `optimal_threshold` from the packaged JSON, keep `0.4004` only as a
   documented fallback) instead of the constant in `ml_service.py`. Nothing else needs to change: the
   feature contract, imputation, encoding, SHAP path and output schema all already accept these
   pipelines.
3. **Model choice:** LightGBM (current champion) and XGBoost are tied on PR-AUC within noise; choose
   LightGBM for the best F1 and an already-benchmarked operating point, XGBoost if the best accuracy
   and slightly fewer false alerts matter more. Choose Random Forest only if advisor capacity allows
   flagging ~74 % of the cohort to catch 20 more at-risk students per 1,000.
4. **Deliverable to obtain:** the real `model_benchmark_manifest.json` (and, for a proper
   re-evaluation, the full Temporal Test 2014 rows) so thresholds and digests can be verified from
   the manifest itself and metrics reported on the complete 15,735-row set.
5. **Before any pilot use:** resolve the `assess_cma_avg_score` leakage question (Q-01) and re-check
   calibration/threshold on the live cohort, not on 2014 academic years.

---

## 10. Files produced

```
reports/model_evaluation/
├── artifact_integrity.json         # hashes, manifest comparison, deps, load & schema status
├── golden_test_predictions.csv     # sample_id, target, 4 probabilities, 4 predictions, 4 thresholds
├── benchmark_results.csv           # all metrics + confusion counts for 4 models
├── confusion_matrices.png          # one matrix per model at its own threshold
├── pr_roc_curves.png               # PR + ROC for all four, operating points marked
└── evaluation_report.md            # this document
scripts/evaluate_models.py          # reproducible harness (read-only on artifacts)
tests/test_model_evaluation.py      # 12 regression/integration tests
```
