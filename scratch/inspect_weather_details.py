import sqlite3
from pathlib import Path

REPO_ROOT = Path(".").resolve()
db_path = REPO_ROOT / "data" / "cfb.sqlite3"

conn = sqlite3.connect(db_path)
conn.row_factory = sqlite3.Row
cur = conn.cursor()

rows = cur.execute("""
    SELECT w.*, g.football_date, ht.school as home_name, at.school as away_name, v.city, v.state
    FROM weather w
    JOIN games g ON w.game_id = g.game_id
    JOIN teams ht ON g.home_team_id = ht.team_id
    JOIN teams at ON g.away_team_id = at.team_id
    JOIN venues v ON g.venue_id = v.venue_id
    WHERE g.football_date IN ('2026-11-10', '2026-11-11', '2026-11-12', '2026-11-13')
    ORDER BY g.football_date, g.kickoff_utc
""").fetchall()

for r in rows:
    print(
        f"{r['football_date']} | {r['away_name']} @ {r['home_name']} "
        f"({r['city']}, {r['state']}) | Temp: {r['temp_c']}C | Wind: "
        f"{r['wind_kph']} kph (gusts {r['wind_gust_kph']} kph) | Precip: "
        f"{r['precip_mm']} mm, Prob: {r['precip_prob']}%"
    )
