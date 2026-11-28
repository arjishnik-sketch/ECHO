"""Package Mission 12.1 deliverables into a release zip and produce manifest and checksums."""

import os
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path("D:/AI/Projects/ECHO")
RELEASES_DIR = ROOT / "releases"
REPORTS_DIR = ROOT / "reports"

def sha256_file(filepath: Path) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()

def main():
    RELEASES_DIR.mkdir(parents=True, exist_ok=True)
    
    zip_path = RELEASES_DIR / "MISSION_12_1_COMPLETE.zip"
    manifest_path = RELEASES_DIR / "MISSION_12_1_MANIFEST.json"
    sums_path = RELEASES_DIR / "MISSION_12_1_SHA256SUMS.txt"
    zip_sha_path = RELEASES_DIR / "MISSION_12_1_ZIP_SHA256.txt"

    print("Packaging Mission 12.1 deliverables...")

    # Files to include in zip
    files_to_pack = []

    # 1. All Mission 12.1 reports
    for report in sorted(REPORTS_DIR.glob("MISSION_12_1_*.md")):
        files_to_pack.append(report)

    # 2. Key provenance, engine, provider, and test files
    code_files = [
        ROOT / "backend/app/intelligence/provenance.py",
        ROOT / "backend/app/intelligence/fixtures/__init__.py",
        ROOT / "backend/app/intelligence/fixtures/news_fixtures.py",
        ROOT / "backend/app/intelligence/fixtures/disclosure_fixtures.py",
        ROOT / "backend/app/intelligence/fixtures/fundamental_fixtures.py",
        ROOT / "backend/app/intelligence/news_provider.py",
        ROOT / "backend/app/intelligence/disclosure_provider.py",
        ROOT / "backend/app/intelligence/fundamental_provider.py",
        ROOT / "backend/app/intelligence/news_engine.py",
        ROOT / "backend/app/intelligence/disclosure_engine.py",
        ROOT / "backend/app/intelligence/fundamental_engine.py",
        ROOT / "backend/app/intelligence/probabilistic_engine.py",
        ROOT / "backend/app/intelligence/experiment_ledger.py",
        ROOT / "backend/app/streaming/aggregator.py",
        ROOT / "backend/app/scanner/service.py",
        ROOT / "backend/tests/test_provenance_and_fixture_isolation.py",
        ROOT / "backend/tests/test_holdout_validation_and_promotion.py",
        ROOT / "backend/tests/test_timezone_and_coverage_reconciliation.py",
    ]
    for cf in code_files:
        if cf.exists():
            files_to_pack.append(cf)

    # Build ZIP
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in files_to_pack:
            arcname = f.relative_to(ROOT).as_posix()
            zf.write(f, arcname=arcname)
            print(f"  Added: {arcname}")

    # Verify ZIP integrity
    with zipfile.ZipFile(zip_path, "r") as zf:
        bad_file = zf.testzip()
        if bad_file:
            raise RuntimeError(f"Zip corrupted at file: {bad_file}")
    print("Zip integrity verified successfully.")

    # Generate Manifest & Checksums
    manifest_entries = []
    sums_lines = []

    for f in files_to_pack:
        rel_path = f.relative_to(ROOT).as_posix()
        file_sha = sha256_file(f)
        file_size = f.stat().st_size
        manifest_entries.append({
            "path": rel_path,
            "bytes": file_size,
            "sha256": file_sha,
        })
        sums_lines.append(f"{file_sha}  {rel_path}\n")

    manifest_data = {
        "milestone": "Mission 12.1",
        "description": "Real Data Integration & Forecast Calibration Integrity",
        "file_count": len(files_to_pack),
        "files": manifest_entries,
    }

    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2)

    with open(sums_path, "w", encoding="utf-8") as f:
        f.writelines(sums_lines)

    zip_hash = sha256_file(zip_path)
    with open(zip_sha_path, "w", encoding="utf-8") as f:
        f.write(f"{zip_hash}  MISSION_12_1_COMPLETE.zip\n")

    print(f"Manifest written to: {manifest_path}")
    print(f"Checksums written to: {sums_path}")
    print(f"ZIP SHA-256: {zip_hash}")

if __name__ == "__main__":
    main()
