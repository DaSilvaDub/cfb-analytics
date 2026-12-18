import json

with open("data/reports/2026-11-06/2026-11-06-master-v2-sim.json", encoding="utf-8") as stream:
    sim = json.load(stream)
friday = [g for g in sim["games"] if g["football_date"] == "2026-11-06"]
for g in friday:
    print("================================================================================")
    print(g["away_name"], "@", g["home_name"], "(" + g["game_id"] + ")")
    print("Kickoff ET:", g.get("kickoff_utc"))
    print("Weather:", g.get("weather_note"))
    print("Market:", g["market"])
    m = g["model"]
    print(
        f"Model: {g['away_name']} {m['exp_away_pts']} @ {g['home_name']} "
        f"{m['exp_home_pts']} | Proj Spread: {m['proj_spread_home']} | Proj "
        f"Total: {m['proj_total']}"
    )
    print(
        f"Win Prob: Home {m['win_prob_home'] * 100:.2f}%, Away "
        f"{m['win_prob_away'] * 100:.2f}% | Key Margins: 3={m['key_3_pct']}%, "
        f"7={m['key_7_pct']}%, 10={m['key_10_pct']}%, 14={m['key_14_pct']}% | "
        f"OT: {m['ot_pct']}%"
    )
    print("Home QBs:")
    for q in g["home_profile"].get("qbs", []):
        print("  ", q)
    print("Away QBs:")
    for q in g["away_profile"].get("qbs", []):
        print("  ", q)
    print("Market Evals:")
    for ev in g.get("market_evals", []):
        print(
            f"   {ev['market']} {ev['side']} {ev['team']} line={ev['line']} | "
            f"Best: {ev['best_price']} ({ev['best_book']}) Cons: "
            f"{ev['consensus_price']} ({ev['n_books']} bks) | ModP: "
            f"{ev['model_prob'] * 100:.2f}%, BE: {ev['be_prob'] * 100:.2f}%, "
            f"Edge: {ev['edge_prob'] * 100:+.2f}%, EV: "
            f"{ev['ev_roi'] * 100:+.2f}%, QK: {ev['quarter_kelly']}"
        )
