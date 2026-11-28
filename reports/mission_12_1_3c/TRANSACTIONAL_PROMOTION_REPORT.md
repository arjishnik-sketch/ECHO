# ECHO INTELLIGENCE — MISSION 12.1.3C
# TRANSACTIONAL PROMOTION & LEDGER PERSISTENCE REPORT

**Document ID:** `CR-12-1-3C-006`  
**Classification:** Database Architecture & Atomic State Transitions  
**Component:** `backend/app/models/model_promotion.py`, `backend/app/intelligence/experiment_ledger.py`  
**Status:** FULLY CLOSED & VERIFIED

---

## 1. Executive Summary

In Mission 12.1.3B, model promotions were recorded in an in-memory JSON ledger file. If the application restarted or crashed, historical promotions could be lost, and concurrent promotions could interleave without transactional isolation.

In Mission 12.1.3C, transactional promotion persistence was implemented using PostgreSQL backing tables (`model_promotions`, `consumed_artifacts`, and `promotion_audit_events`), managed under strict database transactions with ACID guarantees.

---

## 2. Database Models & Schema Migration

Implemented in [model_promotion.py](file:///D:/AI/Projects/ECHO/backend/app/models/model_promotion.py) and Alembic migration `008_model_promotions_and_replay_protection.py`:

### 2.1 Schema Definition
1. **`model_promotions`**:
   - `promotion_id`: Primary Key (UUID string).
   - `model_id`, `candidate_version`, `baseline_version`.
   - `dataset_id`, `dataset_content_hash`.
   - `candidate_artifact_id`, `baseline_artifact_id`.
   - `candidate_brier`, `baseline_brier`, `brier_delta`.
   - `candidate_accuracy`, `baseline_accuracy`.
   - `promotion_status`: `ACTIVE`, `SUPERSEDED`, `REVOKED`.
   - `promoted_by`: Principal ID of authorized officer.
   - `promoted_at`: UTC timestamp.
   - `reversion_reason`: Optional revocation string.
2. **`consumed_artifacts`**:
   - `artifact_id`: Primary Key (Unique string constraint).
   - `consumed_at`: UTC timestamp.
   - `promotion_id`: Foreign key link.
   - `model_id`, `model_version`.
3. **`promotion_audit_events`**:
   - Append-only immutable log of every promotion decision, parameters, and verification outcomes.

### 2.2 Atomic Transactional Semantics
During `promote_from_evaluation_artifacts`:
```python
with get_db_session() as session:
    # 1. Check replay in consumed_artifacts
    # 2. Insert candidate & baseline artifact into consumed_artifacts
    # 3. Insert ModelPromotion record
    # 4. Insert PromotionAuditEvent record
    # 5. Commit atomically
```
If an error occurs or duplicate artifact consumption is attempted, PostgreSQL rolls back the entire transaction, leaving zero partial state.

---

## 3. Verification Evidence

- **Attack C24:** Transactional promotion atomically commits model promotion and audit records (PASSED).
- **Attack C25:** Database transaction failure cleanly rolls back promotion without dangling records (PASSED).
- **Attack C26:** Promotion rollback preserves database consistency (PASSED).
