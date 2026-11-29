"""ECHO Intelligence — Mission 13.2 Packaging & Integrity Release Script.

Builds the complete release archive for Mission 13.2:
- Validates that all required reports, raw test logs, scripts, and corrected source files exist.
- Computes SHA-256 and byte sizes for all packaged files.
- Writes MISSION_13_2_MANIFEST.json and MISSION_13_2_SHA256SUMS.txt.
- Compresses everything into MISSION_13_2_COMPLETE.zip.
- Verifies archive integrity (CRC32 and decompress test).
- Computes and writes MISSION_13_2_ZIP_SHA256.txt.
- Copies release artifacts to releases/ and releases/mission_13_2/.
"""

import os
import sys
import json
import hashlib
import zipfile
import shutil
from datetime import datetime, timezone

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, "..", ".."))

REPORTS_DIR = os.path.join(PROJECT_ROOT, "reports", "missions", "mission_13_2")
RELEASES_DIR = os.path.join(PROJECT_ROOT, "releases")
RELEASES_M13_2_DIR = os.path.join(RELEASES_DIR, "mission_13_2")

os.makedirs(REPORTS_DIR, exist_ok=True)
os.makedirs(RELEASES_DIR, exist_ok=True)
os.makedirs(RELEASES_M13_2_DIR, exist_ok=True)

PACKAGED_FILES = [
    # 1. Mission 13.2 Reports
    "reports/missions/mission_13_2/MISSION_13_2_BASELINE_REPORT.md",
    "reports/missions/mission_13_2/MISSION_13_2_FINDINGS_REGISTER.md",
    "reports/missions/mission_13_2/MISSION_13_2_REMEDIATION_REPORT.md",
    "reports/missions/mission_13_2/MISSION_13_2_PROVIDER_VALIDATION_REPORT.md",
    "reports/missions/mission_13_2/MISSION_13_2_VAR_VALIDATION_REPORT.md",
    "reports/missions/mission_13_2/MISSION_13_2_MARKET_REGIME_VALIDATION_REPORT.md",
    "reports/missions/mission_13_2/MISSION_13_2_TELEMETRY_AND_FRESHNESS_REPORT.md",
    "reports/missions/mission_13_2/MISSION_13_2_FRONTEND_AUDIT_REPORT.md",
    "reports/missions/mission_13_2/MISSION_13_2_LICENSING_EVIDENCE_REGISTER.md",
    "reports/missions/mission_13_2/MISSION_13_2_TEST_REPORT.md",
    "reports/missions/mission_13_2/MISSION_13_2_LIMITATIONS_AND_RESIDUAL_RISKS.md",
    "reports/missions/mission_13_2/MISSION_13_2_FINAL_ACCEPTANCE_REPORT.md",
    # 2. Raw Test Outputs
    "reports/missions/mission_13_2/MISSION_13_2_RAW_TEST_OUTPUTS/PROVIDER_TEST_SUMMARY.json",
    # 3. Corrected Backend Endpoints & Scripts
    "backend/app/api/v1/endpoints/market_data.py",
    "backend/scripts/test_market_data_providers.py",
    "backend/scripts/audit_frontend_financial_data.py",
    "backend/scripts/package_mission_13_2.py",
    # 4. Deterministic & Adversarial Test Suites
    "backend/tests/test_portfolio_var_deterministic.py",
    "backend/tests/test_audit_frontend_financial_data.py",
    "backend/tests/test_mission_13_1_endpoints.py",
    # 5. Corrected Frontend Components & API
    "apps/web/lib/api.ts",
    "apps/web/components/terminal/MarketTickerRibbon.tsx",
    "apps/web/components/terminal/WatchlistPanel.tsx",
    "apps/web/components/terminal/MarketRegimeWidget.tsx",
    "apps/web/components/DataSourceMonitor.tsx",
    "apps/web/app/portfolio/page.tsx",
]


