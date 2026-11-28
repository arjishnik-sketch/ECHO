# MISSION 12.1.3A REMEDIATION PLAN
## Architecture & Implementation Strategy for Trust-Boundary Hardening

- **Repository Root:** `D:/AI/Projects/ECHO`
- **Milestone:** Mission 12.1.3A
- **Baseline Commit:** `8ceff1d5671f6958a6960ad79c95a0d70c609a54`

---

## 1. Architectural Work Packages

### WP1: Production Signing Key Security & Environment Isolation
- Remove `DEFAULT_DEV_SIGNING_KEY` completely from production paths.
- Define explicit environments: `development`, `testing`, `production` (via `settings.ENVIRONMENT` or `ECHO_ENV`).
- In `production`: require explicit key provision (`ECHO_ARTIFACT_SIGNING_KEY`). Fail closed during application startup if missing, empty, or shorter than 32 characters.
- In `testing`: allow process-local ephemeral key generation; test keys must never be accepted by production verifiers.
- Support key rotation via key ID mapping; reject unknown key IDs.
- Constant-time signature comparison (`hmac.compare_digest`).

### WP2: Elimination of Caller-Controlled Promotion & Dedicated Evaluation Service
- Remove `evaluate_from_holdout_dataset` and callers' ability to supply prediction arrays or metrics to `evaluate_and_register_candidate`.
- Implement `ModelEvaluationService`:
  1. Takes `candidate_model_id`, `candidate_version`, `baseline_model_id`, `baseline_version`, `dataset_id`.
  2. Resolves frozen dataset from `HoldoutDatasetRegistry`.
  3. Recomputes dataset hash from byte records.
  4. Generates predictions strictly through registered model interfaces (`ControlledInferenceInterface`).
  5. Retrieves actual outcomes strictly from the frozen dataset.
  6. Computes Brier score, accuracy, log loss, calibration error internally.
  7. Constructs `ValidationArtifact` and requests signing through authorized internal signer.
  8. Enforces holdout exhaustion and repeated evaluation policy.
- `promote_model_to_production` only accepts internally generated, verified artifacts evaluated against registered datasets.

### WP3: Holdout Integrity & Exhaustion Tracking
- Add dataset usage tracking (`usage_count`, `last_evaluated_at`, `dataset_tier`: `DEVELOPMENT_VALIDATION` vs `FINAL_ACCEPTANCE_HOLDOUT`).
- Enforce that a `FINAL_ACCEPTANCE_HOLDOUT` cannot be evaluated more than a strict threshold (e.g., maximum 3 attempts) to prevent hyperparameter overfit / p-hacking.
- Enforce observation chronological order and detect overlapping target horizons.

### WP4: FX Conversion Integrity
- Remove hardcoded `84.50` rate and invented current timestamps.
- If `source_currency != "INR"`, require `fx_rate > 0`, `fx_timestamp` (datetime), and `fx_source`.
- If missing, return `converted = None` with status `"CONVERSION_FAILED_MISSING_FX"`.
- Reject future FX timestamps and invalid numbers (`NaN`, `inf`, `<= 0`).

### WP5: News Timestamp & Source Reliability Integrity
- If `published_at` is None, leave it None. Never substitute `cutoff_utc` or `datetime.now()`.
- Undated news items are excluded from historical PIT scoring (`as_of`).
- Remove hardcoded `0.80` fallback reliability. Missing reliability is represented as `None` or `UNKNOWN`.
- News weighting distinguishes between verified publication timestamps and unverified items.

### WP6: Corporate Disclosure Original Document Verification
- Add separate hash fields:
  - `listing_item_hash`: SHA-256 of announcement metadata JSON.
  - `listing_response_hash`: SHA-256 of raw API HTTP response bytes.
  - `original_document_hash`: SHA-256 of downloaded PDF/XBRL bytes (or `None`).
- Explicit verification statuses:
  - `ORIGINAL_DOCUMENT_VERIFIED`
  - `LISTING_RECORD_VERIFIED`
  - `ORIGINAL_DOCUMENT_UNAVAILABLE`
  - `PROVENANCE_PARTIAL`
  - `BLOCKED_EXTERNAL_DEPENDENCY`
- Never label a disclosure `VERIFIED` without `original_document_hash`.

### WP7: Wilson Score Interval Validation
- Reject `trials <= 0`, negative successes, `successes > trials`.
- Explicitly reject `bool` inputs (`isinstance(x, bool)`).
- Reject floating-point event counts.
- Support confidence levels in `(0.0, 1.0)`, reject `NaN`, `inf`, and non-floats.
- Raise explicit `TypeError` or `ValueError`.

### WP8: Adversarial Test Suite & Regression Verification
- Author `backend/tests/test_mission_12_1_3a_trust_boundary.py` with tests covering all 7 vulnerability groups.
- Run full backend regression suite (222+ tests).
- Run web frontend ESLint and TypeScript checks.
- Produce evidence logs and packaging.
