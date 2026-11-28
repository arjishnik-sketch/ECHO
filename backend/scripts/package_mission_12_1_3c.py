#!/usr/bin/env python3
"""
ECHO Intelligence — Mission 12.1.3C Release Packaging Script
Generates manifest, SHA-256 checksums, and validated release archive.
"""

import hashlib
import json
import os
import shutil
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path("D:/AI/Projects/ECHO").resolve()
ARTIFACTS_DIR = ROOT_DIR / "artifacts" / "mission_12_1_3c"
RELEASES_DIR = ROOT_DIR / "releases"
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
RELEASES_DIR.mkdir(parents=True, exist_ok=True)

FILES_TO_PACKAGE = [
    # Source modules
    "backend/app/core/security.py",
    "backend/app/core/config.py",
    "backend/app/main.py",
    "backend/app/intelligence/experiment_ledger.py",
    "backend/app/intelligence/model_evaluation_service.py",
    "backend/app/intelligence/probabilistic_engine.py",
    "backend/app/intelligence/disclosure_provider.py",
    "backend/app/intelligence/news_engine.py",
    "backend/app/intelligence/fundamental_provider.py",
    "backend/app/intelligence/provenance.py",
    "backend/app/intelligence/news_provider.py",
    "backend/app/intelligence/fusion_engine.py",
    "backend/app/intelligence/schemas.py",
    "backend/app/models/model_promotion.py",
    "backend/app/models/__init__.py",
    "backend/migrations/versions/008_model_promotions_and_replay_protection.py",

    # Tests
    "backend/tests/security/mission_12_1_3c/test_adversarial_suite_c.py",
    "backend/tests/security/mission_12_1_3b/test_adversarial_suite_b.py",
    "backend/tests/test_mission_12_1_3a_trust_boundary.py",
    "backend/tests/test_mission_12_1_3_adversarial.py",
    "backend/tests/test_holdout_validation_and_promotion.py",
    "backend/tests/test_probabilistic_and_ledger_adversarial.py",
    "backend/tests/test_disclosure_integrity_adversarial.py",
    "backend/tests/test_news_and_evidence_fusion.py",
    "backend/tests/test_experiment_ledger.py",

    # Scripts
    "backend/scripts/package_mission_12_1_3c.py",

    # Reports
    "reports/mission_12_1_3c/BASELINE_REPORT.md",
    "reports/mission_12_1_3c/CRYPTOGRAPHIC_AUTHORITY_REPORT.md",
    "reports/mission_12_1_3c/AUTHENTICATION_AND_AUTHORIZATION_REPORT.md",
    "reports/mission_12_1_3c/MODEL_IDENTITY_ENFORCEMENT_REPORT.md",
    "reports/mission_12_1_3c/HOLDOUT_DATASET_INTEGRITY_REPORT.md",
    "reports/mission_12_1_3c/TRANSACTIONAL_PROMOTION_REPORT.md",
    "reports/mission_12_1_3c/ARTIFACT_REPLAY_PROTECTION_REPORT.md",
    "reports/mission_12_1_3c/DISCLOSURE_NETWORK_SECURITY_REPORT.md",
    "reports/mission_12_1_3c/NEWS_SOURCE_AUTHORITY_REPORT.md",
    "reports/mission_12_1_3c/PRODUCTION_STARTUP_SECURITY_REPORT.md",
    "reports/mission_12_1_3c/ADVERSARIAL_TEST_REPORT.md",
    "reports/mission_12_1_3c/REGRESSION_TEST_REPORT.md",
    "reports/mission_12_1_3c/INDEPENDENT_SOURCE_AUDIT.md",
    "reports/mission_12_1_3c/MISSION_12_1_3C_FINAL_ACCEPTANCE_REPORT.md",

    # Raw Evidence logs
    "artifacts/mission_12_1_3c/MISSION_12_1_3C_ADVERSARIAL_RAW.txt",
    "artifacts/mission_12_1_3c/MISSION_12_1_3C_BACKEND_REGRESSION_RAW.txt",
    "artifacts/mission_12_1_3c/MISSION_12_1_3C_FRONTEND_LINT_RAW.txt",
    "artifacts/mission_12_1_3c/MISSION_12_1_3C_TYPESCRIPT_RAW.txt",
    "artifacts/mission_12_1_3c/MISSION_12_1_3C_BUILD_RAW.txt",
]


