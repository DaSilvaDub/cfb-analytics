import json
from pathlib import Path

sim_path = Path("data/reports/2026-11-10/2026-11-10-master-v2-sim.json")
with open(sim_path, encoding="utf-8") as f:
    data = json.load(f)

print(f"Base Date: {data.get('base_date')}, Target Dates: {data.get('target_dates')}")
for g in data["games"]:
    if g["football_date"] == "2026-11-10":
        print("\n========================================================")
        print(f"MATCHUP: {g['away_name']} @ {g['home_name']} (Slate: {g['football_date']})")
        print(f"Weather: {g.get('weather_note')}")
        m = g["model"]
        print(
            f"Score Proj: {g['away_name']} {m['exp_away_pts']} (med "
            f"{m['away_median']}, sd {m['away_sd']}, iqr "
            f"{m['away_iqr']}) @ "
            f"{g['home_name']} {m['exp_home_pts']} (med "
            f"{m['home_median']}, sd {m['home_sd']}, iqr "
            f"{m['home_iqr']})"
        )
        print(
            f"Margin Proj: Home {m['proj_spread_home']} (med "
            f"{m['margin_median']}, sd {m['margin_sd']}, iqr "
            f"{m['margin_iqr']}) | "
            f"Mkt Home Spread: {g['market']['signed_home_spread']}"
        )
        print(
            f"Total Proj: {m['proj_total']} (med {m['total_median']}, "
            f"sd {m['total_sd']}, iqr {m['total_iqr']}) | "
            f"Mkt Total: {g['market']['primary_total_line']}"
        )
        print(
            f"Win%: Home {m['win_prob_home'] * 100:.2f}% | Away "
            f"{m['win_prob_away'] * 100:.2f}% | OT%: {m['ot_pct']}%"
        )
        print(
            f"Key Margins: 3: {m['key_3_pct']}%, 7: {m['key_7_pct']}%, 10: "
            f"{m['key_10_pct']}%, 14: {m['key_14_pct']}%"
        )
        print(
            f"Parity Flag (R-33): {m['r33_parity_flag']}, raw_spread_diff: {m['raw_spread_diff']}"
        )
        print("\nMarket Evaluations:")
        for ev in g.get("market_evals", []):
            print(
                f"  [{ev['market']}] {ev['side']} {ev['team']} (line "
                f"{ev['line']}) | Best: {ev['best_price']} "
                f"({ev['best_book']}) "
                f"Cons: {ev['consensus_price']} ({ev['n_books']} bks) |"
                f" BE: {ev['be_prob'] * 100:.1f}% | Model: "
                f"{ev['model_prob'] * 100:.1f}% | "
                f"Edge: {ev['edge_prob'] * 100:+.2f}pp | EV ROI: "
                f"{ev['ev_roi'] * 100:+.2f}% | Q-Kelly: "
                f"{ev['quarter_kelly']}u"
            )
