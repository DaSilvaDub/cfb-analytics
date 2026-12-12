import os
import json
import urllib.request
from cfb_analytics.config import cfbd_api_key

key = cfbd_api_key(required=False)
headers = {"Authorization": f"Bearer {key}"} if key else {}

game_ids = ['401870766', '401871052', '401862794', '401869933']

for gid in game_ids:
    url = f"https://api.collegefootballdata.com/games/players?year=2026&week=6&gameId={gid}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            print(f"\n==========================================")
            print(f"GAME ID: {gid}")
            for item in data:
                for team in item.get('teams', []):
                    school = team.get('school')
                    print(f"--- {school} ---")
                    for cat in team.get('categories', []):
                        name = cat.get('name')
                        if name in ['passing', 'rushing']:
                            print(f"  Category: {name}")
                            for typ in cat.get('types', []):
                                tname = typ.get('name')
                                for ath in typ.get('athletes', []):
                                    print(f"    {ath.get('name')}: {tname} = {ath.get('stat')}")
    except Exception as e:
        print(f"Error {gid}: {e}")
