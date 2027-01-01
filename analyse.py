import json, math, urllib.request, re
from datetime import datetime, timedelta, timezone
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed

FORCE = [
    ("uga.1", "Uganda Premier League"),
    ("ken.1", "Kenya Premier League"),
    ("tan.1", "Tanzania Premier League"),
    ("sui.1", "Swiss Super League"),
]

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "curl/8.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

def discover():
    leagues = dict(FORCE)
    try:
        url = "https://sports.core.api.espn.com/v2/sports/soccer/leagues?limit=1000"
        data = get(url)
        for item in data.get("items", []):
            m = re.search(r"/leagues/([^/?]+)", item.get("$ref", ""))
            if m:
                leagues.setdefault(m.group(1), m.group(1))
    except Exception as e:
        print("discover failed", e)
    print("leagues discovered", len(leagues))
    return list(leagues.items())

def board(code, start, end):
    dates = start.strftime("%Y%m%d") + "-" + end.strftime("%Y%m%d")
    url = "https://site.api.espn.com/apis/site/v2/sports/soccer/"
    url += code + "/scoreboard?dates=" + dates + "&limit=500"
    try:
        d = get(url)
        name = d.get("leagues", [{}])[0].get("name", code)
        return name, d.get("events", [])
    except Exception:
        return code, []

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
                ("1 Win", h > a),
                ("2 Win", a > h),
                ("1X", h >= a),
                ("X2", a >= h),
                ("12", h != a),
                ("Over 0.5", t > 0),
                ("Over 1.5", t > 1),
                ("Over 2.5", t > 2),
                ("Over 3.5", t > 3),
                ("Under 2.5", t < 3),
                ("Under 3.5", t < 4),
                ("Under 4.5", t < 5),
                ("BTTS", h > 0 and a > 0),
                ("BTTS No", h == 0 or a == 0),
                ("Home Over 0.5", h > 0),
                ("Away Over 0.5", a > 0),
                ("Home Over 1.5", h > 1),
                ("Away Over 1.5", a > 1),
                ("Home Under 1.5", h < 2),
                ("Away Under 1.5", a < 2),
                ("Home -1.5", h - a >= 2),
                ("Away -1.5", a - h >= 2),
                ("Home +1.5", a - h < 2),
                ("Away +1.5", h - a < 2),
                ("1 Win + Over 1.5", h > a and t > 1),
                ("2 Win + Over 1.5", a > h and t > 1),
                ("1 Win + BTTS", h > a and a > 0),
                ("2 Win + BTTS", a > h and h > 0),
                ("1 Win + Over 2.5", h > a and t > 2),
                ("2 Win + Over 2.5", a > h and t > 2),
                ("1X + Over 1.5", h >= a and t > 1),
                ("X2 + Over 1.5", a >= h and t > 1),
                ("1X + BTTS", h >= a and h > 0 and a > 0),
                ("X2 + BTTS", a >= h and h > 0 and a > 0),
                ("1X + Under 4.5", h >= a and t < 5),
                ("X2 + Under 4.5", a >= h and t < 5),
                ("Over 2.5 + BTTS", t > 2 and h > 0 and a > 0),
                ("Over 1.5 + BTTS", t > 1 and h > 0 and a > 0),
            ]
            for market, ok in rules:
                if ok:
                    p[market] += pr
    total = p["1 Win"] + p["2 Win"]
    if total > 0:
        p["Home DNB"] = p["1 Win"] / total
        p["Away DNB"] = p["2 Win"] / total
    return p

now = datetime.now(timezone.utc)

def scan(item):
    code, fallback = item
    out = []
    league, future = board(code, now, now + timedelta(days=6))
    if league == code:
        league = fallback
    future = [
        e for e in future
        if not e["competitions"][0]["status"]["type"]["completed"]
    ]
    if not future:
        return out
    _, past = board(code, now - timedelta(days=60), now)
    stats = defaultdict(lambda: {"gf": 0, "ga": 0, "n": 0})
    for e in past:
        try:
            c, h, a = teams(e)
            if not c["status"]["type"]["completed"]:
                continue
            hs = int(h["score"])
            aws = int(a["score"])
            pairs = [(h, hs, aws), (a, aws, hs)]
            for team, gf, ga in pairs:
                s = stats[team["team"]["displayName"]]
                s["gf"] += gf
                s["ga"] += ga
                s["n"] += 1
        except Exception:
            continue
    for e in future:
        try:
            c, h, a = teams(e)
            hn = h["team"]["displayName"]
            an = a["team"]["displayName"]
            hs = stats[hn]
            ans = stats[an]
            if hs["n"] < 3 or ans["n"] < 3:
                continue
            lh = ((hs["gf"] / hs["n"]) + (ans["ga"] / ans["n"])) / 2 * 1.12
            la = ((ans["gf"] / ans["n"]) + (hs["ga"] / hs["n"])) / 2 * 0.92
            lh = max(0.25, min(3.2, lh))
            la = max(0.2, min(3.0, la))
            markets = []
            for market, pr in probs(lh, la).items():
                odds = 1 / pr
                if 1.25 <= odds <= 2.60 and pr >= 0.38:
                    markets.append((pr, market, odds))
            markets.sort(reverse=True)
            for pr, market, odds in markets[:14]:
                out.append({
                    "match": hn + " vs " + an,
                    "league": league,
                    "league_code": code,
                    "time": e["date"],
                    "pick": market,
                    "market": market,
                    "confidence": round(pr * 100),
                    "odds": round(odds, 2),
                    "reason": "Expected goals %.2f-%.2f" % (lh, la),
                })
        except Exception:
            continue
    return out

picks = []
with ThreadPoolExecutor(max_workers=12) as ex:
    jobs = [ex.submit(scan, x) for x in discover()]
    for f in as_completed(jobs):
        try:
            picks += f.result()
        except Exception as e:
            print(e)

picks = sorted(picks, key=lambda x: (x["time"], -x["confidence"]))[:5000]
with open("picks.json", "w") as f:
    json.dump({"updated": now.isoformat(), "picks": picks}, f, indent=2)
print("market picks", len(picks))
