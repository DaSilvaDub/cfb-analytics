import sqlite3

con = sqlite3.connect("data/cfb.sqlite3")
cur = con.cursor()

print("Teams schema:")
for row in cur.execute("PRAGMA table_info(teams)"):
    print(row)

teams = {}
for row in cur.execute("SELECT team_id, school FROM teams"):
    teams[row[0]] = row[1]

print("\nGames on 2026-10-08:")
query = (
    "\n"
    "SELECT game_id, football_date, kickoff_utc, home_team_id, away_team_id, "
    "home_points, away_points, completed, status\n"
    "FROM games\n"
    "WHERE football_date = '2026-10-08'\n"
)
for row in cur.execute(query):
    home_name = teams.get(row[3], row[3])
    away_name = teams.get(row[4], row[4])
    print(
        f"Game: {away_name} at {home_name} ({row[0]}) | Score: {row[6]} - "
        f"{row[5]} | Status: {row[8]} | Completed: {row[7]}"
    )

print("\nBox scores on 2026-10-08:")
box_query = """
SELECT b.game_id, b.team_id, b.points, b.rushing_yards, b.net_passing_yards, b.total_yards
FROM team_game_box b
JOIN games g ON b.game_id = g.game_id
WHERE g.football_date = '2026-10-08'
"""
for row in cur.execute(box_query):
    team_name = teams.get(row[1], row[1])
    print(f"{team_name} ({row[0]}): pts={row[2]}, rush={row[3]}, pass={row[4]}, tot={row[5]}")
