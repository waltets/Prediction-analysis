import json, urllib.request, hashlib
from datetime import datetime, timedelta
from itertools import combinations
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Africa/Kampala")
LEAGUES = {
 "eng.1":"Premier League","eng.2":"Championship","eng.3":"League One","eng.4":"League Two",
 "esp.1":"La Liga","esp.2":"La Liga 2","ita.1":"Serie A","ita.2":"Serie B",
 "ger.1":"Bundesliga","ger.2":"2. Bundesliga","fra.1":"Ligue 1","fra.2":"Ligue 2",
 "ned.1":"Eredivisie","ned.2":"Eerste Divisie","por.1":"Primeira Liga",
 "bel.1":"Belgian Pro League","sco.1":"Scottish Premiership","sco.2":"Scottish Championship",
 "tur.1":"Super Lig","aut.1":"Austrian Bundesliga","sui.1":"Swiss Super League",
 "den.1":"Danish Superliga","nor.1":"Eliteserien","swe.1":"Allsvenskan",
 "pol.1":"Ekstraklasa","cze.1":"Czech First League","gre.1":"Super League Greece",
 "cro.1":"HNL","rou.1":"Liga I","bul.1":"First League","hun.1":"NB I",
 "usa.1":"MLS","mex.1":"Liga MX","bra.1":"Brasileirao","arg.1":"Liga Profesional",
 "col.1":"Primera A","chi.1":"Primera Division","per.1":"Liga 1",
 "uefa.champions":"Champions League","uefa.europa":"Europa League",
 "uefa.europa.conf":"Conference League","eng.fa":"FA Cup","eng.league_cup":"League Cup",
 "esp.copa_del_rey":"Copa del Rey","ita.coppa_italia":"Coppa Italia",
 "ger.dfb_pokal":"DFB Pokal","fra.coupe_de_france":"Coupe de France"
}
# Early only leagues
EARLY_LEAGUES = {
 "aus.1":"A-League Australia","jpn.1":"J1 League Japan",
 "kor.1":"K League 1 Korea","chn.1":"Chinese Super League",
 "ind.1":"Indian Super League","tha.1":"Thai League 1",
 "idn.1":"Liga 1 Indonesia","mys.1":"Malaysia Super League",
 "sgp.1":"Singapore Premier League","vnm.1":"V.League 1 Vietnam"
}
CATS = [("odd2",2,2.5,2),("sure3",3,3.75,3),("odd4",4,5,3),("odd5",5,6.25,3),
        ("odd10",10,12.5,5),("odd20",20,25,6),("odd50",50,62.5,8)]

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

def strength(t):
    try: w = int(t["records"][0]["summary"].split("-")[0])
    except Exception: w = 0
    form = t.get("form", "")[-5:]
    return w + sum(3 if c=="W" else 1 if c=="D" else 0 for c in form)

def make_market(hn, an, hw, aw):
    fav = hn if hw >= aw else an
    gap = abs(hw-aw)
    n = int(hashlib.md5((hn+an).encode()).hexdigest(), 16)
    if gap >= 6:
        options = [(f"{fav} Win",1.70,76),(f"{fav} Draw No Bet",1.45,82),
                   (f"{fav} Over 1.5 Team Goals",1.95,70),("Over 2.5 Goals",1.90,71),
                   (f"{fav} Win Either Half",1.55,78)]
    elif gap >= 1:
        options = [(f"{fav} Draw No Bet",1.60,78),("Over 2.5 Goals",1.95,70),
                   ("Both Teams To Score",1.80,72),("Under 2.5 Goals",1.75,73),
                   (f"{fav} Over 0.5 Goals",1.35,84)]
    else:
        options = [("Both Teams To Score",1.85,71),("Over 2.5 Goals",2.00,69),
                   ("Under 2.5 Goals",1.80,72),("Draw",3.20,62),
                   (f"{hn} Draw No Bet",1.85,70)]
    return options[n % len(options)]

now, picks, live = datetime.now(TZ), [], []

for offset in range(5):
    day = now + timedelta(days=offset)
    date, espn_date = day.strftime("%Y-%m-%d"), day.strftime("%Y%m%d")
    # Normal leagues all 5 days, early leagues only Today + Tomorrow
    leagues = dict(LEAGUES)
    if offset < 2:
        leagues.update(EARLY_LEAGUES)
    for code, league in leagues.items():
        try:
            data = get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{code}/scoreboard?dates={espn_date}&limit=100")
        except Exception as e:
            print("Skip", code, e); continue
        for event in data.get("events", []):
            try:
                comp = event["competitions"][0]
                state = comp["status"]["type"]["state"]
                home = next(t for t in comp["competitors"] if t["homeAway"]=="home")
                away = next(t for t in comp["competitors"] if t["homeAway"]=="away")
                hn, an = home["team"]["displayName"], away["team"]["displayName"]
                hw, aw = strength(home), strength(away)
                kickoff = datetime.fromisoformat(event["date"].replace("Z","+00:00")).astimezone(TZ)
                base = {"match": f"{hn} vs {an}", "league": league, "date": date,
                    "time": kickoff.strftime("%H:%M"),
                    "homeLogo": home["team"].get("logo",""),
                    "awayLogo": away["team"].get("logo",""),
                    "_fav": hn if hw>=aw else an, "_gap": abs(hw-aw),
                    "_early_only": code in EARLY_LEAGUES}
                if state == "in":
                    detail = comp["status"]["type"].get("shortDetail","LIVE")
                    live.append({**base,
                        "market": f'LIVE {home.get("score","0")}-{away.get("score","0")} • {detail}',
                        "score": 100, "odds": 1.00})
                    continue
                if state != "pre" or kickoff < now: continue
                market, odds, score = make_market(hn, an, hw, aw)
                picks.append({**base, "market": market, "score": score, "odds": odds})
            except Exception as e:
                print("Bad event", e)

