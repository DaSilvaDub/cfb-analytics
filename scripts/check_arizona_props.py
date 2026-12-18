import sqlite3

con = sqlite3.connect("data/cfb.sqlite3")
con.row_factory = sqlite3.Row
cur = con.cursor()

gid = "cfbd:401856842"
rows = cur.execute("SELECT * FROM team_prop_consensus WHERE game_id = ?", (gid,)).fetchall()
print(f"Rows in team_prop_consensus for {gid}: {len(rows)}")
for r in rows:
    print(
        r["team_id"],
        r["market"],
        r["side"],
        r["line"],
        r["consensus_price"],
        r["best_price"],
        r["best_book"],
    )

odds = cur.execute("SELECT * FROM team_prop_odds_snapshots WHERE game_id = ?", (gid,)).fetchall()
print(f"\nRows in team_prop_odds_snapshots: {len(odds)}")
for o in odds:
    print(o["team_id"], o["market"], o["side"], o["line"], o["price_american"], o["sportsbook"])
