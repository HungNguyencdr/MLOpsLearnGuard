# Temporal Data Leakage & Feature Validity Audit — LearnGuard ML pipeline

**Scope:** the 33-feature day-27 contract shared by `src/learnguard/model_pipeline.joblib` and the four
Kaggle v32 artefacts (`joblib/{lr,rf,xgb,lgb}_pipeline.joblib`).
**Mode:** read-only. No production code, model artefact, dataset or threshold was modified.
**Evidence:** every number below is reproducible with
`.venv312/bin/python reports/data_audit/audit_analysis.py --json` and
`.venv312/bin/python reports/data_audit/build_provenance.py`; raw outputs are in
`reports/data_audit/audit_analysis_output.json` and `reports/data_audit/audit_evidence.md`.

---

## 0. Executive summary

| Question | Answer |
|---|---|
| Do any of the 33 features use records timestamped **after** day 27? | **No.** Every time-filtered source is constrained to `[0, 27]` and this was re-verified by recomputation. |
| Is `assess_cma_avg_score` contaminated? | **Unproven but not exonerated.** The *submission* window is respected (0 post-cutoff submissions, 0 banked rows, 0 missing marks). But **2,116 of 6,331 in-window CMA submissions (33.4 %)** belong to assessments whose **deadline is after day 27** (73 of 76 CMA assessments have a post-cutoff deadline), and **1,617 cohort rows (5.9 %)** take their entire score from such assessments. OULAD stores no mark-release timestamp, so availability at day 27 cannot be verified. Classification: **CONDITIONAL (potential leakage)** — not confirmed, not cleared. |
| Any other feature at risk? | **`date_registration` is CONDITIONAL with a confirmed subset:** 18 cohort rows store a registration day of 28–167, which did not exist at day 27. **`studied_credits` is CONDITIONAL** (one value per student-presentation, no version history). The other **30 features are SAFE**. |
| Does the temporal split prevent student overlap? | **No.** 1,384 students appear in both 2013 and 2014; their **1,466 test rows = 9.3 %** of the 2014 test set. GroupKFold is only used *inside* 2013. |
| Was preprocessing or threshold tuning contaminated by test data? | **No.** `preprocessor` is fitted on 2013 only; thresholds come from a 2013 validation split. (Minor caveat: that split is row-level, not student-level.) |
| Can the v32 benchmark be trusted for production decisions? | **No — not as-is.** See §7. |

---

## 1. Feature provenance (all 33)

Full table: **`reports/data_audit/feature_provenance.csv`** (one row per feature: source table and
column, join keys, transformation, exact code reference, notebook cell, timestamp field, availability
at cutoff, future-information risk, classification, evidence strength, notes).
Machine-checkable roll-up: **`reports/data_audit/temporal_validity_matrix.csv`**.

Summary of the six source systems:

| Group | Features | Source | Timestamp used | Filter |
|---|---|---|---|---|
| Static profile | `gender`, `region`, `highest_education`, `imd_band`, `age_band`, `disability`, `num_of_prev_attempts`, `studied_credits` (8) | `studentInfo` | none (attributes) | none |
| Registration | `date_registration` (1) | `studentRegistration` | `date_registration` | cohort filter only |
| VLE aggregate | `vle_total_clicks`, `vle_active_days`, `vle_distinct_resources` (3) | `studentVle` ⋈ `vle` | `studentVle.date` | `0 ≤ date ≤ 27` |
| VLE per activity | 18 × `vle_click_<activity>` | `studentVle` ⋈ `vle` | `studentVle.date` | `0 ≤ date ≤ 27` |
| Assessment counts/lateness | `assess_submitted_count`, `assess_avg_days_late` (2) | `studentAssessment` ⋈ `assessments` | `date_submitted`, `assessments.date` (calendar) | `0 ≤ date_submitted ≤ 27` |
| Assessment marks | `assess_cma_avg_score` (1) | `studentAssessment` ⋈ `assessments` | `date_submitted` **only** (no mark-release field) | `0 ≤ date_submitted ≤ 27`, `assessment_type == 'CMA'` |

