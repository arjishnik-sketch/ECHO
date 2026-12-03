"""ECHO Intelligence — Mission 13.2.3 Packaging & Integrity Release Script.

Builds the complete release archive for Mission 13.2.3:
- Validates that all required reports, raw provider logs, test/build outputs, and changed source/test files exist.
- Computes SHA-256 and byte sizes for all packaged files.
- Writes MISSION_13_2_3_MANIFEST.json and MISSION_13_2_3_SHA256SUMS.txt.
- Compresses everything into releases/mission_13_2_3/MISSION_13_2_3_COMPLETE.zip.
- Reopens the archive in Python using zipfile.ZipFile:
  - Verifies every member's CRC32 via testzip().
  - Extracts every member into memory and verifies its SHA-256 against the manifest.
  - Logs full verification results to MIRROR_VERIFICATION.txt.
- Generates external MISSION_13_2_3_ZIP_SHA256.txt and independently re-verifies the ZIP file hash against it.
- Mirrors release metadata and logs to reports/missions/mission_13_2_3/ and releases/mission_13_2_3/.
"""

import hashlib
import json
import os
import shutil
import sys
import zipfile
from datetime import datetime, timezone

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, "..", ".."))

REPORTS_DIR = os.path.join(PROJECT_ROOT, "reports", "missions", "mission_13_2_3")
RELEASES_M13_2_3_DIR = os.path.join(PROJECT_ROOT, "releases", "mission_13_2_3")

os.makedirs(REPORTS_DIR, exist_ok=True)
os.makedirs(RELEASES_M13_2_3_DIR, exist_ok=True)

PACKAGED_FILES = [
    # 1. Mission 13.2.3 Reports
    "reports/missions/mission_13_2_3/MISSION_13_2_3_BASELINE_REPORT.md",
    "reports/missions/mission_13_2_3/MISSION_13_2_3_FINDINGS_REGISTER.md",
    "reports/missions/mission_13_2_3/MISSION_13_2_3_TWELVE_DATA_REMEDIATION_REPORT.md",
    "reports/missions/mission_13_2_3/MISSION_13_2_3_NSE_VALIDATION_REPORT.md",
    "reports/missions/mission_13_2_3/MISSION_13_2_3_YAHOO_PROVENANCE_FRESHNESS_REPORT.md",
    "reports/missions/mission_13_2_3/MISSION_13_2_3_PROVIDER_VALIDATION_RECONCILIATION_REPORT.md",
    "reports/missions/mission_13_2_3/MISSION_13_2_3_FRONTEND_COMPONENT_TEST_REPORT.md",
    "reports/missions/mission_13_2_3/MISSION_13_2_3_RESIDUAL_RISK_REPORT.md",
    "reports/missions/mission_13_2_3/MISSION_13_2_3_FINAL_ACCEPTANCE_REPORT.md",
    # 2. Raw Provider Logs & Summaries
    "reports/missions/mission_13_2_3/raw_provider_logs/HARNESS_RUN_OUTPUT.txt",
    "reports/missions/mission_13_2_3/raw_provider_logs/PROVIDER_REPORT_TABLE.md",
    "reports/missions/mission_13_2_3/raw_provider_logs/PROVIDER_TEST_SUMMARY.json",
    "reports/missions/mission_13_2_3/raw_provider_logs/finnhub_validation.log",
    "reports/missions/mission_13_2_3/raw_provider_logs/nse_official_reports_validation.log",
    "reports/missions/mission_13_2_3/raw_provider_logs/stooq_validation.log",
    "reports/missions/mission_13_2_3/raw_provider_logs/tejhq_validation.log",
    "reports/missions/mission_13_2_3/raw_provider_logs/twelve_data_validation.log",
    "reports/missions/mission_13_2_3/raw_provider_logs/yahoo_finance_validation.log",
    # 3. Regression Test & Build Outputs
    "reports/missions/mission_13_2_3/TARGETED_BACKEND_TESTS.txt",
    "reports/missions/mission_13_2_3/FULL_BACKEND_TEST_OUTPUT.txt",
    "reports/missions/mission_13_2_3/FRONTEND_COMPONENT_TEST_OUTPUT.txt",
    "reports/missions/mission_13_2_3/FRONTEND_STATE_MACHINE_TEST_OUTPUT.txt",
    "reports/missions/mission_13_2_3/FRONTEND_TEST_OUTPUT.txt",
    "reports/missions/mission_13_2_3/FRONTEND_DATA_AUDIT_OUTPUT.txt",
    "reports/missions/mission_13_2_3/FRONTEND_LINT_OUTPUT.txt",
    "reports/missions/mission_13_2_3/FRONTEND_TYPECHECK_OUTPUT.txt",
    "reports/missions/mission_13_2_3/FRONTEND_BUILD_OUTPUT.txt",
    # 4. Changed Source Files & Test Files
    "backend/app/schemas/candle.py",
    "backend/app/providers/yfinance_provider.py",
    "backend/app/api/v1/endpoints/market_data.py",
    "backend/scripts/test_market_data_providers.py",
    "backend/scripts/package_mission_13_2_3.py",
    "backend/tests/test_provider_telemetry_validation.py",
    "backend/tests/test_provider_report_semantics.py",
    "backend/tests/test_provider_qualification.py",
    "backend/tests/test_portfolio_var_deterministic.py",
    "backend/tests/test_market_regime_and_vix_freshness.py",
    "backend/tests/test_mission_13_1_endpoints.py",
    "apps/web/lib/api.ts",
    "apps/web/tests/actual_components.test.tsx",
    "apps/web/tests/freshness_state_machine.test.mjs",
    "apps/web/package.json",
]


