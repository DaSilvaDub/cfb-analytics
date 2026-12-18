import json

with open("data/reports/2026-11-07/2026-11-07-master-v2-sim.json", encoding="utf-8") as f:
    data = json.load(f)

for g in data["games"]:
    if g["football_date"] == "2026-11-07":
        for ev in g.get("market_evals", []):
            if ev["market"] == "TOTAL" and ev["ev_roi"] >= 0.05 and ev["edge_prob"] >= 0.03:
                an = g["away_name"]
                hn = g["home_name"]
                sd = ev["side"]
                ln = ev["line"]
                bp = ev["best_price"]
                bb = ev["best_book"]
                cp = ev["consensus_price"]
                nb = ev["n_books"]
                mp = ev["model_prob"] * 100
                evr = ev["ev_roi"] * 100
                edg = ev["edge_prob"] * 100
                ptot = g["model"]["proj_total"]
                print(
                    f"{an} @ {hn} | {sd} {ln} | Best: {bp} ({bb}) Cons: {cp} "
                    f"({nb} bks) | ModP: {mp:.1f}%, EV: {evr:+.2f}%, Edge: "
                    f"{edg:+.2f}% | ProjTot: {ptot}"
                )
