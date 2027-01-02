import json
import math
import urllib.request
from datetime import datetime, timedelta, timezone

LEAGUES = [("all", "Football")]

def get_day(offset):
    day = datetime.now(timezone.utc) + timedelta(hours=3) + timedelta(days=offset)
    ymd = day.strftime("%Y%m%d")
    events = []
    for code, name in LEAGUES:
        url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{code}/scoreboard?dates={ymd}&limit=1000"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.load(r)
            for e in data.get("events", []):
                e["_league"] = name
                e["_code"] = code
                events.append(e)
        except Exception as ex:
            print("ERROR", code, ymd, ex)
    return events

def pois(k, lam):
    return math.exp(-lam) * lam**k / math.factorial(k)

def markets(lh, la, hs, as_):
    p = {}
    def add(name, ok, pr):
        if ok:
            p[name] = p.get(name, 0) + pr
    for h in range(10):
        for a in range(10):
            pr = pois(h, lh) * pois(a, la)
            t = h + a
            for name, ok in [
                ("1 Win", h > a), ("2 Win", a > h),
                ("1X", h >= a), ("X2", a >= h), ("12", h != a),
                ("Over 1.5", t > 1), ("Over 2.5", t > 2), ("Over 3.5", t > 3),
                ("Under 2.5", t < 3), ("Under 3.5", t < 4), ("Under 4.5", t < 5),
                ("BTTS", h > 0 and a > 0), ("BTTS No", h == 0 or a == 0),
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
            ]:
                add(name, ok, pr)
    total = p["1 Win"] + p["2 Win"]
    p["Home DNB"] = p["1 Win"] / total
    p["Away DNB"] = p["2 Win"] / total
    if hs["n"] and as_["n"]:
        over_rate = (hs["over25"] / hs["n"] + as_["over25"] / as_["n"]) / 2
        btts_rate = (hs["btts"] / hs["n"] + as_["btts"] / as_["n"]) / 2
        p["Over 2.5"] = p["Over 2.5"] * 0.65 + over_rate * 0.35
        p["Under 2.5"] = 1 - p["Over 2.5"]
        p["BTTS"] = p["BTTS"] * 0.65 + btts_rate * 0.35
        p["BTTS No"] = 1 - p["BTTS"]
    return p

def new_stats():
    return {"n": 0, "gf": 0, "ga": 0, "pts": 0, "wgf": 0, "wga": 0, "w": 0,
            "home": {"n": 0, "gf": 0, "ga": 0},
            "away": {"n": 0, "gf": 0, "ga": 0},
            "over25": 0, "btts": 0}

def dummy_stats():
    s = new_stats()
    s.update({"n": 3, "gf": 4, "ga": 4, "pts": 4, "wgf": 4, "wga": 4, "w": 3,
              "over25": 1, "btts": 1})
    s["home"] = {"n": 2, "gf": 3, "ga": 2}
    s["away"] = {"n": 1, "gf": 1, "ga": 2}
    return s

past = []
for offset in range(-45, 0, 2):
    past += get_day(offset)

future = []
for offset in range(0, 3):
    future += get_day(offset)

print("Past events:", len(past))
print("Future events:", len(future))

stats = {}
league_goals = {}
league_games = {}