def sha256_of_bytes(data: bytes) -> str:
    h = hashlib.sha256()
    h.update(data)
    return h.hexdigest()


def sha256_of_file(filepath: str) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def main():
    print("=" * 80)
    print("ECHO INTELLIGENCE — MISSION 13.2.3 RELEASE PACKAGING & INTEGRITY VERIFICATION")
    print("=" * 80)

    missing = []
    manifest_entries = []
    sums_lines = []

    for rel_path in PACKAGED_FILES:
        full_path = os.path.join(PROJECT_ROOT, rel_path.replace("/", os.sep))
        if not os.path.isfile(full_path):
            missing.append(rel_path)
        else:
            file_sha = sha256_of_file(full_path)
            file_size = os.path.getsize(full_path)
            manifest_entries.append({
                "path": rel_path,
                "sha256": file_sha,
                "size_bytes": file_size,
            })
            sums_lines.append(f"{file_sha}  {rel_path}\n")

    if missing:
        print(f"CRITICAL ERROR: {len(missing)} required files are missing:")
        for m in missing:
            print(f"  - {m}")
        sys.exit(1)

    print(f"Verified existence of all {len(PACKAGED_FILES)} required packaged files.")

    # Write Manifest & SHA256SUMS inside releases/mission_13_2_3/ (and reports copy)
    manifest_data = {
        "mission": "13.2.3",
        "description": "Provider Payload Completeness & Evidence-Accurate Acceptance",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "total_payload_files": len(manifest_entries),
        "files": manifest_entries,
    }

    manifest_path = os.path.join(RELEASES_M13_2_3_DIR, "MISSION_13_2_3_MANIFEST.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2)

    sums_path = os.path.join(RELEASES_M13_2_3_DIR, "MISSION_13_2_3_SHA256SUMS.txt")
    with open(sums_path, "w", encoding="utf-8") as f:
        f.writelines(sums_lines)

    # Build ZIP Archive at releases/mission_13_2_3/MISSION_13_2_3_COMPLETE.zip
    zip_path = os.path.join(RELEASES_M13_2_3_DIR, "MISSION_13_2_3_COMPLETE.zip")
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        zf.write(manifest_path, "MISSION_13_2_3_MANIFEST.json")
        zf.write(sums_path, "MISSION_13_2_3_SHA256SUMS.txt")
        for rel_path in PACKAGED_FILES:
            full_path = os.path.join(PROJECT_ROOT, rel_path.replace("/", os.sep))
            zf.write(full_path, rel_path)

    zip_size = os.path.getsize(zip_path)
    zip_sha = sha256_of_file(zip_path)

    # Write external ZIP SHA-256 file and independently verify it
    zip_sha_file = os.path.join(RELEASES_M13_2_3_DIR, "MISSION_13_2_3_ZIP_SHA256.txt")
    with open(zip_sha_file, "w", encoding="utf-8") as f:
        f.write(f"{zip_sha}  MISSION_13_2_3_COMPLETE.zip\n")

    with open(zip_sha_file, "r", encoding="utf-8") as f:
        recorded_zip_sha = f.read().strip().split()[0]
    recomputed_zip_sha = sha256_of_file(zip_path)
    if recorded_zip_sha != recomputed_zip_sha:
        raise RuntimeError(f"ZIP SHA-256 verification failed: {recorded_zip_sha} != {recomputed_zip_sha}")

    # Reopen archive, verify CRC32, extract every member and verify SHA-256 against manifest
    manifest_map = {entry["path"]: (entry["sha256"], entry["size_bytes"]) for entry in manifest_entries}
    mirror_lines = [
        "ECHO INTELLIGENCE — MISSION 13.2.3 ARCHIVE & MIRROR INTEGRITY VERIFICATION\n",
        f"Timestamp UTC: {datetime.now(timezone.utc).isoformat()}\n",
        f"Archive Path: releases/mission_13_2_3/MISSION_13_2_3_COMPLETE.zip\n",
        f"Archive Size: {zip_size:,} bytes\n",
        f"Archive SHA-256 (Independently Verified): {recomputed_zip_sha}\n",
        "-" * 80 + "\n",
    ]

    with zipfile.ZipFile(zip_path, "r") as zf:
        first_bad = zf.testzip()
        if first_bad is not None:
            raise RuntimeError(f"Archive CRC32 corruption on member: {first_bad}")
        mirror_lines.append("CRC32 Verification: ALL MEMBERS PASSED (testzip() returned None)\n\n")

        verified_count = 0
        for info in zf.infolist():
            member_bytes = zf.read(info.filename)
            computed_sha = sha256_of_bytes(member_bytes)
            computed_size = len(member_bytes)
            crc32_hex = f"{info.CRC:08X}"

            if info.filename in manifest_map:
                exp_sha, exp_size = manifest_map[info.filename]
                if computed_sha != exp_sha or computed_size != exp_size:
                    raise RuntimeError(
                        f"Manifest mismatch for {info.filename}: "
                        f"sha {computed_sha} vs {exp_sha}, size {computed_size} vs {exp_size}"
                    )
                status_str = "MATCH"
                verified_count += 1
            else:
                status_str = "ARCHIVE_INDEX"

            mirror_lines.append(
                f"[{status_str}] {info.filename:<76} CRC32: 0x{crc32_hex} Size: {computed_size:>8}B SHA-256: {computed_sha}\n"
            )

    if verified_count != len(PACKAGED_FILES):
        raise RuntimeError(f"Verified count {verified_count} != packaged count {len(PACKAGED_FILES)}")

    mirror_lines.append("-" * 80 + "\n")
    mirror_lines.append(
        f"VERIFICATION SUCCESS: All {verified_count} manifest payload files extracted and matched SHA-256 + byte size.\n"
    )
    mirror_lines.append(f"EXTERNAL ZIP SHA-256 VERIFICATION: PASSED ({recomputed_zip_sha}).\n")

    mirror_path = os.path.join(RELEASES_M13_2_3_DIR, "MIRROR_VERIFICATION.txt")
    with open(mirror_path, "w", encoding="utf-8") as f:
        f.writelines(mirror_lines)

    # Mirror metadata files to reports/missions/mission_13_2_3/ for easy audit access
    for extra in (manifest_path, sums_path, zip_sha_file, mirror_path):
        shutil.copy2(extra, os.path.join(REPORTS_DIR, os.path.basename(extra)))

    print(f"Archive created: {zip_path} ({zip_size:,} bytes)")
    print(f"ZIP SHA-256: {recomputed_zip_sha}")
    print(f"Verified all {verified_count} archive members against manifest + external ZIP SHA-256.")
    print("=" * 80)


if __name__ == "__main__":
    main()
