import sqlite3

con = sqlite3.connect("data/cfb.sqlite3")
cur = con.cursor()

print("================================================================================")
print("             CFB OVER BOARD SNAPSHOT - 2026-10-10 (SATURDAY)")
print("================================================================================")

cur.execute(
    "\n"
    "    SELECT rank, game_label, pick, market, side, line, projected, "
    "over_prob, confidence, tier, family, flags\n"
    "    FROM over_board_snapshots\n"
    "    WHERE slate_date = '2026-10-10'\n"
    "    ORDER BY rank ASC\n"
    "    LIMIT 30\n"
)

rows = cur.fetchall()
for r in rows:
    rank, game_label, pick, market, side, line, proj, prob, conf, tier, family, flags = r
    flags_str = flags if flags else "none"
    print(
        f"#{rank:<2} {pick:<22} | {market:<18} {side} {line:<5} (Proj: "
        f"{proj:.1f}) | P={prob:.3f} Conf={conf:.1f} [{tier}] | Matchup: "
        f"{game_label} | Flags: {flags_str}"
    )

print("\n================================================================================")
print("             ACTIONABLE ON HARDRock (VERIFIED 2-WAY BOOK LINES)")
print("================================================================================")
cur.execute(
    "\n"
    "    SELECT rank, game_label, pick, market, side, line, projected, "
    "over_prob, confidence, tier, family, flags\n"
    "    FROM over_board_snapshots\n"
    "    WHERE slate_date = '2026-10-10'\n"
    "      AND (flags NOT LIKE '%not_on_hardrock%' OR flags IS NULL)\n"
    "      AND (flags NOT LIKE '%inferred_mark%' OR flags IS NULL)\n"
    "    ORDER BY rank ASC\n"
    "    LIMIT 25\n"
)

hr_rows = cur.fetchall()
if not hr_rows:
    print("No picks survived both HardRock check and inferred mark filter.")
else:
    for r in hr_rows:
        rank, game_label, pick, market, side, line, proj, prob, conf, tier, family, flags = r
        print(
            f"#{rank:<2} {pick:<22} | {market:<18} {side} {line:<5} (Proj: "
            f"{proj:.1f}) | P={prob:.3f} Conf={conf:.1f} [{tier}] | Matchup: "
            f"{game_label}"
        )

print("\n================================================================================")
print("             MONEYLINE BOARD (TOP MODEL EDGES / AP TOP 25)")
print("================================================================================")
cur.execute("""
    SELECT game_label, home_team, away_team, spread, total, home_ml, away_ml,
           home_win_prob, away_win_prob, pick, edge_points
    FROM moneyline_board_snapshots
    WHERE slate_date = '2026-10-10'
    ORDER BY abs(edge_points) DESC
    LIMIT 15
""")
ml_rows = cur.fetchall()
if not ml_rows:
    # Check table name
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%board%'")
    print("Available board tables:", cur.fetchall())
else:
    for r in ml_rows:
        print(r)