def sha256_file(filepath: str) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def main():
    print("=" * 80)
    print("ECHO Intelligence — Mission 13.2 Release Packaging & Verification")
    print("=" * 80)

    # 1. Verify existence of all packaged files
    missing = []
    for rel_path in PACKAGED_FILES:
        full_path = os.path.join(PROJECT_ROOT, rel_path)
        if not os.path.exists(full_path):
            missing.append(rel_path)

    if missing:
        print(f"ERROR: Missing {len(missing)} required files:")
        for m in missing:
            print(f"  - {m}")
        sys.exit(1)

    print(f"All {len(PACKAGED_FILES)} package files verified present.")

    # 2. Build Manifest and SHA256 sums
    manifest_entries = []
    sha256_lines = []

    for rel_path in PACKAGED_FILES:
        full_path = os.path.join(PROJECT_ROOT, rel_path)
        file_sha = sha256_file(full_path)
        file_size = os.path.getsize(full_path)

        manifest_entries.append({
            "path": rel_path.replace("\\", "/"),
            "sha256": file_sha,
            "size_bytes": file_size,
        })
        sha256_lines.append(f"{file_sha}  {rel_path.replace(os.sep, '/')}\n")

    # Write SHA256SUMS.txt
    sha256_path = os.path.join(REPORTS_DIR, "MISSION_13_2_SHA256SUMS.txt")
    with open(sha256_path, "w", encoding="utf-8") as f:
        f.writelines(sha256_lines)
    print(f"Wrote {sha256_path}")

    # Write MANIFEST.json
    manifest_data = {
        "mission": "13.2",
        "title": "Quantitative Data Integrity, Analytical Validation & Telemetry Remediation",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "total_files": len(manifest_entries),
        "files": manifest_entries,
    }
    manifest_path = os.path.join(REPORTS_DIR, "MISSION_13_2_MANIFEST.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2)
    print(f"Wrote {manifest_path}")

    # 3. Create ZIP archive
    zip_path = os.path.join(REPORTS_DIR, "MISSION_13_2_COMPLETE.zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel_path in PACKAGED_FILES:
            full_path = os.path.join(PROJECT_ROOT, rel_path)
            zf.write(full_path, arcname=rel_path.replace("\\", "/"))

        # Also add manifest and sha256 sums to archive root
        zf.write(sha256_path, arcname="MISSION_13_2_SHA256SUMS.txt")
        zf.write(manifest_path, arcname="MISSION_13_2_MANIFEST.json")

    zip_size = os.path.getsize(zip_path)
    print(f"Created ZIP: {zip_path} ({zip_size:,} bytes)")

    # 4. Verify ZIP archive integrity
    with zipfile.ZipFile(zip_path, "r") as zf:
        bad_file = zf.testzip()
        if bad_file:
            print(f"ERROR: Corrupted archive member: {bad_file}")
            sys.exit(1)
        print(f"Verified ZIP archive integrity ({len(zf.namelist())} items in archive, 0 errors).")

    # 5. Compute ZIP SHA256
    zip_sha = sha256_file(zip_path)
    zip_sha_path = os.path.join(REPORTS_DIR, "MISSION_13_2_ZIP_SHA256.txt")
    with open(zip_sha_path, "w", encoding="utf-8") as f:
        f.write(f"{zip_sha}\n")
    print(f"Wrote {zip_sha_path}: {zip_sha}")

    # 6. Mirror to releases/ and releases/mission_13_2/
    shutil.copy2(zip_path, os.path.join(RELEASES_DIR, "MISSION_13_2_COMPLETE.zip"))
    shutil.copy2(manifest_path, os.path.join(RELEASES_DIR, "MISSION_13_2_MANIFEST.json"))
    shutil.copy2(sha256_path, os.path.join(RELEASES_DIR, "MISSION_13_2_SHA256SUMS.txt"))
    shutil.copy2(zip_sha_path, os.path.join(RELEASES_DIR, "MISSION_13_2_ZIP_SHA256.txt"))

    shutil.copy2(zip_path, os.path.join(RELEASES_M13_2_DIR, "MISSION_13_2_COMPLETE.zip"))
    shutil.copy2(manifest_path, os.path.join(RELEASES_M13_2_DIR, "MISSION_13_2_MANIFEST.json"))
    shutil.copy2(sha256_path, os.path.join(RELEASES_M13_2_DIR, "MISSION_13_2_SHA256SUMS.txt"))
    shutil.copy2(zip_sha_path, os.path.join(RELEASES_M13_2_DIR, "MISSION_13_2_ZIP_SHA256.txt"))
    print("Mirrored release artifacts to releases/ and releases/mission_13_2/.")

    print("\n" + "=" * 80)
    print("MISSION 13.2 PACKAGING COMPLETE")
    print(f"Archive: {zip_path}")
    print(f"Archive SHA-256: {zip_sha}")
    print("=" * 80)


if __name__ == "__main__":
    main()
