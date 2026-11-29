"""ECHO Intelligence — Mission 13.1 Packaging & Integrity Release Script.

Builds the complete release archive for Mission 13.1:
- Validates that all required audit docs, reports, scripts, test logs, and corrected source files exist.
- Computes SHA-256 and byte sizes for all packaged files.
- Writes MISSION_13_1_MANIFEST.json and MISSION_13_1_SHA256SUMS.txt.
- Compresses everything into MISSION_13_1_COMPLETE.zip.
- Verifies archive integrity (CRC32 and decompress test).
- Computes and writes MISSION_13_1_ZIP_SHA256.txt.
- Copies release artifacts to releases/ directory.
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

ARTIFACTS_DIR = os.path.join(PROJECT_ROOT, "artifacts", "mission_13_1")
RELEASES_DIR = os.path.join(PROJECT_ROOT, "releases")
os.makedirs(ARTIFACTS_DIR, exist_ok=True)
os.makedirs(RELEASES_DIR, exist_ok=True)

PACKAGED_FILES = [
    # 1. Mission 13.1 Specification and Data Audits
    "docs/data/MISSION_13_1_SOURCE_AUDIT.md",
    "docs/data/MISSION_13_1_CROSS_PROVIDER_RECONCILIATION.md",
    "docs/data/MISSION_13_1_DATA_LICENSING_REVIEW.md",
    "docs/data/MISSION_13_1_MARKET_DATA_CONTRACT.md",
    "docs/data/MISSION_13_1_PROVIDER_VALIDATION.md",
    # 2. Mission 13.1 Reports
    "artifacts/mission_13_1/MISSION_13_1_IMPLEMENTATION_REPORT.md",
    "artifacts/mission_13_1/MISSION_13_1_TEST_REPORT.md",
    "artifacts/mission_13_1/MISSION_13_1_DATA_QUALITY_REPORT.md",
    "artifacts/mission_13_1/MISSION_13_1_VISUAL_QA_REPORT.md",
    "artifacts/mission_13_1/MISSION_13_1_KNOWN_LIMITATIONS.md",
    "artifacts/mission_13_1/MISSION_13_1_ACCEPTANCE_MATRIX.md",
    # 3. Raw Empirical Provider Logs
    "artifacts/mission_13_1/MISSION_13_1_PROVIDER_TEST_RAW_LOGS/PROVIDER_TEST_SUMMARY.json",
    "artifacts/mission_13_1/MISSION_13_1_PROVIDER_TEST_RAW_LOGS/yahoo_finance_validation.log",
    "artifacts/mission_13_1/MISSION_13_1_PROVIDER_TEST_RAW_LOGS/tejhq_validation.log",
    "artifacts/mission_13_1/MISSION_13_1_PROVIDER_TEST_RAW_LOGS/nse_official_reports_validation.log",
    "artifacts/mission_13_1/MISSION_13_1_PROVIDER_TEST_RAW_LOGS/twelve_data_validation.log",
    "artifacts/mission_13_1/MISSION_13_1_PROVIDER_TEST_RAW_LOGS/finnhub_validation.log",
    "artifacts/mission_13_1/MISSION_13_1_PROVIDER_TEST_RAW_LOGS/stooq_validation.log",
    # 4. Corrected Scripts
    "backend/scripts/audit_frontend_financial_data.py",
    "backend/scripts/test_market_data_providers.py",
    "backend/scripts/package_mission_13_1.py",
    # 5. Core Backend Services & Endpoints
    "backend/app/api/v1/endpoints/market_data.py",
    "backend/tests/test_mission_13_1_endpoints.py",
    # 6. Corrected Frontend Components & API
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
    print("=" * 75)
    print("ECHO Intelligence — Mission 13.1 Release Packaging")
    print("=" * 75)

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
    sha256_path = os.path.join(ARTIFACTS_DIR, "MISSION_13_1_SHA256SUMS.txt")
    with open(sha256_path, "w", encoding="utf-8") as f:
        f.writelines(sha256_lines)
    print(f"Wrote {sha256_path}")

    # Write MANIFEST.json
    manifest_data = {
        "mission": "13.1",
        "title": "Live Data Integrity, Provider Verification & Trading Terminal Correction",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "total_files": len(manifest_entries),
        "files": manifest_entries,
    }
    manifest_path = os.path.join(ARTIFACTS_DIR, "MISSION_13_1_MANIFEST.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2)
    print(f"Wrote {manifest_path}")

    # 3. Create ZIP archive
    zip_path = os.path.join(ARTIFACTS_DIR, "MISSION_13_1_COMPLETE.zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel_path in PACKAGED_FILES:
            full_path = os.path.join(PROJECT_ROOT, rel_path)
            zf.write(full_path, arcname=rel_path.replace("\\", "/"))

        # Also add manifest and sha256 sums to archive root
        zf.write(sha256_path, arcname="MISSION_13_1_SHA256SUMS.txt")
        zf.write(manifest_path, arcname="MISSION_13_1_MANIFEST.json")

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
    zip_sha_path = os.path.join(ARTIFACTS_DIR, "MISSION_13_1_ZIP_SHA256.txt")
    with open(zip_sha_path, "w", encoding="utf-8") as f:
        f.write(f"{zip_sha}\n")
    print(f"Wrote {zip_sha_path}: {zip_sha}")

    # 6. Mirror to releases/
    shutil.copy2(zip_path, os.path.join(RELEASES_DIR, "MISSION_13_1_COMPLETE.zip"))
    shutil.copy2(manifest_path, os.path.join(RELEASES_DIR, "MISSION_13_1_MANIFEST.json"))
    shutil.copy2(sha256_path, os.path.join(RELEASES_DIR, "MISSION_13_1_SHA256SUMS.txt"))
    shutil.copy2(zip_sha_path, os.path.join(RELEASES_DIR, "MISSION_13_1_ZIP_SHA256.txt"))
    print("Mirrored release artifacts to releases/.")

    print("\n" + "=" * 75)
    print("MISSION 13.1 PACKAGING COMPLETE")
    print(f"Archive: {zip_path}")
    print(f"Archive SHA-256: {zip_sha}")
    print("=" * 75)


if __name__ == "__main__":
    main()
