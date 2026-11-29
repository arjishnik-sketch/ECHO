"""ECHO Intelligence — Mission 13.2.2 Packaging & Integrity Release Script.

Builds the complete release archive for Mission 13.2.2:
- Validates that all required reports, raw test logs, test outputs, and corrected source files exist.
- Computes SHA-256 and byte sizes for all packaged files.
- Writes MISSION_13_2_2_MANIFEST.json and MISSION_13_2_2_SHA256SUMS.txt.
- Compresses everything into MISSION_13_2_2_COMPLETE.zip.
- Reopens the archive in Python using zipfile.ZipFile:
  - Verifies every member's CRC32.
  - Extracts each member into memory and verifies its SHA-256 against the manifest.
  - Logs the verification output to MIRROR_VERIFICATION.txt.
- Computes and writes MISSION_13_2_2_ZIP_SHA256.txt.
- Mirrors release artifacts to releases/ and releases/mission_13_2_2/.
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

REPORTS_DIR = os.path.join(PROJECT_ROOT, "reports", "missions", "mission_13_2_2")
RELEASES_DIR = os.path.join(PROJECT_ROOT, "releases")
RELEASES_M13_2_2_DIR = os.path.join(RELEASES_DIR, "mission_13_2_2")

os.makedirs(REPORTS_DIR, exist_ok=True)
os.makedirs(RELEASES_DIR, exist_ok=True)
os.makedirs(RELEASES_M13_2_2_DIR, exist_ok=True)

PACKAGED_FILES = [
    # 1. Mission 13.2.2 Reports
    "reports/missions/mission_13_2_2/MISSION_13_2_2_BASELINE_REPORT.md",
    "reports/missions/mission_13_2_2/MISSION_13_2_2_FINDINGS_REGISTER.md",
    "reports/missions/mission_13_2_2/MISSION_13_2_2_TELEMETRY_REMEDIATION_REPORT.md",
    "reports/missions/mission_13_2_2/MISSION_13_2_2_PROVIDER_VALIDATION_REPORT.md",
    "reports/missions/mission_13_2_2/MISSION_13_2_2_VAR_ACCOUNTING_REPORT.md",
    "reports/missions/mission_13_2_2/MISSION_13_2_2_MARKET_REGIME_AND_VIX_FRESHNESS_REPORT.md",
    "reports/missions/mission_13_2_2/MISSION_13_2_2_FRONTEND_COMPONENT_TEST_REPORT.md",
    "reports/missions/mission_13_2_2/MISSION_13_2_2_RESIDUAL_RISK_REPORT.md",
    "reports/missions/mission_13_2_2/MISSION_13_2_2_FINAL_ACCEPTANCE_REPORT.md",
    # 2. Raw Provider Output Logs & Test Summaries
    "reports/missions/mission_13_2_2/raw_provider_logs/finnhub_validation.log",
    "reports/missions/mission_13_2_2/raw_provider_logs/nse_official_reports_validation.log",
    "reports/missions/mission_13_2_2/raw_provider_logs/stooq_validation.log",
    "reports/missions/mission_13_2_2/raw_provider_logs/tejhq_validation.log",
    "reports/missions/mission_13_2_2/raw_provider_logs/twelve_data_validation.log",
    "reports/missions/mission_13_2_2/raw_provider_logs/yahoo_finance_validation.log",
    "reports/missions/mission_13_2_2/raw_provider_logs/PROVIDER_REPORT_TABLE.md",
    "reports/missions/mission_13_2_2/raw_provider_logs/PROVIDER_TEST_SUMMARY.json",
    # 3. Test & Build Outputs
    "reports/missions/mission_13_2_2/FULL_BACKEND_TEST_OUTPUT.txt",
    "reports/missions/mission_13_2_2/FRONTEND_LINT_OUTPUT.txt",
    "reports/missions/mission_13_2_2/FRONTEND_TYPECHECK_OUTPUT.txt",
    "reports/missions/mission_13_2_2/FRONTEND_BUILD_OUTPUT.txt",
    "reports/missions/mission_13_2_2/FRONTEND_TEST_OUTPUT.txt",
    # 4. Corrected Source Files & Tests
    "backend/app/api/v1/endpoints/market_data.py",
    "backend/scripts/test_market_data_providers.py",
    "backend/tests/test_portfolio_var_deterministic.py",
    "backend/tests/test_provider_telemetry_validation.py",
    "backend/tests/test_market_regime_and_vix_freshness.py",
    "backend/tests/test_mission_13_1_endpoints.py",
    "apps/web/lib/api.ts",
    "apps/web/context/ProviderContext.tsx",
    "apps/web/components/terminal/MarketRegimeWidget.tsx",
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
    print("ECHO INTELLIGENCE — MISSION 13.2.2 RELEASE PACKAGING & INTEGRITY VERIFICATION")
    print("=" * 80)

    # 1. Validate existence of all files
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

    # 2. Write Manifest & SHA256SUMS
    manifest_data = {
        "mission": "13.2.2",
        "description": "Final Telemetry, Quantitative Accounting & Component-Level Verification",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "total_files": len(manifest_entries),
        "files": manifest_entries,
    }

    manifest_path = os.path.join(REPORTS_DIR, "MISSION_13_2_2_MANIFEST.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2)
    print(f"Wrote {manifest_path}")

    sums_path = os.path.join(REPORTS_DIR, "MISSION_13_2_2_SHA256SUMS.txt")
    with open(sums_path, "w", encoding="utf-8") as f:
        f.writelines(sums_lines)
    print(f"Wrote {sums_path}")

    # 3. Create ZIP Archive
    zip_path = os.path.join(REPORTS_DIR, "MISSION_13_2_2_COMPLETE.zip")
    print(f"Creating release archive: {zip_path}")
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        zf.write(manifest_path, "MISSION_13_2_2_MANIFEST.json")
        zf.write(sums_path, "MISSION_13_2_2_SHA256SUMS.txt")
        for rel_path in PACKAGED_FILES:
            full_path = os.path.join(PROJECT_ROOT, rel_path.replace("/", os.sep))
            zf.write(full_path, rel_path)

    zip_size = os.path.getsize(zip_path)
    zip_sha = sha256_of_file(zip_path)
    print(f"Archive created. Size: {zip_size:,} bytes | SHA-256: {zip_sha}")

    # Write ZIP SHA-256 file
    zip_sha_file = os.path.join(REPORTS_DIR, "MISSION_13_2_2_ZIP_SHA256.txt")
    with open(zip_sha_file, "w", encoding="utf-8") as f:
        f.write(f"{zip_sha}  MISSION_13_2_2_COMPLETE.zip\n")
    print(f"Wrote {zip_sha_file}")

    # 4. Mandatory Reopen & Integrity Verification
    print("Reopening archive to verify CRC32 and SHA-256 hashes against manifest...")
    mirror_log_lines = []
    mirror_log_lines.append("ECHO INTELLIGENCE — MISSION 13.2.2 ARCHIVE & MIRROR INTEGRITY VERIFICATION\n")
    mirror_log_lines.append(f"Timestamp UTC: {datetime.now(timezone.utc).isoformat()}\n")
    mirror_log_lines.append(f"Archive File: MISSION_13_2_2_COMPLETE.zip\n")
    mirror_log_lines.append(f"Archive Size: {zip_size:,} bytes\n")
    mirror_log_lines.append(f"Archive SHA-256: {zip_sha}\n")
    mirror_log_lines.append("-" * 80 + "\n")

    manifest_map = {entry["path"]: entry["sha256"] for entry in manifest_entries}

    with zipfile.ZipFile(zip_path, "r") as zf:
        # CRC32 test
        first_bad = zf.testzip()
        if first_bad is not None:
            raise RuntimeError(f"Archive CRC32 corruption detected on member: {first_bad}")
        mirror_log_lines.append("CRC32 Verification: ALL MEMBERS PASSED (testzip() returned None)\n\n")

        # Member by member extraction and sha256 verification
        verified_count = 0
        for info in zf.infolist():
            member_bytes = zf.read(info.filename)
            computed_sha = sha256_of_bytes(member_bytes)
            crc32_hex = f"{info.CRC:08X}"
            
            if info.filename in manifest_map:
                expected_sha = manifest_map[info.filename]
                if computed_sha != expected_sha:
                    raise RuntimeError(f"SHA-256 mismatch for {info.filename}: expected {expected_sha}, got {computed_sha}")
                status_str = "MATCH"
                verified_count += 1
            else:
                status_str = "METADATA_MEMBER"

            mirror_log_lines.append(
                f"[{status_str}] {info.filename:<70} CRC32: 0x{crc32_hex} Size: {info.file_size:>8}B SHA-256: {computed_sha}\n"
            )

    mirror_log_lines.append("-" * 80 + "\n")
    mirror_log_lines.append(f"VERIFICATION SUCCESS: All {verified_count} manifest members verified against source checksums.\n")
    print(f"All {verified_count} archive members verified against manifest.")

    mirror_path = os.path.join(REPORTS_DIR, "MIRROR_VERIFICATION.txt")
    with open(mirror_path, "w", encoding="utf-8") as f:
        f.writelines(mirror_log_lines)
    print(f"Wrote {mirror_path}")

    # 5. Mirror to releases/ and releases/mission_13_2_2/
    print("Mirroring release files to releases/ and releases/mission_13_2_2/...")
    
    # Target 1: releases/ root
    shutil.copy2(zip_path, os.path.join(RELEASES_DIR, "MISSION_13_2_2_COMPLETE.zip"))
    shutil.copy2(manifest_path, os.path.join(RELEASES_DIR, "MISSION_13_2_2_MANIFEST.json"))
    shutil.copy2(sums_path, os.path.join(RELEASES_DIR, "MISSION_13_2_2_SHA256SUMS.txt"))
    shutil.copy2(zip_sha_file, os.path.join(RELEASES_DIR, "MISSION_13_2_2_ZIP_SHA256.txt"))
    shutil.copy2(mirror_path, os.path.join(RELEASES_DIR, "MIRROR_VERIFICATION.txt"))

    # Target 2: releases/mission_13_2_2/
    shutil.copy2(zip_path, os.path.join(RELEASES_M13_2_2_DIR, "MISSION_13_2_2_COMPLETE.zip"))
    shutil.copy2(manifest_path, os.path.join(RELEASES_M13_2_2_DIR, "MISSION_13_2_2_MANIFEST.json"))
    shutil.copy2(sums_path, os.path.join(RELEASES_M13_2_2_DIR, "MISSION_13_2_2_SHA256SUMS.txt"))
    shutil.copy2(zip_sha_file, os.path.join(RELEASES_M13_2_2_DIR, "MISSION_13_2_2_ZIP_SHA256.txt"))
    shutil.copy2(mirror_path, os.path.join(RELEASES_M13_2_2_DIR, "MIRROR_VERIFICATION.txt"))

    # Also mirror reports and logs
    for fname in os.listdir(REPORTS_DIR):
        src_f = os.path.join(REPORTS_DIR, fname)
        if os.path.isfile(src_f):
            shutil.copy2(src_f, os.path.join(RELEASES_M13_2_2_DIR, fname))

    print("Release package successfully mirrored.")
    print("=" * 80)
    print("MISSION 13.2.2 PACKAGING COMPLETE & CRYPTOGRAPHICALLY VERIFIED")
    print("=" * 80)


if __name__ == "__main__":
    main()
