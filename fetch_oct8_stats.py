import json
import urllib.request

from cfb_analytics.config import cfbd_api_key

key = cfbd_api_key(required=False)
headers = {"Authorization": f"Bearer {key}"} if key else {}

game_ids = ["401870766", "401871052", "401862794", "401869933"]

for gid in game_ids:
    url = f"https://api.collegefootballdata.com/games/teams?year=2026&week=6&gameId={gid}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            print("\n==========================================")
            print(f"GAME ID: {gid}")
            for item in data:
                if str(item.get("id")) == gid:
                    for t in item.get("teams", []):
                        school = t.get("school")
                        homeAway = t.get("homeAway")
                        pts = t.get("points")
                        print(f"\n  {school} ({homeAway.upper()}) - Final Score: {pts}")
                        for st in t.get("stats", []):
                            cat = st.get("category")
                            val = st.get("stat")
                            if cat in [
                                "rushingYards",
                                "rushingAttempts",
                                "yardsPerRushAttempt",
                                "netPassingYards",
                                "completionAttempts",
                                "yardsPerPass",
                                "totalYards",
                                "turnovers",
                                "fumblesLost",
                                "interceptions",
                                "possessionTime",
                                "firstDowns",
                            ]:
                                print(f"    {cat}: {val}")
    except Exception as e:
        print(f"Error querying {gid}: {e}")
