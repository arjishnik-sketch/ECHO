# ECHO INTELLIGENCE — MISSION 12.1.3C
# CRYPTOGRAPHIC AUTHORITY ARCHITECTURE & SIGNING ISOLATION REPORT

**Document ID:** `CR-12-1-3C-002`  
**Classification:** Cryptographic Security & Identity Integrity  
**Component:** `backend/app/intelligence/probabilistic_engine.py`  
**Status:** FULLY CLOSED & VERIFIED

---

## 1. Executive Summary

Mission 12.1.3B identified that callers could still sign arbitrary validation payloads or construct synthetic `ValidationArtifact` instances with forged signatures due to the persistence of public signing methods (`sign_payload`, `sign_canonical_payload`, and `ValidationArtifact.compute_signature()`). 

In Mission 12.1.3C, signing authority was completely removed from public reach and encapsulated inside an isolated singleton: `CryptographicSigningAuthority`. All legacy public and instance signing methods have been permanently decommissioned and raise `SecurityError`.

---

## 2. Architectural Defects in Predecessor Baseline

1. **Direct Caller Signing (`sign_payload`, `sign_canonical_payload`):**  
   Any caller importing `ArtifactSigningKeyManager` could pass arbitrary byte arrays or unverified JSON payloads and obtain valid HMAC-SHA256 signatures with active keys.
2. **Instance Self-Signing (`ValidationArtifact.compute_signature`):**  
   Any caller constructing a `ValidationArtifact` could invoke `.compute_signature(key_manager)` on fabricated or unverified candidate metrics.
3. **Absence of Caller Authentication & Separation of Duties:**  
   Signing operations did not verify the caller's cryptographic identity, role, or explicit permissions (`Permission.ARTIFACT_SIGNING`).
4. **Key Revocation & Replay Gaps:**  
   There was no facility to revoke compromised keys or track issued evaluation nonces to prevent payload replay across evaluation sessions.

---

## 3. Remediation Architecture

### 3.1 `CryptographicSigningAuthority`
Implemented in [probabilistic_engine.py](file:///D:/AI/Projects/ECHO/backend/app/intelligence/probabilistic_engine.py):

- **Private Key Isolation:** Active and historical keys are stored in an encapsulated internal registry `_keys` accessible only through classmethod boundaries.
- **Mandatory Principal Authorization:** `sign_evaluation_artifact(artifact, caller_principal)` strictly validates that `caller_principal` is an `AuthenticatedPrincipal` possessing `Permission.ARTIFACT_SIGNING`.
- **Pre-Signing Model Registry Verification:** Unless explicitly bypassed in authorized unit tests (`skip_registry_verification=True`), the authority queries `ControlledModelRegistry` to confirm the model exists, is in `APPROVED` status, and matches `model_artifact_hash`.
- **Nonce Tracking & Replay Mitigation:** Tracks `_issued_nonces` and enforces unique nonces per artifact evaluation run.
- **Key Revocation System:** Supports `revoke_key(key_id, caller_principal)` which requires `Permission.REGISTRY_ADMINISTRATION`. Revoked keys are recorded in `_revoked_key_ids` and artifacts signed with revoked keys immediately fail verification with `KEY_REVOKED`.
- **Immutable Signing Audit Log:** Every signing event records an immutable `SigningAuditRecord` containing artifact ID, model ID, version, signer principal, timestamp, and signature prefix.

### 3.2 Permanent Elimination of Public Signing
```python
def sign_payload(self, payload_bytes: bytes, key_id: Optional[str] = None) -> str:
    raise SecurityError(
        "Direct public payload signing via sign_payload() has been permanently decommissioned. "
        "Artifact signing is exclusively authorized through CryptographicSigningAuthority.sign_evaluation_artifact()."
    )
```
Similarly, `sign_canonical_payload()` and `ValidationArtifact.compute_signature()` permanently raise `SecurityError`.

---

## 4. Verification Evidence

- **Attack C01:** Public `sign_payload()` blocked with `SecurityError` (PASSED).
- **Attack C02:** Public `sign_canonical_payload()` blocked with `SecurityError` (PASSED).
- **Attack C03:** Public `ValidationArtifact.compute_signature()` blocked with `SecurityError` (PASSED).
- **Attack C04:** Unauthenticated caller rejected by `sign_evaluation_artifact` (PASSED).
- **Attack C05:** Key revocation invalidates historical and future artifact verification (PASSED).
- **Attack C06:** Expired artifacts rejected by `verify_validation_artifact` (PASSED).
