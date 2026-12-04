#!/usr/bin/env python3
"""Preview gate: verify every locally referenced exercise GeoJSON and item."""
import json
import sys
from pathlib import Path
from geodata_common import local_geodata_report

ROOT = Path(__file__).resolve().parents[1]


def main():
    report = local_geodata_report(ROOT)
    print(json.dumps({"files_checked": len(report), "files": report}, ensure_ascii=False, indent=2))
    print("SUCCESS: every local GeoJSON file is valid and all configured items have geometry.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise
