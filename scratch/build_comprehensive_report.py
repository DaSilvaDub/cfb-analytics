import json
from pathlib import Path

REPO_ROOT = Path(".").resolve()
sim_path = REPO_ROOT / "data" / "reports" / "2026-11-10" / "2026-11-10-master-v2-sim.json"

with open(sim_path, encoding="utf-8") as f:
    sim_data = json.load(f)

games = sim_data["games"]

print(f"Loaded {len(games)} games from {sim_path}")

# Check key metrics for each game
for g in games:
    date = g["football_date"]
    matchup = f"{g['away_name']} @ {g['home_name']}"
    m = g["model"]
    mk = g["market"]
    print(f"\n{date} | {matchup}")
    print(
        f"  Exp Score: {g['away_name']} {m['exp_away_pts']} - {g['home_name']} {m['exp_home_pts']}"
    )
    print(
        f"  Medians: H {m['home_median']}, A {m['away_median']}, M "
        f"{m['margin_median']}, T {m['total_median']}"
    )
    print(f"  SDs: H {m['home_sd']}, A {m['away_sd']}, M {m['margin_sd']}, T {m['total_sd']}")
    print(f"  IQRs: H {m['home_iqr']}, A {m['away_iqr']}, M {m['margin_iqr']}, T {m['total_iqr']}")
    print(
        f"  Key Margins: 3: {m['key_3_pct']}%, 7: {m['key_7_pct']}%, 10: "
        f"{m['key_10_pct']}%, 14: {m['key_14_pct']}%, OT: {m['ot_pct']}%"
    )
    print(f"  Market: Spread {mk.get('signed_home_spread')}, Total {mk.get('primary_total_line')}")
    print(f"  Model Proj: Spread {m['proj_spread_home']}, Total {m['proj_total']}")
    print(f"  Win Prob: H {m['win_prob_home'] * 100:.2f}%, A {m['win_prob_away'] * 100:.2f}%")
