import json
import sqlite3
import urllib.request

from cfb_analytics.config import cfbd_api_key

con = sqlite3.connect("data/cfb.sqlite3")
cur = con.cursor()

games = []
for r in cur.execute("""
    SELECT g.game_id, g.kickoff_utc, ht.school, at.school, g.home_points, g.away_points, g.completed
    FROM games g
    JOIN teams ht ON g.home_team_id = ht.team_id
    JOIN teams at ON g.away_team_id = at.team_id
    WHERE g.football_date = '2026-10-09'
"""):
    games.append((r[0].replace("cfbd:", ""), r[2], r[3], r[4], r[5]))

key = cfbd_api_key(required=False)
headers = {"Authorization": f"Bearer {key}"} if key else {}

print("\n--- Team Stats from CFBD for Week 6 / 2026-10-09 games ---")
for gid, home, away, hp, ap in games:
    url = f"https://api.collegefootballdata.com/games/teams?year=2026&week=6&gameId={gid}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            print("\n==========================================")
            print(f"GAME: {away} ({ap}) at {home} ({hp}) [ID: {gid}]")
            for item in data:
                if str(item.get("id")) == gid:
                    for t in item.get("teams", []):
                        school = t.get("school")
                        homeAway = t.get("homeAway")
                        pts = t.get("points")
                        print(f"\n  {school} ({homeAway.upper()}) - Final Points: {pts}")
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
                                "firstDowns",
                                "possessionTime",
                            ]:
                                print(f"    {cat}: {val}")
    except Exception as e:
        print(f"Error {gid}: {e}")