Production implementation (single definition used by `prepare`, `batch-predict` and the Kaggle
notebook alike): `src/learnguard/data.py:254-326`, specifically the VLE filter at
**`data.py:268`**, the assessment join at **`data.py:289-296`**, the submission window at
**`data.py:297`**, `days_late` at **`data.py:298`**, the CMA mask at **`data.py:299`** and the
aggregation at **`data.py:300-308`**. Field allowlist: `src/learnguard/contracts.py:13-52`
(`STATIC_FEATURES`, `VLE_ACTIVITY_TYPES`, `VLE_FEATURES`, `ASSESSMENT_FEATURES`, `FEATURES`),
`CUTOFF_DAY = 27` at `contracts.py:11`. Notebook equivalents: cells 2 (cohort/target), 3 (VLE),
4 (assessments), 5 (merge + `fillna(0)`).

**No SQL feature definitions exist.** The PostgreSQL path stores OULAD verbatim
(`migrations/versions/0001_postgresql_pilot.py:41` — `oulad.source_rows.payload JSONB`) and
`load_oulad_postgres` (`src/learnguard/data.py:121-250`) reconstructs DataFrames; all feature logic
therefore lives in Python (`build_snapshots`). There is no warehouse-side aggregation that could hide
a different time window.

---

## 2. `assess_cma_avg_score` — complete lifecycle

### 2.1 Where it is computed

```python
# src/learnguard/data.py:289-308 (identical logic to notebook cell 4)
submitted = frames["studentAssessment"].merge(
    frames["assessments"][["id_assessment", "code_module", "code_presentation", "date", "assessment_type"]],
    on="id_assessment", how="inner", validate="many_to_one")
submitted = submitted[submitted.date_submitted.between(0, CUTOFF_DAY)].copy()   # line 297
submitted["days_late"] = submitted.date_submitted - submitted.date              # line 298
submitted["safe_score_cma"] = submitted["score"].where(submitted["assessment_type"] == "CMA")
... assess_cma_avg_score=("safe_score_cma", "mean")                            # line 304
```

Yesterday's merge is validated `many_to_one` on `id_assessment`, and `assessments` is keyed on
`(code_module, code_presentation, id_assessment)`; there is no path by which a score from another
presentation enters. `fillna(0)` at `data.py:315-317` (notebook cell 5) maps "no CMA in window" to 0.

### 2.2 Does it use results recorded after the prediction date?

**Submission timing: no.** Verified by recomputation over the raw tables —

* in-window submission rows: **23,291** (`TMA` 16,960, `CMA` 6,331), `date_submitted ∈ [0, 27]`;
* in-window `CMA` rows: 6,331 — **0 banked** (`is_banked = 0` for every row), **0 missing marks**;
* no in-window row joins to the 11 `Exam` assessments whose `date` is `'?'`;
* per-student in-window CMA count: 5,381 students × 1, 475 × 2 (no student accumulates a
  whole-module set).

So the aggregate never *counts* a post-cutoff submission. The open question is the **mark**, not the
submission.

### 2.3 Is the mark knowable at day 27?

This is where the dataset runs out of evidence.

* Provenance of the mark: `studentAssessment.score` (`data/raw/studentAssessment.csv`, columns
  `id_assessment, id_student, date_submitted, is_banked, score`). **There is no
  `score_released_at`/`graded_at` column anywhere in OULAD** — confirmed against the file's header
  and every loader (`data.py:26-33` `REQUIRED` schema).
* `assessments.date` is the assessment's **cut-off/deadline** (days from presentation start), not a
  publication date. In this dataset the deadlines observed for CMAs are
  `18, 23, 47, 51, 54, 67, 79, 82, 89, 96, 114, 117, 124, 131, 137, 144, 149, 152, 159, 166, 170,
  187, 194, 206, 207, 208, 214, 222, 227, 229, 236, 241`.
* Consequently **73 of the 76 CMA assessments have a deadline after day 27**, and the in-window
  sample is dominated by early submitters:

