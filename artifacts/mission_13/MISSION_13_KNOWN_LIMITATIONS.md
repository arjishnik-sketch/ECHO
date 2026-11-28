# ECHO INTELLIGENCE — MISSION 13
# KNOWN LIMITATIONS & DISCLOSURES

**Document ID:** `ART-13-LIMIT-005`  
**Classification:** Engineering Disclosures & Technical Limitations  
**Application:** ECHO Intelligence Trading Workstation  
**Status:** PUBLICLY DOCUMENTED

---

## 1. Intentional Capabilities & Architectural Limitations

In adherence to ECHO's non-negotiable data truthfulness mandate, the following architectural constraints are explicitly disclosed:

### 1.1 Broker Execution & Live Order Routing
- **Status:** **DISABLED & UNCONNECTED BY DESIGN**.
- **Explanation:** The portfolio interface (`/portfolio`) functions strictly as an analytical exposure, Value at Risk, and factor beta simulator. Live brokerage order routing (e.g. OMS/EMS) is not connected. Under no circumstances should users attempt live transaction execution through this interface.

### 1.2 Data Provider Redistribution Boundaries
- **Samco Trade API:** Licensed for private trading account holders. Public redistribution of live ticks to unauthenticated external third parties is prohibited by Indian exchange compliance rules.
- **Yahoo Finance:** Operates as an unauthenticated research fallback. Data is delayed by 15 minutes for certain exchanges and is intended solely for personal quantitative observation.
- **TejHQ Datasets:** Provides EOD historical datasets for walk-forward training; does not supply sub-minute real-time streaming feeds.
- **Stooq:** Direct automated programmatic downloads are gated by anti-bot verification challenges; Stooq is not used as an automated production dependency.

### 1.3 Statistical Significance & Sample Size Flags
- Prediction models with sample sizes $N < 30$ are marked with the `PILOT (N < 30)` badge. Their Wilson score confidence intervals are wide and reflect genuine statistical uncertainty.
- Model confidence reflects evidence provenance and source credibility, not a guarantee of financial return.
