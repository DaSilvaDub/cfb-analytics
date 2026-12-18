import json
from pathlib import Path

REPO_ROOT = Path(".").resolve()
DB_PATH = REPO_ROOT / "data" / "cfb.sqlite3"
SIM_PATH = REPO_ROOT / "data" / "reports" / "2026-11-07" / "2026-11-07-master-v2-sim.json"

with open(SIM_PATH, encoding="utf-8") as f:
    sim_data = json.load(f)

games = [g for g in sim_data["games"] if g["football_date"] == "2026-11-07"]

print(f"Total Saturday games: {len(games)}")


def get_buy_to(model_prob: float, min_edge: float = 0.02, min_ev: float = 0.03) -> str:
    target_be = model_prob - min_edge
    target_be_ev = model_prob / (1.0 + min_ev)
    final_be = min(target_be, target_be_ev)
    if final_be <= 0.0 or final_be >= 1.0:
        return "N/A"
    if final_be > 0.50:
        _dec = 1.0 / final_be
        american = -round((final_be / (1.0 - final_be)) * 100)
    else:
        american = round(((1.0 - final_be) / final_be) * 100)
        american = f"+{american}"
    return str(american)


all_cands = []
for g in games:
    gid = g["game_id"]
    h_name = g["home_name"]
    a_name = g["away_name"]
    m = g["model"]
    mk = g["market"]
    r33 = m.get("r33_parity_flag", False)
    diff = m.get("raw_spread_diff", 0.0)
    h_qbs = g["home_profile"].get("qbs", [])
    a_qbs = g["away_profile"].get("qbs", [])

    for ev in g.get("market_evals", []):
        ev_roi = ev.get("ev_roi", 0.0)
        edge = ev.get("edge_prob", 0.0)
        best_price = ev.get("best_price", -110)
        market = ev.get("market")
        side = ev.get("side")
        line = ev.get("line", 0.0)
        team = ev.get("team")

        vetoes = []
        if best_price < -140:
            vetoes.append(f"R-36 Price Ceiling ({best_price} < -140)")
        if r33:
            vetoes.append(f"R-33 Parity Alert (diff={diff:.1f}pt)")

        cand_qbs = h_qbs if side == "HOME" else a_qbs
        top_share = cand_qbs[0].get("att_share", 0.0) if cand_qbs else 0.0
        top_qb = cand_qbs[0].get("name", "Unknown") if cand_qbs else "Unknown"
        top_qbr = cand_qbs[0].get("avg_qbr")
        top_ypa = cand_qbs[0].get("ypa", 0.0)

        is_thin_fav = (market == "SPREAD" and -3.5 <= line <= -1.0) or (
            market == "ML" and 0.50 <= ev.get("model_prob", 0.5) <= 0.58
        )
        is_thin_dog = market == "SPREAD" and 1.0 <= line <= 3.5
        if (is_thin_fav or is_thin_dog) and top_share < 0.85:
            vetoes.append(f"Rule D QB Continuity ({top_qb} share={top_share:.1%})")

        # Hook caution (Invariant 15)
        hook_flag = False
        if (
            market == "TOTAL"
            and (abs(line - round(line)) == 0.5)
            and (line in [47.5, 57.5, 41.5, 51.5])
        ):
            hook_flag = True

        if ev_roi >= 0.03 and edge >= 0.02:
            buy_to = get_buy_to(ev["model_prob"])
            all_cands.append(
                {
                    "game_id": gid,
                    "matchup": f"{a_name} @ {h_name}",
                    "market": market,
                    "side": side,
                    "team": team,
                    "line": line,
                    "best_book": ev["best_book"],
                    "best_price": ev["best_price"],
                    "consensus_price": ev["consensus_price"],
                    "n_books": ev["n_books"],
                    "be_prob": ev["be_prob"],
                    "model_prob": ev["model_prob"],
                    "edge_prob": ev["edge_prob"],
                    "ev_roi": ev["ev_roi"],
                    "quarter_kelly": ev["quarter_kelly"],
                    "buy_to": buy_to,
                    "top_qb": f"{top_qb} (share: {top_share:.1%}, QBR: {top_qbr}, YPA: {top_ypa})",
                    "weather_note": g.get("weather_note", "Clean"),
                    "vetoes": vetoes,
                    "status": "APPROVED" if not vetoes else "VETOED",
                    "hook_flag": hook_flag,
                    "proj_spread_home": m.get("proj_spread_home"),
                    "proj_total": m.get("proj_total"),
                    "signed_home_spread": mk.get("signed_home_spread"),
                    "primary_total_line": mk.get("primary_total_line"),
                }
            )

app = [c for c in all_cands if c["status"] == "APPROVED"]
print(f"\nApproved Saturday candidates: {len(app)}")

by_mkt = {}
for c in app:
    by_mkt.setdefault(c["market"], []).append(c)

for mkt in ["SPREAD", "TOTAL", "ML"]:
    items = by_mkt.get(mkt, [])
    items.sort(key=lambda x: x["ev_roi"], reverse=True)
    print(f"\n=================== MARKET: {mkt} (Count: {len(items)}) ===================")
    for c in items[:15]:
        print(
            f"{c['matchup']} | {c['side']} {c['team']} {c['line']} | Best: "
            f"{c['best_price']} ({c['best_book']}) Cons: {c['consensus_price']} "
            f"({c['n_books']} bks) | ModP: {c['model_prob'] * 100:.1f}%, BE: "
            f"{c['be_prob'] * 100:.1f}%, Edge: {c['edge_prob'] * 100:+.2f}%, "
            f"EV: {c['ev_roi'] * 100:+.2f}%, QK: {c['quarter_kelly']:.2f}u, "
            f"BuyTo: {c['buy_to']} | ProjSp: {c['proj_spread_home']} (Mkt: "
            f"{c['signed_home_spread']}), ProjTot: {c['proj_total']} (Mkt: "
            f"{c['primary_total_line']}) | QB: {c['top_qb']}"
        )