| In-window CMA submissions | rows | deadline |
|---|---:|---|
| assessment deadline inside window | 4,215 | day 18 (3,224) and day 23 (991) |
| assessment deadline **after** window | **2,116** | day 51 (1), 166 (1), 222 (418), 227 (416), 236 (614), 241 (666) |

For the 2,116 rows in the bottom row, `date_submitted − deadline` is −9 … −241 days: the student
submitted **months before the assessment's cut-off**. Whether an auto-marked CMA exposes the mark
immediately (safe) or only at/after its cut-off (post-cutoff information, up to ~7 months after the
prediction) is **not recorded in OULAD and cannot be derived from it**.

### 2.4 Scope of exposure (measured)

| Measure | Value |
|---|---:|
| Cohort rows with a non-zero `assess_cma_avg_score` | 5,623 / 27,553 (20.4 %) |
| Rows whose **entire** in-window CMA evidence has deadline > 27 | **1,617 (5.9 % of cohort)** |
| … of which in the 2013 training period | 807 (6.8 % of 11,818) |
| … of which in the 2014 test period | 810 (5.2 % of 15,735) |
| In-window CMA rows with deadline > 27 | 2,116 / 6,331 (33.4 %) |
| Mean mark, exposed group vs within-window-deadline group | 85.25 vs 70.11 |
| At-risk rate, exposed group vs within-window-deadline group | **0.272 vs 0.469** |
| AUC of the feature alone (exposed / within-window) | 0.2946 / 0.2430 (protective direction) |

The exposed group's profile (high marks, low at-risk rate) is **consistent with** end-of-module marks
leaking outcome, but is equally explainable as "diligent students submitted early". The pattern is
stable across 2013 and 2014 (0.284 vs 0.260 at-risk), which does not discriminate between the two
explanations. **This is why the verdict is CONDITIONAL and not LEAKAGE.**

### 2.5 Is it calculated from future semesters?

No. The join is on `id_assessment`, unique per module-presentation; `is_banked` (score carried over
from a previous attempt) is **not** filtered out, but **0 of the 23,291 in-window rows have
`is_banked = 1`**, so banked prior-presentation marks have zero measured effect on the feature.
Adding an explicit `is_banked == 0` filter is still recommended as a hardening step, not a fix.

### 2.6 Is it available when the early-warning prediction is supposed to occur?

Only for the 4,006 rows backed by day-18/23 CMAs (with the residual assumption that auto-marked CMA
results are visible shortly after submission). **Not provable** for the 1,617 rows above. The system
already records this honestly: `data.py:382` writes `"assessment_score_availability_verified": False`
into `data_manifest.json`.

---

## 3. Temporal splitting audit (notebook v32)

| Check | Evidence | Verdict |
|---|---|---|
| Feature-generation cutoff | `CUTOFF_DAY = 27` (`notebook cell 1`, `contracts.py:11`); VLE `date ∈ [0,27]` (cell 3), submissions `date_submitted ∈ [0,27]` (cell 4), cohort `date_unregistration > 27` (cell 2) | ✅ cutoff is day 27 everywhere |
| Training period | `df_final[df_final['year'] == 2013]` (cell 9, section C) → **11,818 rows** (2013 B + J), recomputed | ✅ |
| Validation period | `train_test_split(X_tr_t, y_tr_t, test_size=0.15, random_state=42, stratify=y_tr_t)` (cell 13) on the 11,818-row 2013 frame | ⚠️ row-level, not student-level. Inside 2013, **122 students have two module rows (244 rows)**, so the same student can land in both the threshold-tuning split and the sub-train. The 1,320 duplicate `(id_student, year)` keys in the full cohort are mostly 2014 and do **not** enter this split. |
| Temporal test | `df_final[df_final['year'] == 2014]` → **15,735 rows**; Golden Test = 1,000-row sample (cell 19) | ✅ proper future period |
| Preprocessing fitted on training only | cell 13: `prep_sub` fitted on `X_train_sub` then `transform` on validation; `prep_full` fitted on `X_tr_t` then `transform(X_te_t)`; GridSearchCV pipelines refit the transformer per fold (cell 11) | ✅ no test leakage |
| Threshold optimisation on validation, not test | cell 13: `precision_recall_curve(y_val_sub, y_val_probs)` → `best_thresh`; test scored afterwards | ✅ test never used to pick a threshold |
| Group-based splitting prevents student overlap | `GroupKFold(n_splits=3)` with `groups=id_student` for GridSearchCV (cell 11) and 5-fold CV (cell 9) — **inside 2013 only** | ❌ not across the 2013→2014 boundary: **1,384 students appear in both years; 1,466 test rows (9.3 %)** |
| Target excluded from features | `drop_cols = ['code_module','code_presentation','id_student','target','year']` (cell 9); `FEATURES` in `contracts.py:13-52` contains no `target` | ✅ |
| Cohort filter `date_unregistration > 27` | cell 2 / `data.py:260` | ✅ the rule itself is observable at day 27, but it **removes 5,040 rows: 5,032 `Withdrawn` and 8 `Fail`** (every excluded row is a positive label). The benchmark population is "still enrolled after day 27", not all registrations. It does **not** drop the 18 rows with `date_registration` 28–167. |

