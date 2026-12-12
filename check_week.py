import sqlite3

con = sqlite3.connect('data/cfb.sqlite3')
cur = con.cursor()
query = """
SELECT game_id, week, season, home_team_id, away_team_id, home_points, away_points, completed
FROM games
WHERE football_date = '2026-10-08'
"""
for r in cur.execute(query):
    print(r)