for e in past:
    try:
        c = e["competitions"][0]
        if not c["status"]["type"]["completed"]:
            continue
        home = next(x for x in c["competitors"] if x["homeAway"] == "home")
        away = next(x for x in c["competitors"] if x["homeAway"] == "away")
        hg = int(home["score"])
        ag = int(away["score"])
        days_ago = max(0, (datetime.now(timezone.utc) -
                           datetime.fromisoformat(e["date"].replace("Z", "+00:00"))).days)
        weight = math.exp(-days_ago / 35)
        league_goals[e["_league"]] = league_goals.get(e["_league"], 0) + hg + ag
        league_games[e["_league"]] = league_games.get(e["_league"], 0) + 1
        for team, gf, ga, side in [(home, hg, ag, "home"), (away, ag, hg, "away")]:
            name = team["team"]["displayName"]
            s = stats.setdefault(name, new_stats())
            s["n"] += 1
            s["gf"] += gf
            s["ga"] += ga
            s["wgf"] += gf * weight
            s["wga"] += ga * weight
            s["w"] += weight
            s["pts"] += 3 if gf > ga else 1 if gf == ga else 0
            s[side]["n"] += 1
            s[side]["gf"] += gf
            s[side]["ga"] += ga
            if hg + ag > 2:
                s["over25"] += 1
            if hg > 0 and ag > 0:
                s["btts"] += 1
    except Exception:
        continue

picks = []
seen = set()
now = datetime.now(timezone.utc)

for e in future:
    try:
        if e["id"] in seen:
            continue
        seen.add(e["id"])
        c = e["competitions"][0]
        if c["status"]["type"]["completed"]:
            continue
        kickoff = datetime.fromisoformat(e["date"].replace("Z", "+00:00"))
        if kickoff <= now:
            continue
        home = next(x for x in c["competitors"] if x["homeAway"] == "home")
        away = next(x for x in c["competitors"] if x["homeAway"] == "away")
        hn = home["team"]["displayName"]
        an = away["team"]["displayName"]
        hs = stats.get(hn, dummy_stats())
        as_ = stats.get(an, dummy_stats())

        if league_games.get(e["_league"], 0) >= 8:
            league_avg = league_goals[e["_league"]] / league_games[e["_league"]] / 2
        else:
            league_avg = 1.35
        league_avg = max(1.05, min(1.7, league_avg))

        home_attack = (hs["home"]["gf"] / hs["home"]["n"] * 0.6 + hs["wgf"] / hs["w"] * 0.4) if hs["home"]["n"] >= 2 else hs["wgf"] / hs["w"]
        away_defence = (as_["away"]["ga"] / as_["away"]["n"] * 0.6 + as_["wga"] / as_["w"] * 0.4) if as_["away"]["n"] >= 2 else as_["wga"] / as_["w"]
        away_attack = (as_["away"]["gf"] / as_["away"]["n"] * 0.6 + as_["wgf"] / as_["w"] * 0.4) if as_["away"]["n"] >= 2 else as_["wgf"] / as_["w"]
        home_defence = (hs["home"]["ga"] / hs["home"]["n"] * 0.6 + hs["wga"] / hs["w"] * 0.4) if hs["home"]["n"] >= 2 else hs["wga"] / hs["w"]

        form_diff = (hs["pts"] / hs["n"] - as_["pts"] / as_["n"]) * 0.06
        lh = league_avg * (home_attack / league_avg) * (away_defence / league_avg) * 1.10
        la = league_avg * (away_attack / league_avg) * (home_defence / league_avg) * 0.92
        lh *= 1 + form_diff
        la *= 1 - form_diff
        lh = max(0.25, min(3.2, lh))
        la = max(0.2, min(3.0, la))

        for market, prob in markets(lh, la, hs, as_).items():
            odds = 1 / prob
            if 1.20 <= odds <= 3.20 and prob >= 0.31:
                picks.append({
                    "match": f"{hn} vs {an}",
                    "league": e["_league"],
                    "league_code": e["_code"],
                    "time": e["date"],
                    "market": market,
                    "confidence": round(prob * 100),
                    "odds": round(odds, 2),
                    "homeLogo": home["team"].get("logo", ""),
                    "awayLogo": away["team"].get("logo", "")
                })
    except Exception as ex:
        print("SKIP", ex)
        continue

picks.sort(key=lambda x: x["confidence"], reverse=True)
print("Market picks:", len(picks))

with open("picks.json", "w") as f:
    json.dump({
        "updated": datetime.now(timezone.utc).isoformat(),
        "picks": picks
    }, f)
