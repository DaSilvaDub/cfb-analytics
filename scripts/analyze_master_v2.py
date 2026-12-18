"""Script to inspect and print full quantitative metrics from the Master V2 simulation."""

import argparse
import json
import sqlite3
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = REPO_ROOT / "data" / "cfb.sqlite3"

parser = argparse.ArgumentParser()
parser.add_argument("--date", type=str, default="2026-10-29", help="Slate date")
args = parser.parse_args()

SIM_PATH = REPO_ROOT / "data" / "reports" / args.date / f"{args.date}-master-v2-sim.json"

with open(SIM_PATH, encoding="utf-8") as f:
    sim_data = json.load(f)

games = sim_data["games"]
print(f"Total simulated games: {len(games)}")

conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row
cur = conn.cursor()

for g in games:
    gid = g["game_id"]
    date = g["football_date"]
    m = g["model"]
    mk = g["market"]
    h_name = g["home_name"]
    a_name = g["away_name"]
    print("\n================================================================================")
    print(f"GAME: {a_name} @ {h_name} ({gid}) | Date: {date} | Kickoff UTC: {g['kickoff_utc']}")
    print(f"Weather: {g.get('weather_note')}")
    print(
        f"Market Line: Home Spread {mk.get('signed_home_spread')}, Total "
        f"{mk.get('primary_total_line')}"
    )
    print(
        f"Model Proj: Score {a_name} {m['exp_away_pts']} - {h_name} "
        f"{m['exp_home_pts']} | Proj Spread {m['proj_spread_home']} | Proj "
        f"Total {m['proj_total']}"
    )
    print(
        f"Win Prob: Home {m['win_prob_home'] * 100:.2f}%, Away "
        f"{m['win_prob_away'] * 100:.2f}% | R33 Parity Flag: "
        f"{m.get('r33_parity_flag')} (diff: {m.get('raw_spread_diff')})"
    )

    # QBs
    h_qbs = g["home_profile"].get("qbs", [])
    a_qbs = g["away_profile"].get("qbs", [])
    print(
        "Home QBs: "
        + str(
            [
                q.get("name")
                + " (att: "
                + str(q.get("att"))
                + ", share: "
                + str(q.get("att_share"))
                + ", ypa: "
                + str(q.get("ypa"))
                + ")"
                for q in h_qbs
            ]
        )
    )
    print(
        "Away QBs: "
        + str(
            [
                q.get("name")
                + " (att: "
                + str(q.get("att"))
                + ", share: "
                + str(q.get("att_share"))
                + ", ypa: "
                + str(q.get("ypa"))
                + ")"
                for q in a_qbs
            ]
        )
    )

    # Market Evals
    print("Market Evals:")
    for ev in g.get("market_evals", []):
        print(
            f"  {ev['market']} {ev['side']} {ev['team']} line={ev['line']} | "
            f"Best: {ev['best_price']} ({ev['best_book']}) Cons: "
            f"{ev['consensus_price']} ({ev['n_books']} bks) | ModP: "
            f"{ev['model_prob'] * 100:.1f}%, BE: {ev['be_prob'] * 100:.1f}%, "
            f"Edge: {ev['edge_prob'] * 100:+.2f}%, EV: "
            f"{ev['ev_roi'] * 100:+.2f}%, QK: {ev['quarter_kelly']}"
        )

    # HardRock props
    hr = g.get("hardrock_primary_props", [])
    print(f"HardRock Primary Props Count: {len(hr)}")
    for p in hr:
        print(
            f"  HR Prop: {p.get('team_id')} {p.get('market')} {p.get('line')} "
            f"{p.get('side')} @ {p.get('price_american')}"
        )
