import sqlite3

con = sqlite3.connect("data/cfb.sqlite3")
cur = con.cursor()

# Get distinct games with latest consensus quotes
cur.execute("""
    WITH latest_c AS (
        SELECT game_id, market, side, consensus_price, best_price, best_book, prob_shin,
               ROW_NUMBER() OVER (PARTITION BY game_id, market, side ORDER BY as_of_utc DESC) as rn
        FROM market_consensus
        WHERE market = 'ML'
    )
    SELECT g.game_id, g.kickoff_utc, t_home.school, t_away.school,
           ch.consensus_price, ch.best_price, ch.best_book, ch.prob_shin,
           ca.consensus_price, ca.best_price, ca.best_book, ca.prob_shin
    FROM games g
    JOIN teams t_home ON t_home.team_id = g.home_team_id
    JOIN teams t_away ON t_away.team_id = g.away_team_id
    JOIN latest_c ch ON ch.game_id = g.game_id AND ch.side = 'HOME' AND ch.rn = 1
    JOIN latest_c ca ON ca.game_id = g.game_id AND ca.side = 'AWAY' AND ca.rn = 1
    WHERE g.football_date = '2026-10-10'
    ORDER BY MAX(COALESCE(ch.prob_shin, 0), COALESCE(ca.prob_shin, 0)) DESC
""")

rows = cur.fetchall()
print(f"Total Unique Games on Saturday, Oct 10 Slate: {len(rows)}\n")

for r in rows:
    gid, ko, home, away, h_cons, h_best, h_book, h_shin, a_cons, a_best, a_book, a_shin = r
    if (h_shin or 0) >= (a_shin or 0):
        fav, fav_loc, fav_cons, fav_best, fav_book, fav_win = (
            home,
            "HOME",
            h_cons,
            h_best,
            h_book,
            h_shin,
        )
        dog, dog_loc, dog_cons, dog_best, dog_book, dog_win = (
            away,
            "AWAY",
            a_cons,
            a_best,
            a_book,
            a_shin,
        )
    else:
        fav, fav_loc, fav_cons, fav_best, fav_book, fav_win = (
            away,
            "AWAY",
            a_cons,
            a_best,
            a_book,
            a_shin,
        )
        dog, dog_loc, dog_cons, dog_best, dog_book, dog_win = (
            home,
            "HOME",
            h_cons,
            h_best,
            h_book,
            h_shin,
        )

    print(
        f"{fav:<16} vs {dog:<16} | Fav: {fav_cons:>5} (Best: {fav_best:>5} "
        f"{fav_book:<10}) [{fav_win * 100:5.1f}%] | Dog: {dog_cons:>5} (Best: "
        f"{dog_best:>5} {dog_book:<10}) [{dog_win * 100:5.1f}%] | FavLoc: "
        f"{fav_loc}"
    )
