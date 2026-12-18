"""Filter all market evaluations across all 9 games for Filter A (EV >= 3%) and Filter B
(Edge >= 2%).
"""

import argparse
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

parser = argparse.ArgumentParser()
parser.add_argument("--date", type=str, default="2026-10-29", help="Slate date")
args = parser.parse_args()

SIM_PATH = REPO_ROOT / "data" / "reports" / args.date / f"{args.date}-master-v2-sim.json"

with open(SIM_PATH, encoding="utf-8") as f:
    sim_data = json.load(f)

games = sim_data["games"]

print(f"Total simulated games: {len(games)}")
print("Checking Filter A (EV >= 3%) and Filter B (Edge >= 2%):\n")

qualifying = []
for g in games:
    gid = g["game_id"]
    date = g["football_date"]
    m = g["model"]
    mk = g["market"]
    h_name = g["home_name"]
    a_name = g["away_name"]
    r33 = m.get("r33_parity_flag", False)
    diff = m.get("raw_spread_diff", 0.0)

    for ev in g.get("market_evals", []):
        ev_roi = ev.get("ev_roi", 0.0)
        edge = ev.get("edge_prob", 0.0)
        best_price = ev.get("best_price", -110)
        market = ev.get("market")
        side = ev.get("side")
        line = ev.get("line", 0.0)

        # Master Playbook Governance Rules:
        # Rule R-36: Strict price ceiling <= -140
        is_steep_juice = best_price < -140

        # Grok Rule D & Multi-Factor Rule 2: Thin favorite (-1.0 to -3.5) / thin ML (50-58%
        # prob) without confirmed QB1
        h_qbs = g["home_profile"].get("qbs", [])
        a_qbs = g["away_profile"].get("qbs", [])
        cand_qbs = h_qbs if side == "HOME" else a_qbs
        top_att_share = cand_qbs[0].get("att_share", 0.0) if cand_qbs else 0.0
        is_thin_favorite = (market == "SPREAD" and -3.5 <= line <= -1.0) or (
            market == "ML" and 0.50 <= ev.get("model_prob", 0.5) <= 0.58
        )
        qb1_unconfirmed = top_att_share < 0.85
        thin_fav_veto = is_thin_favorite and qb1_unconfirmed

        # Invariant 27 / Rule R-33: Extreme shrinkage / FCS spread-scale parity veto
        r33_veto = bool(r33)

        # Rule R-49: Run-Defense Bleed Ceiling on Fat Midweek Dogs
        h_def_rush = g["home_profile"].get("def_rush_ypg") or 0.0
        a_rush = g["away_profile"].get("rush_ypg") or 0.0
        is_fat_home_dog = market == "SPREAD" and side == "HOME" and line >= 10.0
        r49_veto = is_fat_home_dog and (h_def_rush >= 180.0 and a_rush >= 150.0)

        # FCS Opponent Disqualification (Uncalibrated rating scale)
        h_gp = g["home_profile"].get("games_played", 0) or 0
        a_gp = g["away_profile"].get("games_played", 0) or 0
        is_fcs = h_gp <= 2 or a_gp <= 2 or "SACRAMENTO" in f"{h_name} {a_name}".upper()
        fcs_veto = is_fcs

        governance_vetoes = []
        if is_steep_juice:
            governance_vetoes.append("R-36 Strict Price Ceiling (<-140)")
        if thin_fav_veto:
            governance_vetoes.append(
                f"Rule D/Rule 2 Thin Favorite without Confirmed QB1 (share={top_att_share:.1%})"
            )
        if r33_veto:
            governance_vetoes.append(f"R-33 Spread-Scale Parity Alert (diff={diff:.1f}pt)")
        if r49_veto:
            governance_vetoes.append(
                f"R-49 Run-Defense Bleed Ceiling (Home "
                f"def_rush={h_def_rush:.1f} >= 180 vs Away rush={a_rush:.1f} >= "
                f"150)"
            )
        if fcs_veto:
            governance_vetoes.append("FCS Opponent Disparity (Uncalibrated Power Rating Prior)")

        governance_status = "VETOED" if governance_vetoes else "APPROVED"

        if ev_roi >= 0.03 and edge >= 0.02:
            qualifying.append(
                {
                    "date": date,
                    "game_id": gid,
                    "matchup": f"{a_name} @ {h_name}",
                    "market": ev["market"],
                    "side": ev["side"],
                    "team": ev["team"],
                    "line": ev["line"],
                    "best_book": ev["best_book"],
                    "best_price": ev["best_price"],
                    "consensus_price": ev["consensus_price"],
                    "n_books": ev["n_books"],
                    "model_prob": ev["model_prob"],
                    "be_prob": ev["be_prob"],
                    "edge_prob": ev["edge_prob"],
                    "ev_roi": ev["ev_roi"],
                    "quarter_kelly": ev["quarter_kelly"],
                    "r33_flag": r33,
                    "raw_spread_diff": diff,
                    "home_qbs": g["home_profile"].get("qbs", []),
                    "away_qbs": g["away_profile"].get("qbs", []),
                    "weather_note": g.get("weather_note", "Clean"),
                    "governance_status": governance_status,
                    "governance_vetoes": governance_vetoes,
                }
            )

print(f"Found {len(qualifying)} qualifying candidate evals:\n")
for q in qualifying:
    gov_str = f"[{q.get('governance_status', 'APPROVED')}]"
    if q.get("governance_vetoes"):
        gov_str += " VETO REASONS: " + "; ".join(q["governance_vetoes"])
    print(f"Date: {q['date']} | Matchup: {q['matchup']} ({q['game_id']}) {gov_str}")
    print(f"  Candidate: {q['market']} {q['side']} {q['team']} {q['line']}")
    print(
        f"  Price: Best {q['best_price']} ({q['best_book']}) | Cons "
        f"{q['consensus_price']} ({q['n_books']} books)"
    )
    print(
        f"  Model P: {q['model_prob'] * 100:.1f}% | BE P: "
        f"{q['be_prob'] * 100:.1f}% | Edge: {q['edge_prob'] * 100:+.2f}% | EV "
        f"ROI: {q['ev_roi'] * 100:+.2f}% | QK: {q['quarter_kelly']:.4f}u"
    )
    print(f"  R33 Parity Flag: {q['r33_flag']} (Raw Spread Diff: {q['raw_spread_diff']:.2f} pts)")
    print(f"  Weather: {q['weather_note']}")
    print("-" * 80)