Two benchmark-integrity consequences follow from the last two rows: metrics are measured on a
**student-overlapping** holdout (optimistic by an unmeasured amount), and on a **survivorship-filtered
population** whose at-risk rate (44.2 %) is lower than the unfiltered 52.8 %.

---

## 4. Feature classification (all 33)

| Class | Count | Features |
|---|---:|---|
| **SAFE** | 31 | 18 `vle_click_*`, `vle_total_clicks`, `vle_active_days`, `vle_distinct_resources`, `assess_submitted_count`, `assess_avg_days_late`, `gender`, `region`, `highest_education`, `imd_band`, `age_band`, `disability`, `num_of_prev_attempts`, `date_registration` |
| **CONDITIONAL** | 2 | `assess_cma_avg_score`, `studied_credits` |
| **LEAKAGE** | 0 | — |
| **UNKNOWN** | 0 | — (no feature lacked *some* source evidence; the missing evidence is a *timestamp*, which is why two features are CONDITIONAL rather than UNKNOWN) |

Rationale for the non-obvious calls:

* **`assess_avg_days_late` = SAFE, although it is built from the same table as the leaky-looking
  feature.** It uses `date_submitted` (an event already observed) minus `assessments.date`, which is
  **calendar/schedule data published before the module starts**, not a result. A student's lateness
  on a day-222 deadline is exactly computable on day 27 (it is a large negative number). This feature
  is also the strongest single predictor (AUC 0.620), which makes "it is only strong because of
  leakage" a tempting but unsupported reading.
* **`studied_credits` = CONDITIONAL.** OULAD stores one value per student-presentation with no
  history; if the value reflects the *final* post-add/drop load, it could include a decision made
  after day 27. No evidence exists either way → CONDITIONAL, not LEAKAGE.
* **`imd_band` = SAFE despite 1,029 missing values** (and `date_registration` 7 missing). Missingness
  is a data-quality issue handled by the in-pipeline imputers, not a temporal issue.
* **`date_registration` = SAFE**: registration happens before or at the start of the module
  (values are negative in practice) and is not modified afterwards.

---

## 5. Impact assessment

**Confirmed leakage: none on feature values.** No feature provably contains a value observed after
day 27.

**Potential leakage (single mechanism): `assess_cma_avg_score` for 1,617 rows (5.9 %).**

* **Mechanism.** An auto-marked CMA whose cut-off is at day 222–241 is submitted early (days 0–27).
  `date_submitted ≤ 27` passes the filter, and the mark enters the average. If the LMS only exposes
  the mark at cut-off, the model has read a mark obtained ~200 days after the prediction instant.
* **Affected predictions.** 807 training rows (6.8 % of 2013) and 810 test rows (5.2 % of 2014), so
  both fitting and scoring are affected; the Golden Test sample inherits the same ~6 % exposure
  (24.1 % non-zero CMA share vs 20.4 % cohort-wide).
