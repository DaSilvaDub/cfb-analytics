import sqlite3

con = sqlite3.connect("data/cfb.sqlite3")
cur = con.cursor()

cur.execute(
    "\n"
    "    SELECT g.game_id, g.kickoff_utc, t_home.school, t_away.school,\n"
    "           c_home.consensus_price, c_home.best_price, c_home.best_book, "
    "c_home.prob_shin,\n"
    "           c_away.consensus_price, c_away.best_price, c_away.best_book, "
    "c_away.prob_shin\n"
    "    FROM games g\n"
    "    JOIN teams t_home ON t_home.team_id = g.home_team_id\n"
    "    JOIN teams t_away ON t_away.team_id = g.away_team_id\n"
    "    LEFT JOIN market_consensus c_home ON c_home.game_id = g.game_id AND "
    "c_home.market = 'ML' AND c_home.side = 'HOME'\n"
    "    LEFT JOIN market_consensus c_away ON c_away.game_id = g.game_id AND "
    "c_away.market = 'ML' AND c_away.side = 'AWAY'\n"
    "    WHERE g.football_date = '2026-10-10' AND c_home.consensus_price IS "
    "NOT NULL\n"
    "    ORDER BY MAX(COALESCE(c_home.prob_shin, 0), "
    "COALESCE(c_away.prob_shin, 0)) DESC\n"
)

rows = cur.fetchall()
print(f"Total Matchups with Moneyline Consensus for 2026-10-10: {len(rows)}")
for r in rows:
    gid, ko, home, away, h_cons, h_best, h_book, h_shin, a_cons, a_best, a_book, a_shin = r
    # determine fav and dog
    if (h_shin or 0) >= (a_shin or 0):
        fav, fav_side, fav_cons, fav_best, fav_book, fav_win = (
            home,
            "HOME",
            h_cons,
            h_best,
            h_book,
            h_shin,
        )
        dog, dog_side, dog_cons, dog_best, dog_book, dog_win = (
            away,
            "AWAY",
            a_cons,
            a_best,
            a_book,
            a_shin,
        )
    else:
        fav, fav_side, fav_cons, fav_best, fav_book, fav_win = (
            away,
            "AWAY",
            a_cons,
            a_best,
            a_book,
            a_shin,
        )
        dog, dog_side, dog_cons, dog_best, dog_book, dog_win = (
            home,
            "HOME",
            h_cons,
            h_best,
            h_book,
            h_shin,
        )

    fav_str = f"{fav} ({fav_cons:+d})"
    dog_str = f"{dog} ({dog_cons:+d})"
    best_fav_str = f"{fav_best:+d} ({fav_book})"
    best_dog_str = f"{dog_best:+d} ({dog_book})"

    print(
        f"{fav:<16} vs {dog:<16} | Fav: {fav_str:<22} Best: {best_fav_str:<18} "
        f"({fav_win * 100:5.1f}%) | Dog: {dog_str:<22} Best: {best_dog_str:<18} "
        f"({dog_win * 100:5.1f}%) | Home: {home}"
    )
