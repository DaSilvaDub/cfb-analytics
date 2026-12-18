import json
from pathlib import Path

sim_path = Path("data/reports/2026-11-10/2026-11-10-master-v2-sim.json")
with open(sim_path, encoding="utf-8") as f:
    data = json.load(f)

for g in data["games"]:
    if g["football_date"] != "2026-11-10":
        m = g["model"]
        print(f"\n[{g['football_date']}] {g['away_name']} @ {g['home_name']}")
        print(
            f"  Score: {g['away_name']} {m['exp_away_pts']} @ {g['home_name']} "
            f"{m['exp_home_pts']} | Margin: Home {m['proj_spread_home']} vs Mkt "
            f"{g['market']['signed_home_spread']} | Total: {m['proj_total']} vs "
            f"Mkt {g['market']['primary_total_line']}"
        )
        print(
            f"  Win%: Home {m['win_prob_home'] * 100:.1f}%, Away "
            f"{m['win_prob_away'] * 100:.1f}%, OT%: {m['ot_pct']}%"
        )
        for ev in g.get("market_evals", []):
            if ev["edge_prob"] >= 0.02 and ev["ev_roi"] >= 0.03:
                print(
                    f"    * VALUE: [{ev['market']}] {ev['side']} {ev['team']} "
                    f"(line {ev['line']}) | Best: {ev['best_price']} "
                    f"({ev['best_book']}) | Model: "
                    f"{ev['model_prob'] * 100:.1f}% vs BE "
                    f"{ev['be_prob'] * 100:.1f}% | Edge: "
                    f"{ev['edge_prob'] * 100:+.2f}pp | EV: "
                    f"{ev['ev_roi'] * 100:+.2f}% | QK: {ev['quarter_kelly']}u"
                )