* **Measured scope.** Because both training and test carry a similar share, aggregate metrics are
  unlikely to be *dramatically* inflated; but the direction is unknown — the exposed group has a much
  lower at-risk rate (0.27 vs 0.47), so the feature acts as a strong protective signal precisely for
  these rows.
* **Can it be quantified precisely?** No. Quantifying it requires either a mark-release timestamp or a
  retrain without the feature; the first does not exist in OULAD and the second is explicitly out of
  scope for this audit.
* **Retraining necessary?** **Yes, if a leakage-free model is required.** The 33-feature contract is
  baked into every pickle (`feature_names_in_`, 62 transformed columns, `StandardScaler`
  fitted on those columns). There is no admissible post-hoc repair — dropping the column at
  inference breaks the contract (as already documented in `docs/data-ml/pretrained-models.md`).
  **No retraining was performed.**

**Evaluation-level (not feature-level) leakage, for completeness:**

| Item | Measured | Effect |
|---|---|---|
| 2013→2014 student overlap | 1,384 students; 1,466 test rows (9.3 %) | optimistic test metrics, unquantified |
| Row-level 15 % validation split inside 2013 | 1,320 duplicate `(student, year)` keys | threshold mildly optimistic |
| Survivorship-filtered cohort | 5,040 rows removed, 100 % `Withdrawn` | population narrower than "all students"; at-risk rate 44.2 % vs 52.8 % unfiltered |
| Golden Test sample | 1,000 of 15,735 rows | ±0.015–0.02 PR-AUC sampling error (Phase-1 report) |

---

## 6. Data-quality findings that a correct pipeline must handle

1. `assessments.date` holds `'?'` for **11 Exam assessments**. No in-window submission currently joins
   to them, so `data.py:298` (`date_submitted − date`) does not crash today — but that is luck, not
   design: an Exam submitted within 28 days would raise a dtype error on an object column.
2. `studentAssessment.score` holds `'?'` for **173 rows (0.10 %)**; the loader passes `na_values=["?"]`
   (`data.py:96`) so they become NaN. In-window: 16 TMA NaN, **0 CMA NaN** → no effect on
   `assess_cma_avg_score`, but `assess_avg_days_late`/counts would silently absorb them.
3. `studentRegistration.date_unregistration` uses `'?'` for "still registered" (same loader applies).
4. `imd_band` is NULL for 1,029 cohort rows; `date_registration` for 7. The pickle imputers absorb
   these; `ml_service.py:32` `_NUMERIC_SKIP` correctly exempts the five categorical statics from the
   infinity check.
5. `is_banked` is never filtered in `data.py`. Measured effect today: zero (0 in-window rows). It
   should still be filtered explicitly.

---

## 7. Final decision

**The v32 benchmark cannot be trusted as evidence for production decision-making.** It is usable as
research/prototype evidence with the caveats below, and it is *not* evidence of a leakage-free model.

Reasons, in order of weight:

1. **Unresolved leakage exposure (P0).** 5.9 % of cohort rows carry `assess_cma_avg_score` built
   entirely from assessments that close ~200 days *after* the prediction point; the dataset cannot
   prove the marks were known at day 27. No feature is *proven* contaminated, but a leakage-sensitive
   decision cannot be made on "unproven".
2. **Evaluation contamination (P0).** The 2013→2014 split does not enforce student disjointness
   (9.3 % of test rows), so reported generalisation is optimistic by an unmeasured margin.
3. **Population mismatch (P1).** The benchmark excludes students who left before day 28 (5,040 rows,
   all `Withdrawn`), so 44.2 % at-risk does not describe the intake as a whole (52.8 %).
4. **Statistically thin holdout (P2).** The shared Golden Test Set is 1,000 rows; PR-AUC differences
   between the top three models (0.7069–0.7155) are inside sampling error.

What is *sound*: the day-27 window is enforced everywhere else; preprocessing is fitted on training
data only; thresholds are selected on 2013 validation and never on the test period; the target is not
a model input; and no feature uses a future-dated record.

