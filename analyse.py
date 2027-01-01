import os, json, requests
from datetime import datetime
from zoneinfo import ZoneInfo

KEY = os.environ["API_FOOTBALL_KEY"]
H = {"x-apisports-key": KEY}
BASE = "https://v3.football.api-sports.io"
today = datetime.now(ZoneInfo("Africa/Kampala")).strftime("%Y-%m-%d")

fixtures = requests.get(f"{BASE}/fixtures", headers=H, params={"date": today, "timezone": "Africa/Kampala"}).json()["response"]
fixtures = [f for f in fixtures if f["fixture"]["status"]["short"] == "NS"]
print("Fixtures:", len(fixtures))

picks = []
for f in fixtures[:40]:
    fid = f["fixture"]["id"]
    r = requests.get(f"{BASE}/predictions", headers=H, params={"fixture": fid}).json()["response"]
    if not r:
        continue
    p = r[0]
    percent = p["predictions"]["percent"]
    home = int(percent["home"].strip("%") or 0)
    draw = int(percent["draw"].strip("%") or 0)
    away = int(percent["away"].strip("%") or 0)
    best = max(home, draw, away)
    if best < 45:
        continue
    picks.append({
        "fixture": fid,
        "time": f["fixture"]["date"],
        "league": f["league"]["name"],
        "country": f["league"]["country"],
        "home": f["teams"]["home"]["name"],
        "away": f["teams"]["away"]["name"],
        "percent": percent,
        "advice": p["predictions"]["advice"],
        "under_over": p["predictions"]["under_over"],
        "confidence": best
    })

picks.sort(key=lambda x: x["confidence"], reverse=True)
json.dump({"date": today, "picks": picks[:15]}, open("picks.json", "w"), indent=2)
print("Picks:", len(picks[:15]))
