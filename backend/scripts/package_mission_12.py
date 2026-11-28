import os
import sys
import hashlib
import json
import zipfile
import shutil
from pathlib import Path

DELIVERABLES_DIR = Path(r"D:\AI\Projects\ECHO\DELIVERABLES\MISSION_12")
DOCS_AUDIT_DIR = Path(r"D:\AI\Projects\ECHO\docs\audit\mission-12")

def sha256_file(filepath: Path) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()

def main():
    print("[1/5] Mirroring all reports to docs/audit/mission-12/...")
    DOCS_AUDIT_DIR.mkdir(parents=True, exist_ok=True)
    reports_dir = DELIVERABLES_DIR / "REPORTS"
    for rpt in reports_dir.glob("*.md"):
        dest = DOCS_AUDIT_DIR / rpt.name
        shutil.copy2(rpt, dest)
        print(f"  Mirrored: {rpt.name} -> {dest}")

    print("[2/5] Scanning files for Manifest & Checksums...")
    manifest_dir = DELIVERABLES_DIR / "MANIFEST"
    checksums_dir = DELIVERABLES_DIR / "CHECKSUMS"
    manifest_dir.mkdir(parents=True, exist_ok=True)
    checksums_dir.mkdir(parents=True, exist_ok=True)

    # Remove any existing zip to prevent recursive packaging
    zip_path = DELIVERABLES_DIR / "MISSION_12_COMPLETE.zip"
    if zip_path.exists():
        zip_path.unlink()

    # Collect files
    manifest = {
        "milestone": "MISSION_12",
        "title": "Institutional Research Signals & Multi-Layer Intelligence Expansion",
        "timestamp_ist": "2026-11-28T11:40:00+05:30",
        "files": []
    }

    checksum_lines = []

    for category in ["REPORTS", "EVIDENCE", "TEST_RESULTS"]:
        cat_dir = DELIVERABLES_DIR / category
        if not cat_dir.exists():
            continue
        for file in sorted(cat_dir.glob("*")):
            if file.is_file():
                rel_path = file.relative_to(DELIVERABLES_DIR).as_posix()
                file_hash = sha256_file(file)
                file_size = file.stat().st_size
                manifest["files"].append({
                    "path": rel_path,
                    "category": category,
                    "size_bytes": file_size,
                    "sha256": file_hash
                })
                checksum_lines.append(f"{file_hash}  {rel_path}")

    # Write manifest
    manifest_file = manifest_dir / "MISSION_12_FILE_MANIFEST.json"
    with open(manifest_file, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(f"  Generated: {manifest_file}")

    # Add manifest to checksums
    manifest_hash = sha256_file(manifest_file)
    checksum_lines.append(f"{manifest_hash}  MANIFEST/{manifest_file.name}")

    # Write checksums
    checksum_file = checksums_dir / "MISSION_12_SHA256SUMS.txt"
    with open(checksum_file, "w", encoding="utf-8") as f:
        f.write("\n".join(checksum_lines) + "\n")
    print(f"  Generated: {checksum_file}")

    print("[3/5] Building MISSION_12_COMPLETE.zip...")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for folder in ["REPORTS", "EVIDENCE", "TEST_RESULTS", "MANIFEST", "CHECKSUMS"]:
            f_dir = DELIVERABLES_DIR / folder
            for f in sorted(f_dir.glob("*")):
                if f.is_file():
                    arcname = f"{folder}/{f.name}"
                    zf.write(f, arcname)
                    print(f"  Added to ZIP: {arcname}")

    print("[4/5] Testing ZIP integrity...")
    with zipfile.ZipFile(zip_path, "r") as zf:
        bad_file = zf.testzip()
        if bad_file:
            print(f"ERROR: Corrupt file in ZIP: {bad_file}")
            sys.exit(1)
        print("  ZIP test passed: 0 CRC errors.")

    print("[5/5] Computing ZIP SHA-256...")
    zip_hash = sha256_file(zip_path)
    zip_checksum_file = checksums_dir / "ZIP_SHA256SUM.txt"
    with open(zip_checksum_file, "w", encoding="utf-8") as f:
        f.write(f"{zip_hash}  MISSION_12_COMPLETE.zip\n")
    print(f"  ZIP SHA-256: {zip_hash}")
    print(f"  Written to: {zip_checksum_file}")
    print("\nMISSION 12 DELIVERABLES PACKAGED SUCCESSFULLY!")

if __name__ == "__main__":
    main()
