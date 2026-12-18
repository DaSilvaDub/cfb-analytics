import sqlite3

conn = sqlite3.connect("data/cfb.sqlite3")
conn.row_factory = sqlite3.Row
cur = conn.cursor()

games = [
    ("Wyoming @ UNLV", "cfbd:401858509"),
    ("Georgia @ Ole Miss", "cfbd:401858288"),
    ("West Virginia @ Texas Tech", "cfbd:401858514"),
    ("Arkansas @ Auburn", "cfbd:401858286"),
    ("Texas @ Missouri", "cfbd:401858296"),
    ("Charlotte @ UAB", "cfbd:401856743"),
    ("Air Force @ Army", "cfbd:401856738"),
    ("Miami @ Notre Dame", "cfbd:401856855"),
    ("Oregon @ Ohio State", "cfbd:401858502"),
    ("Michigan State @ Michigan", "cfbd:401858500"),
]

for label, gid in games:
    w = cur.execute(
        "SELECT * FROM weather WHERE game_id=? ORDER BY as_of_utc DESC LIMIT 1", (gid,)
    ).fetchone()
    if w:
        wd = dict(w)
        temp_f = (
            round(wd.get("temp_c", 0) * 9 / 5 + 32, 1) if wd.get("temp_c") is not None else None
        )
        print(
            f"{label} ({gid}): Temp {temp_f}F ({wd.get('temp_c')}C), Wind "
            f"{wd.get('wind_kph')} kph, Gusts {wd.get('wind_gust_kph')} kph, "
            f"Precip {wd.get('precip_mm')} mm, Prob {wd.get('precip_prob')}%"
        )
    else:
        print(f"{label} ({gid}): No weather record")
