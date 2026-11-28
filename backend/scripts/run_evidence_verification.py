#!/usr/bin/env python3
"""Run all verification commands for Mission 12.1.3A and capture complete raw evidence.

Each log contains:
- Exact command.
- Working directory.
- Start and end time (ISO format).
- Exit code.
- Full stdout.
- Full stderr.
"""

import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
EVIDENCE_DIR = PROJECT_ROOT / "evidence"
EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)


def run_and_log(cmd, cwd, log_filename):
    log_path = EVIDENCE_DIR / log_filename
    start_time = datetime.now(timezone.utc)
    print(f"[{start_time.isoformat()}] Running: {' '.join(cmd) if isinstance(cmd, list) else cmd} in {cwd}...")

    p = subprocess.Popen(
        cmd,
        cwd=cwd,
        shell=isinstance(cmd, str),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    stdout, stderr = p.communicate()
    end_time = datetime.now(timezone.utc)

    header = [
        "=" * 80,
        f"COMMAND: {' '.join(cmd) if isinstance(cmd, list) else cmd}",
        f"WORKING_DIRECTORY: {cwd}",
        f"START_TIME_UTC: {start_time.isoformat()}",
        f"END_TIME_UTC: {end_time.isoformat()}",
        f"DURATION_SECONDS: {(end_time - start_time).total_seconds():.2f}",
        f"EXIT_CODE: {p.returncode}",
        "=" * 80,
        "",
        "--- STDOUT ---",
        stdout,
        "",
        "--- STDERR ---",
        stderr,
        "=" * 80,
    ]

    with open(log_path, "w", encoding="utf-8") as f:
        f.write("\n".join(header) + "\n")

    print(f"[{end_time.isoformat()}] Finished with exit code {p.returncode}. Log written to {log_path}")
    return p.returncode


def main():
    py_exe = str(PROJECT_ROOT / "backend" / ".venv" / "Scripts" / "python.exe")
    web_dir = PROJECT_ROOT / "apps" / "web"

    # 1. Adversarial Suite
    adv_code = run_and_log(
        [py_exe, "-m", "pytest", "backend/tests/test_mission_12_1_3a_trust_boundary.py", "backend/tests/test_mission_12_1_3_adversarial.py", "-v"],
        cwd=str(PROJECT_ROOT),
        log_filename="MISSION_12_1_3A_ADVERSARIAL_RAW.txt",
    )

    # 2. Frontend Lint
    lint_code = run_and_log(
        "npm run lint",
        cwd=str(web_dir),
        log_filename="MISSION_12_1_3A_FRONTEND_LINT_RAW.txt",
    )

    # 3. Frontend TypeScript
    tsc_code = run_and_log(
        "npx tsc --noEmit",
        cwd=str(web_dir),
        log_filename="MISSION_12_1_3A_TYPESCRIPT_RAW.txt",
    )

    # 4. Frontend Build
    build_code = run_and_log(
        "npm run build",
        cwd=str(web_dir),
        log_filename="MISSION_12_1_3A_BUILD_RAW.txt",
    )

    # 5. Full Backend Regression
    reg_code = run_and_log(
        [py_exe, "-m", "pytest", "backend/tests"],
        cwd=str(PROJECT_ROOT),
        log_filename="MISSION_12_1_3A_BACKEND_REGRESSION_RAW.txt",
    )

    print("\nSummary of execution codes:")
    print(f"  Adversarial: {adv_code}")
    print(f"  Frontend Lint: {lint_code}")
    print(f"  Frontend TSC: {tsc_code}")
    print(f"  Frontend Build: {build_code}")
    print(f"  Backend Regression: {reg_code}")

    if any(c != 0 for c in [adv_code, lint_code, tsc_code, build_code, reg_code]):
        print("WARNING: One or more verification steps exited with non-zero code.")
        sys.exit(1)
    else:
        print("ALL VERIFICATION STEPS PASSED WITH EXIT CODE 0!")
        sys.exit(0)


if __name__ == "__main__":
    main()
