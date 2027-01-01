import json, math, urllib.request
from datetime import datetime, timedelta, timezone
from collections import defaultdict

def get_day(offset):
    day = datetime.now(timezone.utc) + timedelta(days=offset)
    ymd = day.strftime("%Y%m%d")
    url = "https://site.api.espn.com/apis/site/v2/sports/soccer/all/scoreboard"
    url += "?dates=" + ymd + "&limit=1000"
    req = urllib.request.Request(url, headers={"User-Agent": "curl/8.0"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return json.load(r).get("events", [])
    except Exception as e:
        print(ymd, e)
        return []

def teams(e):
    c = e["competitions"][0]
    h = [x for x in c["competitors"] if x["homeAway"] == "home"][0]
    a = [x for x in c["competitors"] if x["homeAway"] == "away"][0]
    return c, h, a

def pois(k, l):
    return math.exp(-l) * l ** k / math.factorial(k)

def probs(lh, la):
    p = defaultdict(float)
    for h in range(10):
        for a in range(10):
            pr = pois(h, lh) * pois(a, la)
            t = h + a
            rules = [
                ("1 Win", h > a), ("2 Win", a > h),
                ("1X", h >= a), ("X2", a >= h), ("12", h != a),
                ("Over 1.5", t > 1), ("Over 2.5", t > 2),
                ("Over 3.5", t > 3), ("Under 2.5", t < 3),
                ("Under 3.5", t < 4), ("Under 4.5", t < 5),
                ("BTTS", h > 0 and a > 0),
                ("BTTS No", h == 0 or a == 0),
                ("Home Over 0.5", h > 0), ("Away Over 0.5", a > 0),
                ("Home Over 1.5", h > 1), ("Away Over 1.5", a > 1),
                ("Home Under 1.5", h < 2), ("Away Under 1.5", a < 2),
                ("Home -1.5", h - a >= 2), ("Away -1.5", a - h >= 2),
                ("Home +1.5", a - h < 2), ("Away +1.5", h - a < 2),
                ("1 Win + Over 1.5", h > a and t > 1),
                ("2 Win + Over 1.5", a > h and t > 1),
                ("1 Win + BTTS", h > a and a > 0),
                ("2 Win + BTTS", a > h and h > 0),
                ("1X + Over 1.5", h >= a and t > 1),
                ("X2 + Over 1.5", a >= h and t > 1),
                ("1X + BTTS", h >= a and h > 0 and a > 0),
                ("X2 + BTTS", a >= h and h > 0 and a > 0),
                ("Over 2.5 + BTTS", t > 2 and h > 0 and a > 0),
            ]
            for market, ok in rules:
                if ok:
                    p[market] += pr
    total = p["1 Win"] + p["2 Win"]
    if total > 0:
        p["Home DNB"] = p["1 Win"] / total
        p["Away DNB"] = p["2 Win"] / total
    return p

future = []
for offset in range(-1, 4):
    future += get_day(offset)
print("future events", len(future))

past = []
for offset in range(-45, 0, 3):
    past += get_day(offset)
print("past events", len(past))

stats = defaultdict(lambda: {"gf": 0, "ga": 0, "n": 0})
for e in past:
    try:
        c, h, a = teams(e)
        if not c["status"]["type"]["completed"]:
            continue
        hs = int(h["score"])
        aws = int(a["score"])
        for team, gf, ga in [(h, hs, aws), (a, aws, hs)]:
            s = stats[team["team"]["displayName"]]
            s["gf"] += gf
            s["ga"] += ga
            s["n"] += 1
    except Exception:
        continue

picks = []
seen = set()
for e in future:
    try:
        if e["id"] in seen:
            continue
        seen.add(e["id"])
        c, h, a = teams(e)
        if c["status"]["type"]["completed"]:
            continue
        hn = h["team"]["displayName"]
        an = a["team"]["displayName"]
        hs = stats[hn]
        ans = stats[an]
        lh, la = 1.45, 1.15
        if hs["n"] >= 2 and ans["n"] >= 2:
            lh = ((hs["gf"] / hs["n"]) + (ans["ga"] / ans["n"])) / 2 * 1.12
            la = ((ans["gf"] / ans["n"]) + (hs["ga"] / hs["n"])) / 2 * 0.92
            lh = max(0.25, min(3.2, lh))
            la = max(0.2, min(3.0, la))
        league = "Football"
        try:
            league = e.get("league", {}).get("name", league)
        except Exception:
            pass
        markets = []
        for market, pr in probs(lh, la).items():
            odds = 1 / pr
            if 1.25 <= odds <= 2.60 and pr >= 0.38:
                markets.append((pr, market, odds))
        markets.sort(reverse=True)
        for pr, market, odds in markets[:14]:
            picks.append({
                "match": hn + " vs " + an,
                "league": league,
                "league_code": "all",
                "time": e["date"],
                "pick": market,
                "market": market,
                "confidence": round(pr * 100),
                "odds": round(odds, 2),
            })
    except Exception:
        continue

picks = sorted(picks, key=lambda x: (x["time"], -x["confidence"]))[:5000]
now = datetime.now(timezone.utc)
with open("picks.json", "w") as f:
    json.dump({"updated": now.isoformat(), "picks": picks}, f, indent=2)
print("market picks", len(picks))
