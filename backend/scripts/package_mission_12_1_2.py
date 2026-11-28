#!/usr/bin/env python3
"""Packaging and verification script for Mission 12.1.2.
Constructs a complete, tamper-evident release archive with manifest and SHA-256 checksums.
"""

import hashlib
import json
from pathlib import Path
import zipfile

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

RELEASE_FILES = [
    # Core remediated source files
    "backend/app/intelligence/provenance.py",
    "backend/app/intelligence/news_engine.py",
    "backend/app/intelligence/disclosure_engine.py",
    "backend/app/intelligence/disclosure_provider.py",
    "backend/app/intelligence/fundamental_engine.py",
    "backend/app/intelligence/fundamental_provider.py",
    "backend/app/intelligence/fundamental_models.py",
    "backend/app/intelligence/probabilistic_engine.py",
    "backend/app/intelligence/experiment_ledger.py",
    "backend/app/intelligence/fixtures/fundamental_fixtures.py",
    # Adversarial and regression test suites
    "backend/tests/test_fixture_isolation_adversarial.py",
    "backend/tests/test_fundamental_integrity_adversarial.py",
    "backend/tests/test_probabilistic_and_ledger_adversarial.py",
    "backend/tests/test_disclosure_integrity_adversarial.py",
    "backend/tests/test_holdout_validation_and_promotion.py",
    "backend/tests/test_experiment_ledger.py",
    "backend/tests/test_fundamental_intelligence.py",
    # Script itself
    "backend/scripts/package_mission_12_1_2.py",
    # All 12 Mission Reports
    "reports/MISSION_12_1_2_BASELINE_FORENSIC_AUDIT.md",
    "reports/MISSION_12_1_2_FIXTURE_ISOLATION_REPORT.md",
    "reports/MISSION_12_1_2_FUNDAMENTAL_INTEGRITY_REPORT.md",
    "reports/MISSION_12_1_2_FORECAST_INTEGRITY_REPORT.md",
    "reports/MISSION_12_1_2_EXPERIMENT_PROMOTION_REPORT.md",
    "reports/MISSION_12_1_2_DISCLOSURE_INTEGRITY_REPORT.md",
    "reports/MISSION_12_1_2_PROVIDER_FAILURE_MATRIX.md",
    "reports/MISSION_12_1_2_MODE_A_ADVERSARIAL_REPORT.md",
    "reports/MISSION_12_1_2_MODE_B_ADVERSARIAL_REPORT.md",
    "reports/MISSION_12_1_2_TEST_AND_REGRESSION_REPORT.md",
    "reports/MISSION_12_1_2_RELEASE_COMPLETENESS_REPORT.md",
    "reports/MISSION_12_1_2_FINAL_ACCEPTANCE_REPORT.md",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def main():
    releases_dir = PROJECT_ROOT / "releases"
    releases_dir.mkdir(parents=True, exist_ok=True)

    manifest_entries = []
    checksum_lines = []

    print(f"Packaging {len(RELEASE_FILES)} items for Mission 12.1.2 release...")

    # Validate that every single file exists
    for rel_path in RELEASE_FILES:
        full_path = PROJECT_ROOT / rel_path
        if not full_path.exists():
            raise FileNotFoundError(f"Missing required release file: {full_path}")
        size = full_path.stat().st_size
        digest = sha256_file(full_path)
        norm_path = rel_path.replace("\\", "/")
        manifest_entries.append({
            "path": norm_path,
            "size_bytes": size,
            "sha256": digest,
        })
        checksum_lines.append(f"{digest}  {norm_path}")

    # Write Manifest JSON
    manifest_path = releases_dir / "MISSION_12_1_2_MANIFEST.json"
    manifest_data = {
        "milestone": "Mission 12.1.2: Production Integrity Remediation & Adversarial Acceptance",
        "baseline_commit": "8389732a9308190720667d447659b6e62c091254",
        "total_files": len(manifest_entries),
        "files": manifest_entries,
    }
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2)
    print(f"Wrote manifest: {manifest_path}")

    # Write SHA256SUMS
    sums_path = releases_dir / "MISSION_12_1_2_SHA256SUMS.txt"
    with open(sums_path, "w", encoding="utf-8") as f:
        f.write("\n".join(checksum_lines) + "\n")
    print(f"Wrote checksums: {sums_path}")

    # Create ZIP archive
    zip_path = releases_dir / "MISSION_12_1_2_COMPLETE.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel_path in RELEASE_FILES:
            zf.write(PROJECT_ROOT / rel_path, arcname=rel_path.replace("\\", "/"))
        # Also include manifest and checksums
        zf.write(manifest_path, arcname="releases/MISSION_12_1_2_MANIFEST.json")
        zf.write(sums_path, arcname="releases/MISSION_12_1_2_SHA256SUMS.txt")

    # Verify ZIP integrity
    with zipfile.ZipFile(zip_path, "r") as zf:
        corrupted = zf.testzip()
        if corrupted is not None:
            raise ValueError(f"Corrupted entry in zip: {corrupted}")
    print(f"Verified ZIP archive integrity: {zip_path}")

    # Write ZIP SHA-256
    zip_hash = sha256_file(zip_path)
    zip_hash_path = releases_dir / "MISSION_12_1_2_ZIP_SHA256.txt"
    with open(zip_hash_path, "w", encoding="utf-8") as f:
        f.write(f"{zip_hash}  {zip_path.name}\n")
    print(f"Wrote ZIP SHA-256: {zip_hash}")
    print("Mission 12.1.2 release packaging complete and 100% verified!")


if __name__ == "__main__":
    main()
