#!/usr/bin/env python3
"""CLI to generate NCAAF Master Daily Slate Report & Individual Matchup Master Reports.

Usage:
python scripts/generate_ncaa_master_reports.py --date 2026-11-10
python scripts/generate_ncaa_master_reports.py --date 2026-11-10 --away WMU --home AKR
--run-type single_matchup
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cfb_analytics.reporting.master_reports import (
    generate_ncaa_master_reports_for_date,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate NCAAF Master Daily & Matchup Master Reports."
    )
    parser.add_argument(
        "--date", default=None, help="Slate date YYYY-MM-DD (default: today US Eastern)."
    )
    parser.add_argument(
        "--away", default=None, help="Optional away team filter for single-matchup run."
    )
    parser.add_argument(
        "--home", default=None, help="Optional home team filter for single-matchup run."
    )
    parser.add_argument(
        "--run-type", default="manual", choices=["scheduled", "manual", "single_matchup"]
    )
    args = parser.parse_args(argv)

    slate_date = args.date or datetime.now(ZoneInfo("America/New_York")).date().isoformat()
    matchup_filter = None
    run_type = args.run_type
    if args.away and args.home:
        matchup_filter = (args.away.strip().upper(), args.home.strip().upper())
        if run_type == "manual":
            run_type = "single_matchup"

    generate_ncaa_master_reports_for_date(
        slate_date,
        repo_root=REPO_ROOT,
        run_type=run_type,
        matchup_filter=matchup_filter,
        export_to_fresh_data=True,
        print_summary=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
