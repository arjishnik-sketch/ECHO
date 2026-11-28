"""
Packaging script for ECHO Intelligence Mission 10.
Generates:
1. MANIFEST/MISSION_10_FILE_MANIFEST.json
2. CHECKSUMS/MISSION_10_SHA256SUMS.txt
3. MISSION_10_COMPLETE.zip
4. CHECKSUMS/ZIP_SHA256SUM.txt
And verifies the ZIP using zipfile.testzip().
"""
import os
import sys
import hashlib
import json
import zipfile
from pathlib import Path

BASE_DIR = Path(r"D:\AI\Projects\ECHO\DELIVERABLES\MISSION_10")
MANIFEST_DIR = BASE_DIR / "MANIFEST"
CHECKSUMS_DIR = BASE_DIR / "CHECKSUMS"
ZIP_PATH = BASE_DIR / "MISSION_10_COMPLETE.zip"

MANIFEST_DIR.mkdir(parents=True, exist_ok=True)
CHECKSUMS_DIR.mkdir(parents=True, exist_ok=True)

def sha256_file(filepath: Path) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()

def main():
    print("--- MISSION 10 PACKAGING AND VERIFICATION ---")
    
    # 1. Collect all report, evidence, test result files
    include_dirs = ["REPORTS", "EVIDENCE", "TEST_RESULTS"]
    files_to_package = []
    
    for d in include_dirs:
        dir_path = BASE_DIR / d
        if dir_path.exists():
            for p in sorted(dir_path.rglob("*")):
                if p.is_file():
                    # Check for sensitive files
                    name_lower = p.name.lower()
                    if any(secret in name_lower for secret in [".env", "key", "secret", "token", "password"]):
                        print(f"Skipping potential sensitive file: {p}")
                        continue
                    files_to_package.append(p)
    
    print(f"Total candidate files to package: {len(files_to_package)}")
    
    # 2. Build file manifest and checksums list
    manifest = []
    checksum_lines = []
    
    for f in files_to_package:
        rel_path = f.relative_to(BASE_DIR).as_posix()
        size_bytes = f.stat().st_size
        f_hash = sha256_file(f)
        manifest.append({
            "relative_path": rel_path,
            "size_bytes": size_bytes,
            "sha256": f_hash
        })
        checksum_lines.append(f"{f_hash}  {rel_path}")
    
    manifest_file = MANIFEST_DIR / "MISSION_10_FILE_MANIFEST.json"
    with open(manifest_file, "w", encoding="utf-8") as mf:
        json.dump({
            "mission": "MISSION_10",
            "title": "Unified Intelligence Architecture (Mode A & Mode B)",
            "file_count": len(manifest),
            "files": manifest
        }, mf, indent=2)
    print(f"Manifest written to {manifest_file}")
    
    # Add manifest to files to include in checksums and zip
    manifest_rel = manifest_file.relative_to(BASE_DIR).as_posix()
    manifest_hash = sha256_file(manifest_file)
    checksum_lines.append(f"{manifest_hash}  {manifest_rel}")
    
    checksums_file = CHECKSUMS_DIR / "MISSION_10_SHA256SUMS.txt"
    with open(checksums_file, "w", encoding="utf-8") as cf:
        cf.write("\n".join(checksum_lines) + "\n")
    print(f"Checksums written to {checksums_file}")
    
    # 3. Create ZIP
    all_files_for_zip = files_to_package + [manifest_file, checksums_file]
    
    # Remove existing zip if present
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
        
    print(f"Creating ZIP archive at {ZIP_PATH}...")
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for f in all_files_for_zip:
            rel_path = f.relative_to(BASE_DIR).as_posix()
            zf.write(f, arcname=f"MISSION_10/{rel_path}")
            
    zip_size = ZIP_PATH.stat().st_size
    zip_hash = sha256_file(ZIP_PATH)
    print(f"ZIP created successfully. Size: {zip_size:,} bytes, SHA-256: {zip_hash}")
    
    # Write ZIP checksum
    zip_checksum_file = CHECKSUMS_DIR / "ZIP_SHA256SUM.txt"
    with open(zip_checksum_file, "w", encoding="utf-8") as zcf:
        zcf.write(f"{zip_hash}  MISSION_10_COMPLETE.zip\n")
    print(f"ZIP checksum written to {zip_checksum_file}")
    
    # 4. Verify ZIP
    print("\n--- VERIFYING ZIP ARCHIVE ---")
    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        bad_file = zf.testzip()
        if bad_file:
            print(f"ERROR: Corrupted file in zip: {bad_file}")
            sys.exit(1)
        namelist = zf.namelist()
        print(f"ZIP test passed! Verified {len(namelist)} items in archive.")
        for name in namelist[:5]:
            print(f"  - {name}")
        if len(namelist) > 5:
            print(f"  ... and {len(namelist)-5} more.")
            
    print("\nMISSION 10 PACKAGING VERIFIED AND COMPLETE.")

if __name__ == "__main__":
    main()
