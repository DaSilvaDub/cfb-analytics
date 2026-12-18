import json
from pathlib import Path

REPO_ROOT = Path(".").resolve()
sim_path = REPO_ROOT / "data" / "reports" / "2026-11-10" / "2026-11-10-master-v2-sim.json"

with open(sim_path, encoding="utf-8") as f:
    d = json.load(f)

print(f"Total games: {len(d['games'])}")
for g in d["games"]:
    date = g["football_date"]
    away = g["away_name"]
    home = g["home_name"]
    m = g["market"]
    mod = g["model"]
    print(
        f"\n{date} | {away} @ {home} | Mkt Spread: "
        f"{m.get('signed_home_spread')} | Mkt Total: "
        f"{m.get('primary_total_line')} | Mod Spread: "
        f"{mod.get('proj_spread_home')} | Mod Total: {mod.get('proj_total')} | "
        f"Home Win%: {mod.get('win_prob_home') * 100:.1f}%"
    )
    for ev in g.get("market_evals", []):
        if ev["ev_roi"] >= 0.03 and ev["edge_prob"] >= 0.02:
            print(
                f"  * {ev['market']} {ev['side']} {ev['team']} "
                f"line={ev['line']} | Best: {ev['best_price']} "
                f"({ev['best_book']}) Cons: {ev['consensus_price']} "
                f"({ev['n_books']} bks) | ModP: {ev['model_prob'] * 100:.1f}%, "
                f"BE: {ev['be_prob'] * 100:.1f}%, Edge: "
                f"{ev['edge_prob'] * 100:+.2f}%, EV: "
                f"{ev['ev_roi'] * 100:+.2f}%, QK: {ev['quarter_kelly']}"
            )