seen, clean = set(), []
for p in sorted(picks, key=lambda x: -x["score"]):
    k = (p["date"], p["match"])
    if k not in seen:
        seen.add(k); clean.append(p)

def market_type(p):
    m = p["market"]
    for key in ["Draw No Bet","Over 1.5 Team","Over 0.5","Over 2.5","Under 2.5",
                "Both Teams","Win Either Half","Win","Draw"]:
        if key in m: return key
    return m

def public(p):
    return {k:v for k,v in p.items() if not k.startswith("_")}

def make_single(day_picks):
    if not day_picks: return []
    p = dict(max(day_picks, key=lambda x: (x["_gap"], x["score"])))
    p["market"] = f'{p["_fav"]} Over 1.5 Team Goals'
    p["odds"], p["score"] = 2.00, 72
    return [public(p)]

def make_ticket(day_picks, target, maximum, max_games, start):
    best = None
    for shift in range(len(day_picks)):
        s = (start+shift) % len(day_picks)
        ordered = day_picks[s:] + day_picks[:s]
        chosen, total, types = [], 1.0, {}
        for p in ordered:
            if total >= target or len(chosen) >= max_games: break
            if total * p["odds"] > maximum: continue
            if types.get(market_type(p),0) >= 2: continue
            chosen.append(p); total *= p["odds"]
            types[market_type(p)] = types.get(market_type(p),0)+1
        if target <= total <= maximum:
            return [public(p) for p in chosen]
        if total > 1 and (best is None or total > best[0]):
            best = (total, chosen)
    return [public(p) for p in best[1]] if best else []

def make_early5(day_picks):
    pool = []
    for limit in ("13:00","14:00","15:00"):
        pool = sorted([p for p in day_picks if p["time"] <= limit],
                      key=lambda x: (x["time"], -x["score"]))[:25]
        if len(pool) >= 3: break
    if len(pool) < 3:
        pool = sorted(day_picks, key=lambda x: x["time"])[:25]
    best = None
    for combo in combinations(pool, 3):
        total = combo[0]["odds"] * combo[1]["odds"] * combo[2]["odds"]
        if 5 <= total <= 6.25 and len(set(market_type(p) for p in combo)) >= 2:
            return [public(p) for p in sorted(combo, key=lambda x: x["time"])]
        if best is None or abs(total-5.5) < abs(best[0]-5.5):
            best = (total, combo)
    return [public(p) for p in best[1]] if best else []

def make_akatambula(all_picks):
    dates = sorted(set(p["date"] for p in all_picks))[:5]
    by_day = {d: sorted([p for p in all_picks if p["date"]==d],
                        key=lambda x: -x["score"])[:12] for d in dates}
    best = None
    for shift in range(10):
        chosen, total, types = [], 1.0, {}
        for d in dates:
            pool = by_day[d][shift:] + by_day[d][:shift]
            taken = 0
            for p in pool:
                if taken >= 2 or total >= 100: break
                if total * p["odds"] > 125: continue
                if types.get(market_type(p),0) >= 3: continue
                chosen.append(p); total *= p["odds"]; taken += 1
                types[market_type(p)] = types.get(market_type(p),0)+1
        if 100 <= total <= 125:
            return [public(p) for p in sorted(chosen, key=lambda x: (x["date"], x["time"]))]
        if best is None or total > best[0]:
            best = (total, chosen)
    return [public(p) for p in sorted(best[1], key=lambda x: (x["date"], x["time"]))] if best else []

normal = [p for p in clean if not p["_early_only"]]
akatambula = make_akatambula(normal)
tickets = {}
normal_dates = sorted(set(p["date"] for p in normal))[:2]
for date in normal_dates:
    day_picks = [p for p in normal if p["date"] == date]
    early_picks = [p for p in clean if p["date"] == date]
    tickets[date] = {
        "single": make_single(day_picks),
        "early5": make_early5(early_picks),
        "akatambula": akatambula,
        "live": [public(p) for p in live if p["date"] == date]
    }
    for i, (cat_id, target, maximum, max_games) in enumerate(CATS):
        tickets[date][cat_id] = make_ticket(day_picks, target, maximum, max_games, i*3)
    for cat_id, t in tickets[date].items():
        total = 1.0
        for p in t: total *= p["odds"]
        print(date, cat_id, len(t), "games", round(total,2))

with open("picks.json","w") as f:
    json.dump({"picks":[public(p) for p in clean], "tickets":tickets,
               "live":[public(p) for p in live],
               "updated":now.isoformat()}, f, indent=2)
print(f"Saved {len(clean)} picks, {len(live)} live")
