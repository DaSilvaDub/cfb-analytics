import sqlite3

con = sqlite3.connect("data/cfb.sqlite3")
cur = con.cursor()

print("================================================================================")
print("  REMAINING / LATE-NIGHT SLATE GAMES (KICKOFF >= 8:00 PM ET / 2026-10-11 00:00Z)")
print("================================================================================")

cur.execute(
    "\n"
    "    SELECT g.game_id, g.kickoff_utc, t_home.school, t_away.school, "
    "g.home_points, g.away_points, g.completed,\n"
    "           (SELECT AVG(line) FROM (SELECT line FROM odds_snapshots WHERE "
    "game_id = g.game_id AND market = 'SPREAD' AND side = 'HOME' GROUP BY "
    "book)) as home_sp,\n"
    "           (SELECT AVG(line) FROM (SELECT line FROM odds_snapshots WHERE "
    "game_id = g.game_id AND market = 'TOTAL' AND side = 'OVER' GROUP BY "
    "book)) as total_line\n"
    "    FROM games g\n"
    "    JOIN teams t_home ON t_home.team_id = g.home_team_id\n"
    "    JOIN teams t_away ON t_away.team_id = g.away_team_id\n"
    "    WHERE g.football_date = '2026-10-10'\n"
    "      AND g.kickoff_utc >= '2026-10-11T00:00:00'\n"
    "    ORDER BY g.kickoff_utc ASC\n"
)

late_games = cur.fetchall()
for g in late_games:
    gid, ko, home, away, hp, ap, comp, sp, tot = g
    print(
        f"{ko} | {away:<18} @ {home:<18} | Spread (Home): {sp if sp else 'N/A'} "
        f"| Total: {tot if tot else 'N/A'} | ID: {gid}"
    )

    # Get team stats for both teams
    for team_name in (away, home):
        cur.execute(
            """
            SELECT AVG(b.rushing_yards), AVG(b.net_passing_yards), COUNT(b.game_id)
            FROM team_game_box b
            JOIN teams t ON t.team_id = b.team_id
            WHERE t.school = ?
        """,
            (team_name,),
        )
        off_r, off_p, gms = cur.fetchone()

        cur.execute(
            """
            SELECT AVG(opp_b.rushing_yards), AVG(opp_b.net_passing_yards)
            FROM team_game_box opp_b
            JOIN games gm ON gm.game_id = opp_b.game_id
            JOIN teams t ON (t.team_id = gm.home_team_id OR t.team_id = gm.away_team_id)
            WHERE t.school = ? AND opp_b.team_id != (SELECT team_id FROM teams WHERE school = ?)
        """,
            (team_name, team_name),
        )
        def_r, def_p = cur.fetchone()
        print(
            f"   -> {team_name:<16}: Off Rush={off_r or 0:.1f}, "
            f"Pass={off_p or 0:.1f} ({gms}g) | Def Allows "
            f"Rush={def_r or 0:.1f}, Pass={def_p or 0:.1f}"
        )

    # Check posted props for this game
    cur.execute(
        "\n"
        "        SELECT t.school, tpo.market, tpo.side, tpo.line, "
        "tpo.book, tpo.price_american\n"
        "        FROM team_prop_odds_snapshots tpo\n"
        "        LEFT JOIN teams t ON t.team_id = tpo.team_id\n"
        "        WHERE tpo.game_id = ?\n"
        "          AND tpo.captured_utc = (SELECT MAX(captured_utc) FROM "
        "team_prop_odds_snapshots WHERE game_id = ?)\n"
        "    ",
        (gid, gid),
    )
    props = cur.fetchall()
    print(f"   -> Latest Props Count: {len(props)}")
    for p in props:
        if (
            p[4] in ("HARDROCK", "HARDROCK_R")
            or p[1] in ("team_rushing_yards", "team_receiving_yards")
        ) and (p[5] is not None and -140 <= p[5] <= 120):
            print(
                f"      Prop: {p[0] or 'GAME':<15} | {p[1]:<22} {p[2]:<5} "
                f"{p[3]:<6} | {p[4]:<12} ({p[5]:+d})"
            )
    print("-" * 80)

print("\n================================================================================")
print("  ALSO CHECKING 7:30 PM ET GAMES CURRENTLY IN PROGRESS / LATE")
print("================================================================================")
cur.execute(
    "\n"
    "    SELECT g.game_id, g.kickoff_utc, t_home.school, t_away.school, "
    "g.home_points, g.away_points, g.completed,\n"
    "           (SELECT AVG(line) FROM (SELECT line FROM odds_snapshots WHERE "
    "game_id = g.game_id AND market = 'SPREAD' AND side = 'HOME' GROUP BY "
    "book)) as home_sp,\n"
    "           (SELECT AVG(line) FROM (SELECT line FROM odds_snapshots WHERE "
    "game_id = g.game_id AND market = 'TOTAL' AND side = 'OVER' GROUP BY "
    "book)) as total_line\n"
    "    FROM games g\n"
    "    JOIN teams t_home ON t_home.team_id = g.home_team_id\n"
    "    JOIN teams t_away ON t_away.team_id = g.away_team_id\n"
    "    WHERE g.football_date = '2026-10-10'\n"
    "      AND g.kickoff_utc >= '2026-10-10T23:00:00' AND g.kickoff_utc < "
    "'2026-10-11T00:00:00'\n"
    "    ORDER BY g.kickoff_utc ASC\n"
)
for g in cur.fetchall():
    print(
        f"{g[1]} | {g[3]:<18} @ {g[2]:<18} | Spread (Home): {g[7]} | Total: "
        f"{g[8]} | Score: {g[5]}-{g[4]} (Comp: {g[6]})"
    )
