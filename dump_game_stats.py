import os
import json
import urllib.request
from cfb_analytics.config import cfbd_api_key

key = cfbd_api_key(required=False)
headers = {"Authorization": f"Bearer {key}"} if key else {}

url = "https://api.collegefootballdata.com/games/teams?year=2026&week=6&gameId=401862794"
req = urllib.request.Request(url, headers=headers)
with urllib.request.urlopen(req) as resp:
    data = json.loads(resp.read().decode('utf-8'))
    print(json.dumps(data, indent=2))
