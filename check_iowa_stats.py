import sqlite3

from cfb_analytics.features.over_confidence import _rush_yards_allowed_proxy

con = sqlite3.connect("data/cfb.sqlite3")
cur = con.cursor()

cur.execute("SELECT team_id FROM teams WHERE school = 'Iowa'")
iowa_id = cur.fetchone()[0]
print("Iowa team_id:", iowa_id)

allowed = _rush_yards_allowed_proxy(
    con, iowa_id, cutoff_utc="2026-10-10T01:00:00+00:00", season=2026
)
print("Iowa rush yards allowed proxy:", allowed)

# Look at team_game_box for Iowa's opponents before Oct 9
cur.execute(
    """
    SELECT g.game_id, g.kickoff_utc, b.team_id, t.school, b.rushing_yards
    FROM team_game_box b
    JOIN games g ON b.game_id = g.game_id
    JOIN teams t ON b.team_id = t.team_id
    WHERE g.game_id IN (
        SELECT game_id FROM games WHERE home_team_id = ? OR away_team_id = ?
    )
    AND b.team_id != ?
    AND g.kickoff_utc < '2026-10-09'
""",
    (iowa_id, iowa_id, iowa_id),
)
print("\nIowa opponents rushing yards against Iowa in 2026:")
for r in cur.fetchall():
    print(r)
