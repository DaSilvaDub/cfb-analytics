import json
import sqlite3
from pathlib import Path

REPO_ROOT = Path(".").resolve()
DB_PATH = REPO_ROOT / "data" / "cfb.sqlite3"
SIM_PATH = REPO_ROOT / "data" / "reports" / "2026-11-07" / "2026-11-07-master-v2-sim.json"

with open(SIM_PATH, encoding="utf-8") as f:
    sim_data = json.load(f)

games = sim_data["games"]

conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row
cur = conn.cursor()

# Check over-board preview for 2026-11-07
ob_path = REPO_ROOT / "data" / "reports" / "2026-11-07" / "2026-11-07-over-board-preview.txt"
if ob_path.exists():
    print("--- OVER-BOARD PREVIEW (First 40 lines) ---")
    with open(ob_path, encoding="utf-8-sig", errors="replace") as f:
        for _ in range(40):
            line = f.readline()
            if not line:
                break
            print(line.encode("ascii", errors="replace").decode("ascii"), end="")

# Inspect HardRock primary props in sim_data
hr_props = []
for g in games:
    for p in g.get("hardrock_primary_props", []):
        hr_props.append((g["football_date"], g["away_name"], g["home_name"], p))

print(f"\nTotal HardRock primary props across all games: {len(hr_props)}")
for d, a, h, p in hr_props[:20]:
    print(
        f"[{d}] {a} @ {h} | {p.get('team_id')} {p.get('market')} "
        f"{p.get('line')} {p.get('side')} @ {p.get('price_american')}"
    )
