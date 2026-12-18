import sqlite3

con = sqlite3.connect("data/cfb.sqlite3")
con.row_factory = sqlite3.Row
cur = con.cursor()

# Arizona stats (cfbd:12)
ariz_boxes = cur.execute("""
    SELECT tgb.*, g.football_date, g.home_team_id, g.away_team_id,
           ht.school as home_school, at.school as away_school
    FROM team_game_box tgb
    JOIN games g ON tgb.game_id = g.game_id
    JOIN teams ht ON g.home_team_id = ht.team_id
    JOIN teams at ON g.away_team_id = at.team_id
    WHERE tgb.team_id = 'cfbd:12' AND g.season = 2026
    ORDER BY g.football_date
""").fetchall()

print("--- Arizona 2026 Game Boxes ---")
for b in ariz_boxes:
    print(
        f"{b['football_date']} vs "
        f"{b['home_school'] if b['away_team_id'] == 'cfbd:12' else b['away_school']}"
        f": Rush={b['rushing_yards']}, Pass={b['net_passing_yards']},"
        f" Total={b['total_yards']}, Pts={b['points']}"
    )

# Texas Tech stats (cfbd:2641)
tt_boxes = cur.execute("""
    SELECT tgb.*, g.football_date, g.home_team_id, g.away_team_id,
           ht.school as home_school, at.school as away_school
    FROM team_game_box tgb
    JOIN games g ON tgb.game_id = g.game_id
    JOIN teams ht ON g.home_team_id = ht.team_id
    JOIN teams at ON g.away_team_id = at.team_id
    WHERE tgb.team_id = 'cfbd:2641' AND g.season = 2026
    ORDER BY g.football_date
""").fetchall()

print("\n--- Texas Tech 2026 Game Boxes ---")
for b in tt_boxes:
    print(
        f"{b['football_date']} vs "
        f"{b['home_school'] if b['away_team_id'] == 'cfbd:2641' else b['away_school']}"
        f": Rush={b['rushing_yards']}, Pass={b['net_passing_yards']},"
        f" Total={b['total_yards']}, Pts={b['points']}"
    )

# Opponent defensive stats
ariz_opp_boxes = cur.execute("""
    SELECT tgb.*, g.football_date
    FROM team_game_box tgb
    JOIN games g ON tgb.game_id = g.game_id
    WHERE g.season = 2026 AND (
        (g.home_team_id = 'cfbd:12' AND tgb.team_id = g.away_team_id) OR
        (g.away_team_id = 'cfbd:12' AND tgb.team_id = g.home_team_id)
    )
""").fetchall()

tt_opp_boxes = cur.execute("""
    SELECT tgb.*, g.football_date
    FROM team_game_box tgb
    JOIN games g ON tgb.game_id = g.game_id
    WHERE g.season = 2026 AND (
        (g.home_team_id = 'cfbd:2641' AND tgb.team_id = g.away_team_id) OR
        (g.away_team_id = 'cfbd:2641' AND tgb.team_id = g.home_team_id)
    )
""").fetchall()

print("\n--- What Opponents do vs Texas Tech Defense ---")
for b in tt_opp_boxes:
    print(
        f"{b['football_date']}: Opp Rush={b['rushing_yards']}, Opp "
        f"Pass={b['net_passing_yards']}, Opp Total={b['total_yards']}, Opp "
        f"Pts={b['points']}"
    )

# Passing / Completions stats
ariz_pass = cur.execute("""
    SELECT * FROM player_game_passing WHERE team_id = 'cfbd:12' AND season = 2026 ORDER BY week
""").fetchall()
print("\n--- Arizona Passing Logs ---")
for p in ariz_pass:
    print(
        f"Week {p['week']}: Comps={p['completions']}/{p['attempts']}, "
        f"Yds={p['yards']}, TD={p['touchdowns']}, INT={p['interceptions']}, "
        f"QBR={p['qbr']}"
    )

tt_pass = cur.execute("""
    SELECT * FROM player_game_passing WHERE team_id = 'cfbd:2641' AND season = 2026 ORDER BY week
""").fetchall()
print("\n--- Texas Tech Passing Logs ---")
for p in tt_pass:
    print(
        f"Week {p['week']}: Comps={p['completions']}/{p['attempts']}, "
        f"Yds={p['yards']}, TD={p['touchdowns']}, INT={p['interceptions']}, "
        f"QBR={p['qbr']}"
    )
