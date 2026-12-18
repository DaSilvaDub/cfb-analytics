import json

with open("data/reports/2026-11-16/2026-11-16-master-v2-sim.json", encoding="utf-8") as stream:
    data = json.load(stream)
evals = []
for g in data["games"]:
    for e in g["market_evals"]:
        e["game_id"] = g["game_id"]
        e["football_date"] = g["football_date"]
        e["kickoff_utc"] = g["kickoff_utc"]
        e["home_name"] = g["home_name"]
        e["away_name"] = g["away_name"]
        evals.append(e)

sorted_evals = sorted(
    [e for e in evals if e["ev_roi"] >= 0.03 and e["edge_prob"] >= 0.02],
    key=lambda x: x["ev_roi"],
    reverse=True,
)

print(f"Total positive EV opportunities clearing Filter A (>=3%) and B (>=2%): {len(sorted_evals)}")
for i, e in enumerate(sorted_evals, 1):
    print(
        f"{i:2d}. [{e['football_date']}] {e['away_name']} @ {e['home_name']} | "
        f"{e['market']} {e['team']} {e['side']} {e['line']} | "
        f"{e['best_price']:+d} ({e['best_book']}) vs {e['consensus_price']:+d} "
        f"({e['n_books']} bks) | Model: {e['model_prob'] * 100:.1f}% vs BE: "
        f"{e['be_prob'] * 100:.1f}% | Edge: {e['edge_prob'] * 100:+.2f}pp | EV: "
        f"{e['ev_roi'] * 100:+.2f}% | Kelly: {e['quarter_kelly']:.4f}"
    )
