import json, os, random, math, urllib.request, urllib.parse
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Africa/Kampala")
KEY = os.environ.get("API_FOOTBALL_KEYS", "").strip()
BASE = "https://v3.football.api-sports.io"
calls = 0

CATS = [
    ("akatambula", 50, 55, [6]),
    ("odd20", 20, 21, [9]),
    ("odd10", 10, 11, [6, 5]),
    ("odd5", 5, 6, [3]),
    ("odd4", 4, 5, [3]),
    ("sure3", 3, 4, [2]),
    ("odd2", 2, 3, [2]),
    ("single", 2, 3, [1]),
]

def api(path, params):
    global calls
    calls += 1
    url = BASE + path + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"x-apisports-key": KEY})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    print(path, params, "results", data.get("results"), "errors", data.get("errors"))
    return data

def conf(odds):
    return max(35, min(95, round(100 / odds)))

def safe_bonus(market):
    if market in ["1X", "X2", "Over 1.5", "Under 3.5", "Under 4.5", "Home +1.5", "Away +1.5", "Home +0.5", "Away +0.5"]:
        return 12
    if market in ["BTTS No", "Home -1.5", "Away -1.5", "Over 2.5"]:
        return -8
    return 0

def market_name(bet, value):
    if bet == "Double Chance":
        return {"Home/Draw": "1X", "Draw/Away": "X2", "Home/Away": "12"}.get(value)
    if bet == "Goals Over/Under":
        return value if value in ["Over 1.5", "Over 2.5", "Under 2.5", "Under 3.5", "Under 4.5"] else None
    if bet == "Both Teams Score":
        return "BTTS Yes" if value == "Yes" else "BTTS No" if value == "No" else None
    if bet == "Match Winner":
        return {"Home": "Home Win", "Away": "Away Win", "Draw": "Draw"}.get(value)
    if bet == "Asian Handicap":
        return value if value in ["Home +1.5", "Away +1.5", "Home +0.5", "Away +0.5", "Home -1.5", "Away -1.5"] else None
    return None

def fetch_picks(dates):
    picks = []
    for date in dates:
        fixtures = api("/fixtures", {"date": date, "timezone": "Africa/Kampala"}).get("response", [])
        by_id = {}
        for f in fixtures:
            if f["fixture"]["status"]["short"] in ["NS", "TBD"]:
                by_id[f["fixture"]["id"]] = f
        print(date, "upcoming fixtures", len(by_id))
        page, total_pages = 1, 1
        while page <= min(total_pages, 6):
            data = api("/odds", {"date": date, "timezone": "Africa/Kampala", "page": page})
            total_pages = data.get("paging", {}).get("total", 1)
            for item in data.get("response", []):
                f = by_id.get(item["fixture"]["id"])
                if not f:
                    continue
                home, away = f["teams"]["home"]["name"], f["teams"]["away"]["name"]
                kickoff = datetime.fromisoformat(f["fixture"]["date"].replace("Z", "+00:00")).astimezone(TZ)
                best = {}
                for book in item.get("bookmakers", [])[:3]:
                    for bet in book.get("bets", []):
                        for v in bet.get("values", []):
                            name = market_name(bet["name"], v["value"])
                            if not name:
                                continue
                            try:
                                odds = float(v["odd"])
                            except:
                                continue
                            if 1.01 < odds <= 6 and (name not in best or odds > best[name]):
                                best[name] = odds
                for market, odds in best.items():
                    picks.append({
                        "match": f"{home} vs {away}",
                        "league": f["league"]["name"],
                        "date": kickoff.date().isoformat(),
                        "time": kickoff.strftime("%H:%M"),
                        "market": market,
                        "confidence": conf(odds),
                        "odds": round(odds, 2),
                        "homeLogo": f["teams"]["home"].get("logo", ""),
                        "awayLogo": f["teams"]["away"].get("logo", ""),
                        "score": ""
                    })
            page += 1
    return picks

def choose(pool, target, maximum, count, seed):
    rng = random.Random(seed)
    best, best_score = [], -999
    for attempt in range(12000):
        chosen, used, total = [], set(), 1.0
        for step in range(count):
            remaining = count - step
            ideal = (target / total) ** (1 / remaining)
            candidates = []
            for p in pool:
                if p["match"] in used:
                    continue
                score = p["confidence"] + safe_bonus(p["market"]) - abs(math.log(p["odds"] / ideal)) * 70 + rng.random() * 10
                candidates.append((score, p))
            if not candidates:
                break
            candidates.sort(key=lambda x: x[0], reverse=True)
            pick = candidates[int((rng.random() ** 2) * min(25, len(candidates)))][1]
            chosen.append(pick)
            used.add(pick["match"])
            total *= pick["odds"]
            if total > maximum:
                break
        if len(chosen) == count and target <= total <= maximum:
            score = sum(p["confidence"] + safe_bonus(p["market"]) for p in chosen) / count
            if score > best_score:
                best, best_score = chosen, score
    return best

def build_tickets(picks, dates):
    tickets = {}
    for date in dates:
        by_match = {}
        for p in picks:
            if p["date"] == date:
                by_match.setdefault(p["match"], []).append(p)
        pool = []
        for options in by_match.values():
            options.sort(key=lambda p: p["confidence"] + safe_bonus(p["market"]), reverse=True)
            pool.extend(options[:4])
        used, result = set(), {}
        for cat_id, target, maximum, counts in CATS:
            available = [p for p in pool if p["match"] not in used]
            ticket = []
            for count in counts:
                ticket = choose(available, target, maximum, count, date + cat_id + str(count))
                if ticket:
                    break
            result[cat_id] = ticket
            used.update(p["match"] for p in ticket)
            total = 1
            for p in ticket:
                total *= p["odds"]
            print(date, cat_id, len(ticket), round(total, 2))
        tickets[date] = result
    return tickets

def main():
    if not KEY:
        print("Missing API_FOOTBALL_KEYS")
        raise SystemExit(1)
    today = datetime.now(TZ).date()
    dates = [today.isoformat(), (today + timedelta(days=1)).isoformat()]
    picks = fetch_picks(dates)
    picks.sort(key=lambda p: (p["date"], p["time"], p["match"], -p["confidence"]))
    tickets = build_tickets(picks, dates)
    with open("picks.json", "w") as out:
        json.dump({"picks": picks, "tickets": tickets}, out, indent=2)
    print("API calls used:", calls)
    print("Picks:", len(picks), "Matches:", len(set(p["match"] for p in picks)))

if __name__ == "__main__":
    main()