## 8. Prioritised remediation plan

| Priority | Action | Why / acceptance criterion |
|---|---|---|
| **P0-1** | Ask the data owner for an LMS/VLE export containing **assessment mark-release timestamps** (`score_published_at`). If it exists, keep `assess_cma_avg_score` but filter `score_published_at ≤ day 27`; if it does not exist, drop the feature. | Only these two outcomes are defensible. Do not "accept the risk" silently. |
| **P0-2** | If the feature is dropped, **retrain all four models on a 32-feature allowlist**, re-tune (GridSearchCV, `average_precision`), re-select thresholds on 2013 validation, re-export artefacts + `model_benchmark_manifest.json`. | Requires sign-off; not started here. Expect a measurable drop in PR-AUC — that drop *is* the leakage estimate. |
| **P0-3** | Re-run the benchmark with a **student-disjoint temporal split** (exclude the 1,384 overlapping students from the test period, or GroupKFold by `id_student` inside each year) and publish both numbers. | Turns an unquantified optimism into a measured delta. |
| **P1-1** | Evaluate on the **full 15,735-row** Temporal Test 2014 (not the 1,000-row sample) and report bootstrap CIs. | Model ranking (XGB 0.7155 vs LGB 0.7128) is currently inside noise. |
| **P1-2** | Confirm `studied_credits` provenance with the registry (registration-time snapshot?) and document the answer; otherwise drop it or freeze it at registration. | Moves a CONDITIONAL feature to SAFE or out. |
| **P1-3** | Make the cohort scope explicit in the model card/UI: predictions apply to students **still enrolled on day 27**; students who have already left must never be scored. | Prevents the filter being mistaken for leakage or for full-population coverage. |
| **P2-1** | Harden the ETL: explicit `is_banked == 0` filter; explicit handling of `'?'` deadlines (`to_numeric(errors="coerce")` with a hard error if a coerced row would reach `days_late`); keep `assessment_score_availability_verified=false`. | Removes the latent dtype crash and makes banked exclusion intentional. |
| **P2-2** | Add a CI leakage regression test: rebuild the snapshot on a small fixture and assert that no `vle.date`/`date_submitted` exceeds `CUTOFF_DAY`, that `assess_cma_avg_score` equals the recomputation, and that `target` never reaches the model input. | Prevents silent future-window drift. |
| **P2-3** | Keep the current artefacts frozen and labelled; do not promote any of the four pipelines to production until P0-1/P0-2/P0-3 are closed. | Consistent with Phase-1 recommendation. |

**No model replacement was performed, and none should be until the P0 items above are resolved.**

## 9. Four-model inference latency

Read-only `predict_proba` timing on the same 1,000-row Golden Test input, including the preprocessing inside each pipeline and excluding CSV I/O, SHAP, database, and API work:

| Model | Median batch (1,000 rows) | Amortized per row | Single-row p50 / p95 | Artifact load |
|---|---:|---:|---:|---:|
| Logistic Regression | 3.96 ms | 0.00396 ms | 2.98 / 3.77 ms | 572.23 ms |
| Random Forest | 90.06 ms | 0.09006 ms | 59.44 / 63.82 ms | 138.78 ms |
| XGBoost | 22.03 ms | 0.02203 ms | 14.49 / 19.21 ms | 33.26 ms |
| LightGBM | 7.65 ms | 0.00765 ms | 3.63 / 4.26 ms | 36.07 ms |

Method: Python 3.12.16, scikit-learn 1.6.1, XGBoost 3.4.1, LightGBM 4.7.0, Linux x86_64 with 12 logical CPUs. One full-batch warm-up was excluded; batch values are medians of 10 runs. Single-row percentiles use 90 calls (30 rows × 3 passes). Artifact-load time is separate. These are local single-process timings, not a production SLO; multi-thread contention, cold-start, larger batches, and API/SHAP/DB overhead are outside this measurement. Full raw results: `model_latency_results.csv`.
