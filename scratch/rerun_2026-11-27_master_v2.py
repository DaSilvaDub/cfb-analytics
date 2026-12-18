"""Run the Friday Master V2 shadow report with two verified kickoff corrections."""

import re
import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path.cwd()))
from cfb_analytics.reporting import master_reports as reports
from scripts import run_master_v2_pipeline as master

root = Path.cwd()
slate = "2026-11-27"
expected = 13
scheduled_overrides = {
    "cfbd:401864546": "2026-11-27T21:30:00+00:00",
    "cfbd:401858536": "2026-11-27T17:08:00+00:00",
}


def connect_slate(path):
    conn = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    columns = [row[1] for row in conn.execute("PRAGMA main.table_info(games)")]
    kickoff_cases = " ".join(
        f"WHEN '{game}' THEN '{kickoff}'" for game, kickoff in scheduled_overrides.items()
    )
    overrides = {
        "kickoff_utc": f"CASE game_id {kickoff_cases} ELSE kickoff_utc END",
        "football_date": (
            "CASE WHEN game_id='cfbd:401864546' THEN '2026-11-27' ELSE football_date END"
        ),
    }
    select = ", ".join(f"{overrides.get(col, col)} AS {col}" for col in columns)
    conn.execute(f"CREATE TEMP VIEW games AS SELECT {select} FROM main.games")
    actual = conn.execute("SELECT COUNT(*) FROM games WHERE football_date=?", (slate,)).fetchone()[
        0
    ]
    if actual != expected:
        raise RuntimeError(f"Friday slate mismatch: {actual} local games, {expected} verified")
    return conn


master.sqlite3 = SimpleNamespace(connect=connect_slate, Row=sqlite3.Row)
original_render = reports.render_ncaa_master_daily_report
log_name = f"{slate}-master-refresh.log"
log = root / "data" / "reports" / slate / log_name
refresh_rows = []
for line in log.read_text(encoding="utf-8-sig", errors="replace").splitlines():
    if re.match(r"^\s+(OK|SKIP|FAIL)\s+", line):
        refresh_rows.append("- " + " ".join(line.split()))
source_section = "\n".join(
    [
        "### Refresh and slate reconciliation",
        "",
        *refresh_rows,
        "",
        (
            "- Scope is the same single Eastern date as the original Friday run. "
            "For games already underway, market, availability, and weather inputs "
            "are capped at kickoff."
        ),
        (
            "- The read-only simulation view uses ESPN's 12:08 p.m. ET "
            "Nebraska–Iowa kickoff and Air Force Athletics' 4:30 p.m. ET Friday "
            "kickoff for Air Force–New Mexico."
        ),
        (
            "- The publication hold remained active. All market rows are shadow "
            "comparisons with 0.00u stake."
        ),
        "",
        (
            "[ESPN FBS "
            "scoreboard](https://site.api.espn.com/apis/site/v2/sports/foot"
            "ball/college-football/scoreboard?groups=80&dates=20261127&limi"
            "t=1000) · [Air Force game "
            "center](https://goairforcefalcons.com/game-center/24319)"
        ),
        "",
        "",
    ]
)


def render_with_refresh(**kwargs):
    return original_render(**kwargs).replace(
        "## B. NCAA Model Projections", source_section + "## B. NCAA Model Projections", 1
    )


def generate_manual(*args, **kwargs):
    kwargs.update(run_type="manual", print_summary=False)
    return reports.generate_ncaa_master_reports_for_date(*args, **kwargs)


reports.render_ncaa_master_daily_report = render_with_refresh
master.generate_ncaa_master_reports_for_date = generate_manual
sys.argv = ["run_master_v2_pipeline.py", "--date", slate, "--window-days", "1", "--sims", "50000"]
master.main()
