import sqlite3

con = sqlite3.connect("data/cfb.sqlite3")
cur = con.cursor()

cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = [r[0] for r in cur.fetchall()]
print("Tables in cfb.sqlite3:")
for t in sorted(tables):
    print(" -", t)

# Also check team_game_box schema and some stats
cur.execute("PRAGMA table_info(team_game_box)")
print("\nteam_game_box columns:")
print([r[1] for r in cur.fetchall()])
