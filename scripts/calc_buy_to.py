"""Generate comprehensive metrics, buy-to cutoffs, and audit tables for Master Pipeline V2.0."""

import argparse
import json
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


def american_to_decimal(odds: float) -> float:
    if odds < 0:
        return 1.0 + (100.0 / (-odds))
    return 1.0 + (odds / 100.0)


def decimal_to_american(dec: float) -> int:
    if dec <= 1.0:
        return -10000
    if dec >= 2.0:
        return int(round((dec - 1.0) * 100.0))
    else:
        return int(round(-100.0 / (dec - 1.0)))


def calc_buy_to(model_p: float, min_ev: float = 0.03, min_edge: float = 0.02) -> tuple[int, int]:
    # Price for EV >= 3%: model_p * dec - 1.0 >= 0.03 => dec >= 1.03 / model_p
    dec_ev = 1.03 / model_p
    _buy_to_ev = decimal_to_american(dec_ev)

    # Price for Edge >= 2%: model_p - be_p >= 0.02 => be_p <= model_p - 0.02 => dec >= 1 /
    # (model_p - 0.02)
    dec_edge = 1.0 / max(0.001, model_p - min_edge)
    _buy_to_edge = decimal_to_american(dec_edge)

    # The more restrictive price (lower odds / lower payoff) is the minimum decimal, but we need
    # BOTH to hold:
    # dec >= max(dec_ev, dec_edge)
    dec_restrictive = max(dec_ev, dec_edge)
    buy_to_cutoff = decimal_to_american(dec_restrictive)
    return buy_to_cutoff, decimal_to_american(dec_ev)


print("GAME MODEL PROJECTIONS:")
print(
    "| Date | Matchup | Time ET | Model Score | Home Spread | Total | Home "
    "Win% | Medians (H/A/M/T) | SDs (H/A/M/T) | Key Landings (3/7/10/14) | OT% "
    "| R33 Flag |"
)
print("|---|---|---|---|---:|---:|---:|---|---|---|---:|---|")
for g in games:
    m = g["model"]
    mk = g["market"]
    h = g["home_name"]
    a = g["away_name"]
    d = g["football_date"]
    gid = g["game_id"]
    sp = mk.get("signed_home_spread")
    sp_str = f"{sp:+.1f}" if sp is not None else "N/A"
    tot = mk.get("primary_total_line")
    tot_str = f"{tot:.1f}" if tot is not None else "N/A"
    print(
        f"| {d} | {a} @ {h} | {g['kickoff_utc'][11:16]} UTC | {a} "
        f"{m['exp_away_pts']} – {h} {m['exp_home_pts']} | Model "
        f"{m['proj_spread_home']:+.1f} (Mkt {sp_str}) | Model "
        f"{m['proj_total']:.1f} (Mkt {tot_str}) | "
        f"{m['win_prob_home'] * 100:.1f}% | "
        f"{m['home_median']}/{m['away_median']}"
        f"/{m['margin_median']}/{m['total_median']} | "
        f"{m['home_sd']}/{m['away_sd']}/{m['margin_sd']}"
        f"/{m['total_sd']} | {m['key_3_pct']}% / {m['key_7_pct']}% "
        f"/ {m['key_10_pct']}% / {m['key_14_pct']}% | {m['ot_pct']}"
        f"% | {m['r33_parity_flag']} ({m['raw_spread_diff']:.1f}"
        "pt) |"
    )

print("\n" + "=" * 80)
print("CANDIDATE BUY-TO AND SENSITIVITY BREAKDOWN:")
candidates = []
for g in games:
    m = g["model"]
    mk = g["market"]
    for ev in g.get("market_evals", []):
        if ev.get("ev_roi", 0) >= 0.03 and ev.get("edge_prob", 0) >= 0.02:
            buy_to, buy_to_ev = calc_buy_to(ev["model_prob"])
            candidates.append(
                {
                    "date": g["football_date"],
                    "matchup": f"{g['away_name']} @ {g['home_name']}",
                    "game_id": g["game_id"],
                    "market": ev["market"],
                    "side": ev["side"],
                    "team": ev["team"],
                    "line": ev["line"],
                    "best_book": ev["best_book"],
                    "best_price": ev["best_price"],
                    "cons_price": ev["consensus_price"],
                    "n_books": ev["n_books"],
                    "model_prob": ev["model_prob"],
                    "be_prob": ev["be_prob"],
                    "edge_prob": ev["edge_prob"],
                    "ev_roi": ev["ev_roi"],
                    "qk": ev["quarter_kelly"],
                    "buy_to": buy_to,
                    "r33_flag": m.get("r33_parity_flag", False),
                    "raw_spread_diff": m.get("raw_spread_diff", 0.0),
                }
            )

for c in sorted(candidates, key=lambda x: (x["date"], -x["ev_roi"])):
    print(
        f"{c['date']} | {c['matchup']} | {c['market']} {c['side']} {c['team']} "
        f"{c['line']} | Best {c['best_price']} ({c['best_book']}) Cons "
        f"{c['cons_price']} ({c['n_books']}bks) | ModP: "
        f"{c['model_prob'] * 100:.1f}%, BE: {c['be_prob'] * 100:.1f}%, Edge: "
        f"{c['edge_prob'] * 100:+.2f}%, EV: {c['ev_roi'] * 100:+.2f}%, QK: "
        f"{c['qk']:.4f}u | Buy-To Cutoff: {c['buy_to']} | R33: {c['r33_flag']}"
    )
