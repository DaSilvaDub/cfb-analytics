import json
import sqlite3
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = REPO_ROOT / "data" / "cfb.sqlite3"
SIM_PATH = REPO_ROOT / "data" / "reports" / "2026-10-29" / "2026-10-29-master-v2-sim.json"

with open(SIM_PATH, encoding="utf-8") as f:
    sim_data = json.load(f)

conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row
cur = conn.cursor()

for g in sim_data["games"]:
    if g["football_date"] == "2026-10-29":
        print(f"\n{'=' * 80}")
        print(f"GAME: {g['away_name']} @ {g['home_name']} (ID: {g['game_id']})")
        print(f"Kickoff: {g['kickoff_utc']}")
        print(f"Weather: {g.get('weather_note')}")
        wx = cur.execute("SELECT * FROM weather WHERE game_id=?", (g["game_id"],)).fetchone()
        if wx:
            print(
                f"Weather detail: temp={wx['temp_c']}C, "
                f"wind={wx['wind_kph']}kph, gust={wx['wind_gust_kph']}kph, "
                f"precip={wx['precip_mm']}mm"
            )

        hp = g["home_profile"]
        ap = g["away_profile"]
        print(f"Home ({g['home_name']}):")
        print(f"  Record: {hp.get('wins')}-{hp.get('losses')}")
        print(f"  Honest PPG: {hp.get('honest_ppg')} | Honest PAPG: {hp.get('honest_papg')}")
        print(f"  Rush YPG: {hp.get('honest_rush_ypg')} | Opp Rush YPG: {hp.get('opp_rush_ypg')}")
        print(f"  Pass YPG: {hp.get('honest_pass_ypg')} | Opp Pass YPG: {hp.get('opp_pass_ypg')}")
        print(f"  QBs: {hp.get('qbs')}")
        print(f"Away ({g['away_name']}):")
        print(f"  Record: {ap.get('wins')}-{ap.get('losses')}")
        print(f"  Honest PPG: {ap.get('honest_ppg')} | Honest PAPG: {ap.get('honest_papg')}")
        print(f"  Rush YPG: {ap.get('honest_rush_ypg')} | Opp Rush YPG: {ap.get('opp_rush_ypg')}")
        print(f"  Pass YPG: {ap.get('honest_pass_ypg')} | Opp Pass YPG: {ap.get('opp_pass_ypg')}")
        print(f"  QBs: {ap.get('qbs')}")