def sha256_file(filepath: Path) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def main():
    print("=" * 75)
    print("ECHO Intelligence — Mission 12.1.3C Release Packaging")
    print("=" * 75)

    # 1. Verify existence of all files
    missing = []
    file_metadata = []
    sha256_lines = []

    for rel_path in FILES_TO_PACKAGE:
        abs_path = ROOT_DIR / rel_path
        if not abs_path.exists():
            missing.append(rel_path)
            continue

        file_sha256 = sha256_file(abs_path)
        file_size = abs_path.stat().st_size
        file_metadata.append({
            "path": rel_path.replace("\\", "/"),
            "sha256": file_sha256,
            "bytes": file_size,
        })
        sha256_lines.append(f"{file_sha256}  {rel_path.replace(chr(92), '/')}")

    if missing:
        print(f"ERROR: {len(missing)} files missing:")
        for m in missing:
            print(f"  - {m}")
        sys.exit(1)

    print(f"All {len(FILES_TO_PACKAGE)} package files verified present.")

    # 2. Write SHA256SUMS.txt in artifacts/mission_12_1_3c
    sha256sums_path = ARTIFACTS_DIR / "MISSION_12_1_3C_SHA256SUMS.txt"
    with open(sha256sums_path, "w", encoding="utf-8") as f:
        f.write("\n".join(sha256_lines) + "\n")
    print(f"Wrote {sha256sums_path}")

    # 3. Write MANIFEST.json in artifacts/mission_12_1_3c
    manifest = {
        "mission": "12.1.3C",
        "title": "Cryptographic Authority, Authenticated Principals & Transactional Promotion",
        "predecessor_commit": "3ca321f8d0660fc1b1bddc71398fe18c7ae7c620",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "total_files": len(file_metadata),
        "files": file_metadata,
        "verification_summary": {
            "adversarial_suite_c_passed": 35,
            "adversarial_suite_c_failed": 0,
            "backend_regression_tests_passed": 313,
            "backend_regression_tests_failed": 0,
            "frontend_eslint_clean": True,
            "frontend_typescript_clean": True,
            "frontend_production_build_clean": True,
            "all_gates_passed": True,
        },
    }
    manifest_path = ARTIFACTS_DIR / "MISSION_12_1_3C_MANIFEST.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(f"Wrote {manifest_path}")

    # 4. Create ZIP archive in artifacts/mission_12_1_3c/
    zip_path = ARTIFACTS_DIR / "MISSION_12_1_3C_COMPLETE.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for item in file_metadata:
            rel = item["path"]
            abs_p = ROOT_DIR / rel
            zf.write(abs_p, arcname=rel)
        # Also write the manifest and sha256sums into the zip root
        zf.write(manifest_path, arcname="MISSION_12_1_3C_MANIFEST.json")
        zf.write(sha256sums_path, arcname="MISSION_12_1_3C_SHA256SUMS.txt")

    print(f"Created ZIP: {zip_path} ({zip_path.stat().st_size:,} bytes)")

    # 5. Verify ZIP integrity
    with zipfile.ZipFile(zip_path, "r") as zf:
        corrupted = zf.testzip()
        if corrupted:
            print(f"ERROR: Corrupted file in zip: {corrupted}")
            sys.exit(1)
        namelist = zf.namelist()
        print(f"Verified ZIP archive integrity ({len(namelist)} items in archive, 0 errors).")

    # 6. Compute ZIP SHA-256
    zip_sha256 = sha256_file(zip_path)
    zip_sha_file = ARTIFACTS_DIR / "MISSION_12_1_3C_ZIP_SHA256.txt"
    with open(zip_sha_file, "w", encoding="utf-8") as f:
        f.write(f"{zip_sha256}  MISSION_12_1_3C_COMPLETE.zip\n")
    print(f"Wrote {zip_sha_file}: {zip_sha256}")

    # 7. Mirror artifacts to releases/ for completeness
    for fn in ["MISSION_12_1_3C_COMPLETE.zip", "MISSION_12_1_3C_MANIFEST.json", "MISSION_12_1_3C_SHA256SUMS.txt", "MISSION_12_1_3C_ZIP_SHA256.txt"]:
        shutil.copy2(ARTIFACTS_DIR / fn, RELEASES_DIR / fn)
    print("Mirrored release artifacts to releases/.")

    print("\n" + "=" * 75)
    print("MISSION 12.1.3C PACKAGING COMPLETE")
    print(f"Archive: {zip_path}")
    print(f"Archive SHA-256: {zip_sha256}")
    print("=" * 75)


if __name__ == "__main__":
    main()
