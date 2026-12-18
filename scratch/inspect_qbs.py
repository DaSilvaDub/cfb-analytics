import sqlite3

conn = sqlite3.connect("data/cfb.sqlite3")
conn.row_factory = sqlite3.Row
cur = conn.cursor()

for team in [
    "Nevada",
    "New Mexico",
    "TCU",
    "Arizona",
    "SMU",
    "Virginia Tech",
    "Illinois",
    "Nebraska",
    "South Florida",
    "East Carolina",
]:
    trow = cur.execute("SELECT * FROM teams WHERE school LIKE ?", (f"%{team}%",)).fetchone()
    if not trow:
        continue
    tid = trow["team_id"]
    print(f"\n--- {trow['school']} ({tid}) ---")
    qbs = cur.execute(
        "\n"
        "        SELECT q.player_id, p.name, q.week, q.completions, "
        "q.attempts, q.yards, q.touchdowns, q.interceptions, q.qbr\n"
        "        FROM player_game_passing q\n"
        "        LEFT JOIN players p ON q.player_id = p.player_id\n"
        "        WHERE q.team_id = ? AND q.season = 2026\n"
        "        ORDER BY q.week DESC, q.attempts DESC\n"
        "    ",
        (tid,),
    ).fetchall()
    for q in qbs[:3]:
        print(
            f"  W{q['week']}: {q['name']} ({q['player_id']}) "
            f"{q['completions']}/{q['attempts']}, {q['yards']} yds, "
            f"{q['touchdowns']} TD, {q['interceptions']} INT, QBR: {q['qbr']}"
        )
