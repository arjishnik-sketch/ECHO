# MISSION 12.1.3 — BASELINE FORENSIC REPORT
**Milestone:** Mission 12.1.3: Quantitative Integrity, Trusted Validation & Point-in-Time Data Remediation  
**Status:** BASELINE AUDITED & DEFECTS REPRODUCED  
**Classification:** P0 Correctness, Quantitative Integrity, Data Provenance & Model Validation  
**Baseline Commit:** `ee70d2579df646271c7784bb5f2b8a6bebc6c673`  
**Working Tree:** Clean on branch `main`  

---

## 1. Executive Summary

Mission 12.1.2 addressed surface-level fixture fallback and certain default assumptions, but an independent audit revealed critical deep mathematical, statistical, cryptographic, and point-in-time defects in the production core:
1. **Fundamental Model Substitutions:** Piotroski F-Score derived ROA from ROE (`roe * 0.70`), substituted FCF for CFO, compared current D/E to itself when prior was absent, used promoter holding as proxy for share dilution, substituted EBITDA margin for gross margin, and substituted revenue growth for asset turnover.
2. **Altman Z-Score Inferred Accounting:** Substituted EBITDA for EBIT, used total debt for total liabilities, or fabricated liabilities as 35% of total assets.
3. **Fundamental Health Score Inflation:** Returned a baseline default near 50 even when all underlying financial statements were missing or uncomputable.
4. **Point-in-Time Fundamental Data Leaks:** `yfinance` snapshot data lacked historical filing/publication timestamps, reporting periods, and currency conversion checks (blindly dividing by 1e7 assuming INR).
5. **Validation Artifact Unauthenticated Self-Hashing:** `ValidationArtifact` used public unkeyed SHA-256 self-hashing, accepted blank signatures, and lacked HMAC or asymmetric authentication.
6. **Caller-Controlled Model Promotion:** `ExperimentLedger` accepted caller-supplied arrays and self-declared dataset hashes without a frozen, tamper-evident holdout registry.
7. **Statistically Invalid Wilson Intervals:** Computed Wilson score intervals by feeding continuous model probabilities into the formula as if they were observed binomial success rates.
8. **News & Disclosure Point-in-Time Contamination:** Missing publication dates defaulted to `datetime.now(timezone.utc)`, hardcoded source reliability (0.95), defaulted unclassified disclosures to `BOARD_MEETING`, and conflated listing URL hashes with original document byte hashes.

---

## 2. Line-Level Forensic Findings

| Module | Exact Lines | Code Defect |
| :--- | :--- | :--- |
| `fundamental_models.py` | L36-38 | `cfo = cfo_cr or free_cash_flow_cr`; `roa = roa_pct or (roe * 0.70)` |
| `fundamental_models.py` | L80 | `passed = de <= (de_prior if de_prior is not None else de)` |
| `fundamental_models.py` | L105-109 | `elif promoter_holding_pct is not None: passed = True; score += 1` |
| `fundamental_models.py` | L114-116 | Substituted `ebitda_margin_pct` for Gross Margin |
| `fundamental_models.py` | L125-127 | Substituted `revenue_growth_yoy_pct` for Asset Turnover |
| `fundamental_models.py` | L145-155 | Returned valid partial F-score when up to 6 signals were missing |
| `fundamental_models.py` | L184 | `ebit = ebitda_cr or ebit_cr` |
| `fundamental_models.py` | L187-191 | `total_liabilities = total_liabilities_cr or total_debt_cr or (total_assets * 0.35)` |
| `fundamental_models.py` | L315-328 | Default neutral health score additions (20 + 15 = 35) for missing metrics |
| `fundamental_provider.py` | L90-110 | Blind `/ 1e7` division assuming INR without FX source or currency verification |
| `probabilistic_engine.py` | L60-63 | `hashlib.sha256(raw).hexdigest()` public unkeyed digest as signature |
| `probabilistic_engine.py` | L81 | Accepts blank signature (`if artifact.artifact_signature:`) |
| `probabilistic_engine.py` | L173-183 | `wilson_ci(p, n)` calculates interval on continuous probability `p` |
| `experiment_ledger.py` | L100-140 | Caller can provide arbitrary dataset hash and float metrics |
| `news_engine.py` | L126, L130 | Missing publication timestamp defaults to `now_utc` |
| `news_engine.py` | L181 | Hardcoded `source_reliability = 0.95` |
| `disclosure_provider.py` | L119 | Missing announcement timestamp defaults to `datetime.now(timezone.utc)` |
| `disclosure_provider.py` | L144 | Unclassified announcement defaults to `"BOARD_MEETING"` |
| `disclosure_provider.py` | L127 | URL hash represented as document hash when bytes were not downloaded |
| `disclosure_provider.py` | L210 | BSE HTTP 403 returned as generic empty list |

---

## 3. Baseline Verification

- **Git Commit:** `ee70d2579df646271c7784bb5f2b8a6bebc6c673`
- **Working Tree:** Verified clean via `git status`.
- **Existing Tests:** 204 passing tests across `backend/tests/`.
- **Frontend Health:** Clean lint and tsc in `apps/web/`.
