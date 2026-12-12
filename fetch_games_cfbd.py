import os
import json
import urllib.request
from cfb_analytics.config import cfbd_api_key

key = cfbd_api_key(required=False)
headers = {"Authorization": f"Bearer {key}"} if key else {}

url = "https://api.collegefootballdata.com/games?year=2026&week=7"
req = urllib.request.Request(url, headers=headers)
with urllib.request.urlopen(req) as resp:
    games = json.loads(resp.read().decode('utf-8'))
    for g in games:
        if str(g.get('id')) in ['401870766', '401871052', '401862794', '401869933']:
            print(g)
