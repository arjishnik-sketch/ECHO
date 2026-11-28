# ECHO INTELLIGENCE — MISSION 12.1.3C
# AUTHENTICATED PRINCIPALS & AUTHORIZATION ARCHITECTURE REPORT

**Document ID:** `CR-12-1-3C-003`  
**Classification:** Identity, Authentication & Role-Based Access Control  
**Component:** `backend/app/core/security.py`  
**Status:** FULLY CLOSED & VERIFIED

---

## 1. Executive Summary

Mission 12.1.3B used raw strings (e.g. `"admin"`, `"model_engineer"`, `"risk_officer"`) as caller identifiers. This allowed callers to pass `"admin"` as `caller_identity` or `registered_by` and gain full unverified access without cryptographic identity binding or fine-grained permission checks.

In Mission 12.1.3C, the security core was refactored with typed principals, explicit permission enumerations, and real authorization checks across all sensitive entry points.

---

## 2. Core Security Model

Implemented in [security.py](file:///D:/AI/Projects/ECHO/backend/app/core/security.py):

### 2.1 Permission Enumeration
```python
class Permission(str, Enum):
    ARTIFACT_SIGNING = "artifact:sign"
    MODEL_REGISTRATION = "model:register"
    MODEL_APPROVAL = "model:approve"
    MODEL_REVOCATION = "model:revoke"
    DATASET_INGESTION = "dataset:ingest"
    DATASET_DEPRECATION = "dataset:deprecate"
    PROMOTION_AUTHORIZATION = "promotion:authorize"
    EVALUATION_EXECUTION = "evaluation:execute"
    REGISTRY_ADMINISTRATION = "registry:administer"
```

### 2.2 Principal Model
- **`PrincipalType`:** `USER`, `SERVICE`, `SYSTEM`.
- **`AuthenticatedPrincipal`:** Immutable Pydantic model encapsulating:
  - `principal_id`: Unique identifier (e.g., `user:sec_officer_01`, `service:model_evaluator`).
  - `principal_type`: `PrincipalType`.
  - `role`: Role string.
  - `permissions`: Set of validated `Permission` enums.
  - `authenticated_at`: UTC timestamp of issuance.
  - `session_id`: Unique session identifier.
  - Method `has_permission(permission: Permission) -> bool`.

### 2.3 Strict Separation of Duties (Two-Person Rule)
- Registrars cannot approve their own model registrations (`approver_id != registered_by`).
- Ingestion engineers cannot approve model promotions on datasets they registered without explicit separation.
- Raw string `"admin"` has been completely removed from all registrar, approver, and authority sets.

---

## 3. Verification Evidence

- **Attack C07:** Caller passing raw string `"admin"` as principal rejected with `SecurityError` (PASSED).
- **Attack C08:** Principal without `Permission.MODEL_REGISTRATION` rejected on model registration (PASSED).
- **Attack C09:** Principal without `Permission.MODEL_APPROVAL` rejected on model approval (PASSED).
- **Attack C10:** Self-approval by model registrar strictly blocked by separation-of-duties check (PASSED).
- **Attack C11:** Principal without `Permission.PROMOTION_AUTHORIZATION` blocked from executing promotions (PASSED).
