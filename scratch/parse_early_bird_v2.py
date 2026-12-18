import json
from pathlib import Path

REPO_ROOT = Path("c:/Users/dasil/Dev/GitHub/cfb-analytics")
SIM_PATH = REPO_ROOT / "data/reports/2026-11-06/2026-11-06-master-v2-sim.json"
DB_PATH = REPO_ROOT / "data/cfb.sqlite3"

with open(SIM_PATH, encoding="utf-8") as f:
    sim = json.load(f)

games = sim["games"]
print(f"Total simulated games: {len(games)}")

# Separate by date
by_date = {}
for g in games:
    d = g["football_date"]
    by_date.setdefault(d, []).append(g)

for d, glist in sorted(by_date.items()):
    print(f"Date {d}: {len(glist)} games")

# Inspect Friday target games
friday_games = by_date.get("2026-11-06", [])
print(f"\nFriday games count: {len(friday_games)}")

all_candidates = []
for g in games:
    gid = g["game_id"]
    date = g["football_date"]
    h = g["home_name"]
    a = g["away_name"]
    m = g["model"]
    mk = g["market"]
    h_prof = g["home_profile"]
    a_prof = g["away_profile"]

    # evals
    for ev in g.get("market_evals", []):
        mkt = ev["market"]
        side = ev["side"]
        team = ev["team"]
        line = ev["line"]
        bp = ev["best_price"]
        bb = ev["best_book"]
        cp = ev["consensus_price"]
        nb = ev["n_books"]
        be = ev["be_prob"]
        mp = ev["model_prob"]
        edge = ev["edge_prob"]
        ev_roi = ev["ev_roi"]
        qk = ev["quarter_kelly"]
        r41 = ev.get("r41_ot_haircut", False)

        # filters
        qual = (ev_roi >= 0.03) and (edge >= 0.02)
        all_candidates.append(
            {
                "game_id": gid,
                "date": date,
                "away": a,
                "home": h,
                "market": mkt,
                "side": side,
                "team": team,
                "line": line,
                "best_price": bp,
                "best_book": bb,
                "consensus_price": cp,
                "n_books": nb,
                "be_prob": be,
                "model_prob": mp,
                "edge_prob": edge,
                "ev_roi": ev_roi,
                "quarter_kelly": qk,
                "r41": r41,
                "qual": qual,
                "weather": g.get("weather_note"),
                "r33_flag": m.get("r33_parity_flag"),
                "raw_spread_diff": m.get("raw_spread_diff"),
                "home_qbs": h_prof.get("qbs", []),
                "away_qbs": a_prof.get("qbs", []),
            }
        )

print(f"\nTotal market evaluations evaluated: {len(all_candidates)}")
qual_candidates = [c for c in all_candidates if c["qual"]]
print(f"Candidates clearing Filter A (EV>=3%) & Filter B (Edge>=2%): {len(qual_candidates)}")

print("\n--- QUALIFIED CANDIDATES (EV >= 3%, Edge >= 2%) ---")
for c in sorted(qual_candidates, key=lambda x: (x["date"], -x["ev_roi"])):
    print(
        f"[{c['date']}] {c['away']} @ {c['home']} | {c['market']} {c['side']} "
        f"{c['team']} {c['line']} | Best: {c['best_price']} ({c['best_book']}) "
        f"Cons: {c['consensus_price']} ({c['n_books']} bks) | ModP: "
        f"{c['model_prob'] * 100:.2f}%, BE: {c['be_prob'] * 100:.2f}%, Edge: "
        f"{c['edge_prob'] * 100:+.2f}%, EV: {c['ev_roi'] * 100:+.2f}%, QK: "
        f"{c['quarter_kelly']:.4f}"
    )
