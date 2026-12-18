import json

with open("data/reports/2026-11-06/2026-11-06-master-v2-sim.json", encoding="utf-8") as stream:
    sim = json.load(stream)
for g in sim["games"]:
    if g["football_date"] == "2026-11-06" and "Illinois" in g["home_name"]:
        print("FOUND:", g["away_name"], "@", g["home_name"], g["game_id"])
        print("Market:", g["market"])
        print("Model:", g["model"])
        print("Home QBs:", g["home_profile"]["qbs"])
        print("Away QBs:", g["away_profile"]["qbs"])
        print("Evals:")
        for ev in g["market_evals"]:
            print(" ", ev)
