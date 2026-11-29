#!/usr/bin/env python3
"""Build parent/child chunks and hybrid index (Phase 1).

Usage (from project root):
  .\\.venv\\Scripts\\python.exe scripts\\ingest.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def main() -> int:
    from app.ingest.pipeline import run_ingest

    result = run_ingest(ROOT)
    print(json.dumps({k: v for k, v in result.items() if k != "report"}, indent=2))
    report = result.get("report", {})
    print("\n--- coverage ---")
    print(json.dumps(report.get("coverage", {}), indent=2))
    if report.get("warnings"):
        print("\n--- warnings ---")
        for w in report["warnings"]:
            print(f"- {w}")
    if report.get("errors"):
        print("\n--- errors ---")
        for e in report["errors"]:
            print(f"- {e}")
        return 1
    if not result.get("swapped"):
        print(f"\nIngest did not swap: {result.get('reason')}")
        return 1
    print("\n--- smoke ---")
    print(json.dumps(report.get("smoke", {}), indent=2))
    print(f"\nActive index: {result.get('active')}")
    print(f"Children: {result.get('child_count')}  Parents: {result.get('parent_count')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
