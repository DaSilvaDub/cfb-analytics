import json
from pathlib import Path

repo_root = Path(".")
t0_path = (
    repo_root / "data" / "reports" / "2026-11-06" / "snapshots" / "Tminus1-1800-master-v2-sim.json"
)
t1_path = repo_root / "data" / "reports" / "2026-11-06" / "2026-11-06-master-v2-sim.json"

with open(t0_path, encoding="utf-8") as f:
    t0 = json.load(f)

with open(t1_path, encoding="utf-8") as f:
    t1 = json.load(f)

print(f"T-1 1800 games: {len(t0['games'])}, T-0 0400 games: {len(t1['games'])}")

# Filter to today's slate: 2026-11-06
t0_today = {g["game_id"]: g for g in t0["games"] if g["football_date"] == "2026-11-06"}
t1_today = {g["game_id"]: g for g in t1["games"] if g["football_date"] == "2026-11-06"}

print(f"\nToday's Slate (2026-11-06) Games Count: {len(t1_today)}")
for gid, g1 in t1_today.items():
    g0 = t0_today.get(gid, {})
    m1 = g1["model"]
    m0 = g0.get("model", {})
    mk1 = g1["market"]
    mk0 = g0.get("market", {})

    print("=" * 80)
    print(f"{g1['away_name']} @ {g1['home_name']} ({gid}) | Kickoff UTC: {g1['kickoff_utc']}")
    print(f"Weather: {g1.get('weather_note')}")
    print(
        f"Market Spread Home: T-1 {mk0.get('signed_home_spread')} -> T-0 "
        f"{mk1.get('signed_home_spread')}"
    )
    print(
        f"Market Total: T-1 {mk0.get('primary_total_line')} -> T-0 {mk1.get('primary_total_line')}"
    )
    print(
        f"Model Proj: Score {g1['away_name']} {m1['exp_away_pts']} - "
        f"{g1['home_name']} {m1['exp_home_pts']} | Proj Spread "
        f"{m1['proj_spread_home']} | Proj Total {m1['proj_total']}"
    )
    print(
        f"Win Prob: Home {m1['win_prob_home'] * 100:.2f}%, Away "
        f"{m1['win_prob_away'] * 100:.2f}% | Key 3: {m1['key_3_pct']}%, Key 7: "
        f"{m1['key_7_pct']}%, OT: {m1['ot_pct']}%"
    )

    print("\nMarket Evals (T-0 04:00 AM):")
    for ev in g1.get("market_evals", []):
        print(
            f"  {ev['market']} {ev['side']} {ev['team']} line={ev['line']} | "
            f"Best: {ev['best_price']} ({ev['best_book']}) Cons: "
            f"{ev['consensus_price']} ({ev['n_books']} bks) | ModP: "
            f"{ev['model_prob'] * 100:.1f}%, BE: {ev['be_prob'] * 100:.1f}%, "
            f"Edge: {ev['edge_prob'] * 100:+.2f}%, EV: "
            f"{ev['ev_roi'] * 100:+.2f}%, QK: {ev['quarter_kelly']}"
        )
