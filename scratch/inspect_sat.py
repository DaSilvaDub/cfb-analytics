import json

with open("data/reports/2026-11-06/2026-11-06-master-v2-sim.json", encoding="utf-8") as f:
    data = json.load(f)

sat_cands = []
for g in data["games"]:
    if g["football_date"] == "2026-11-07":
        for ev in g.get("market_evals", []):
            if (
                ev.get("ev_roi", 0) >= 0.03
                and ev.get("edge_prob", 0) >= 0.02
                and ev.get("best_price", 0) >= -140
            ):
                sat_cands.append(
                    {
                        "matchup": f"{g['away_name']} @ {g['home_name']}",
                        "market": ev["market"],
                        "side": ev["side"],
                        "team": ev["team"],
                        "line": ev["line"],
                        "best_book": ev["best_book"],
                        "best_price": ev["best_price"],
                        "cons": ev["consensus_price"],
                        "n_bks": ev["n_books"],
                        "model_prob": ev["model_prob"],
                        "be_prob": ev["be_prob"],
                        "edge": ev["edge_prob"],
                        "ev": ev["ev_roi"],
                        "qk": ev["quarter_kelly"],
                        "r33": g["model"].get("r33_parity_flag"),
                        "diff": g["model"].get("raw_spread_diff"),
                    }
                )

sat_cands.sort(key=lambda x: -x["ev"])
print(f"Total Saturday candidates clearing Filters A & B & R-36: {len(sat_cands)}")
for c in sat_cands[:20]:
    print(
        f"{c['matchup']} | {c['market']} {c['side']} {c['team']} {c['line']} | "
        f"Best {c['best_price']} ({c['best_book']}) Cons {c['cons']} "
        f"({c['n_bks']} bks) | ModP: {c['model_prob'] * 100:.1f}%, Edge: "
        f"{c['edge'] * 100:+.2f}%, EV: {c['ev'] * 100:+.2f}%, QK: {c['qk']} | "
        f"R33: {c['r33']} ({c['diff']}pt)"
    )
