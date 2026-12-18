import json
import urllib.request

from cfb_analytics.config import cfbd_api_key

key = cfbd_api_key(required=False)
headers = {"Authorization": f"Bearer {key}"} if key else {}

url = "https://api.collegefootballdata.com/games/players?year=2026&week=6&gameId=401871052"
req = urllib.request.Request(url, headers=headers)
with urllib.request.urlopen(req) as resp:
    data = json.loads(resp.read().decode("utf-8"))
    for item in data:
        for t in item.get("teams", []):
            school = t.get("school")
            print(f"School: {school}")
            for cat in t.get("categories", []):
                if cat.get("name") in ["passing", "rushing"]:
                    print(f"  {cat.get('name')}:")
                    for typ in cat.get("types", []):
                        if typ.get("name") in ["YDS", "C/ATT"]:
                            for ath in typ.get("athletes", []):
                                print(
                                    f"    {ath.get('name')}: {typ.get('name')} = {ath.get('stat')}"
                                )
