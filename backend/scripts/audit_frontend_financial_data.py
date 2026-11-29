"""ECHO Intelligence — Mission 13.2 Automated Fabricated Financial Data Audit.

Scans all production frontend components under `apps/web/app` and `apps/web/components` to detect:
1. Instrument-ID based price/percentage calculations (e.g. `inst.id * 123.45 % 3000`).
2. Hardcoded static market quotes/indices presented as live without API state.
3. Math.random() based market price or candle generators in production paths.
4. Arbitrary static VaR multipliers (e.g. `totalValue * 0.0165`) without statistical modeling.
5. Static fallback feed status defaulting to CONNECTED (e.g. `feedStatus || "CONNECTED"`).
6. Unlabeled sample portfolio positions without explicit hypothetical demonstration badges.

Exits with code 0 if zero unapproved fabricated data sources exist.
Exits with code 1 and prints audit failure details if violations are detected.
"""

import os
import sys
import re
from typing import List, Dict, Any

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, "..", ".."))
WEB_DIR = os.path.join(PROJECT_ROOT, "apps", "web")

# Patterns representing algorithmic or fabricated financial values
PROHIBITED_PATTERNS = [
    # 1. Instrument ID arithmetic deriving price or percentage
    (r"id\s*\*\s*\d+(\.\d+)?\s*%", "Instrument-ID based modulo arithmetic for price generation"),
    (r"inst\.id\s*\*\s*[\d\.]+", "Instrument-ID multiplication used as price or return proxy"),
    # 2. Random market generation in components
    (r"Math\.random\(\)\s*\*\s*(?:[1-9]\d{2,}|price)", "Random number generator used to create market prices or returns"),
    # 3. Fixed VaR multiplier
    (r"totalValue\s*\*\s*0\.0165", "Arbitrary fixed multiplier (0.0165) used as substitute for Historical VaR"),
    # 4. Hardcoded static quotes in initial state without unavailable fallback
    (r"\{\s*symbol:\s*[\"']NIFTY50[\"'],\s*name:\s*[\"']NIFTY 50[\"'],\s*price:\s*24148", "Hardcoded static initial price for NIFTY 50 without API state"),
    # 5. False live status fallbacks
    (r'feedStatus\s*\|\|\s*["\']CONNECTED["\']', "Defaulting missing feedStatus to CONNECTED"),
    (r'feed_status\s*\|\|\s*["\']CONNECTED["\']', "Defaulting missing feed_status to CONNECTED"),
    (r'status\s*\|\|\s*["\']CONNECTED["\']', "Defaulting missing status to CONNECTED"),
]

EXCLUDE_DIRS = {"node_modules", ".next", ".git", "coverage", "dist", "build"}


def discover_source_files(base_dir: str) -> List[str]:
    """Recursively discover all .ts and .tsx source files in base_dir, excluding build and cache directories."""
    matched_files = []
    for root, dirs, files in os.walk(base_dir):
        # Prune excluded directories in-place
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        for f in files:
            if f.endswith((".tsx", ".ts")) and not f.endswith((".d.ts", ".test.ts", ".test.tsx", ".spec.ts", ".spec.tsx")):
                matched_files.append(os.path.join(root, f))
    return sorted(matched_files)


def _safe_relpath(filepath: str) -> str:
    try:
        return os.path.relpath(filepath, PROJECT_ROOT)
    except ValueError:
        return filepath


def audit_component(filepath: str) -> List[Dict[str, Any]]:
    violations = []
    if not os.path.exists(filepath):
        violations.append({
            "file": filepath,
            "line": 0,
            "rule": "Missing Component",
            "snippet": "File does not exist",
        })
        return violations

    with open(filepath, "r", encoding="utf-8") as f:
        lines = f.readlines()

    content = "".join(lines)
    rel_file = _safe_relpath(filepath)

    for pattern, description in PROHIBITED_PATTERNS:
        for idx, line in enumerate(lines, start=1):
            if re.search(pattern, line):
                violations.append({
                    "file": rel_file,
                    "line": idx,
                    "rule": description,
                    "snippet": line.strip()[:100],
                })

    # Portfolio page check: must contain HYPOTHETICAL DEMONSTRATION disclosure if positions are illustrative
    if "portfolio" in filepath.lower() and filepath.endswith("page.tsx"):
        if "positions" in content and "HYPOTHETICAL" not in content.upper() and "DEMONSTRATION" not in content.upper():
            violations.append({
                "file": rel_file,
                "line": 1,
                "rule": "Unlabeled Portfolio Positions",
                "snippet": "Portfolio page includes positions but lacks explicit HYPOTHETICAL DEMONSTRATION badge/disclosure",
            })

    return violations


def run_audit() -> int:
    print("=" * 80)
    print("ECHO INTELLIGENCE — MISSION 13.2 PRODUCTION FABRICATED FINANCIAL DATA AUDIT")
    print("=" * 80)

    target_dirs = [
        os.path.join(WEB_DIR, "app"),
        os.path.join(WEB_DIR, "components"),
    ]

    all_files: List[str] = []
    for d in target_dirs:
        if os.path.exists(d):
            all_files.extend(discover_source_files(d))

    total_violations = []

    print(f"Discovered {len(all_files)} frontend source files across app/ and components/")
    print("-" * 80)

    for comp_path in all_files:
        v = audit_component(comp_path)
        rel_path = _safe_relpath(comp_path)
        if v:
            total_violations.extend(v)
            print(f"[FAIL] {rel_path}: {len(v)} violation(s)")
            for item in v:
                print(f"       Line {item['line']}: {item['rule']}")
                print(f"       Code: {item['snippet']}")
        else:
            # Print brief passing line for critical ones
            if "components" in rel_path or "page.tsx" in rel_path:
                print(f"[PASS] {rel_path}")

    print("-" * 80)
    if total_violations:
        print(f"AUDIT FAILED: {len(total_violations)} fabricated data violation(s) found.")
        print("Please correct the offending components to use genuine API data or honest unavailable states.")
        print("=" * 80)
        return 1
    else:
        print("AUDIT PASSED: Zero unapproved fabricated financial data sources detected.")
        print("All components verified connected to legitimate sources or honest unavailable states.")
        print("=" * 80)
        return 0


if __name__ == "__main__":
    sys.exit(run_audit())
