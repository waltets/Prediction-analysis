import json, urllib.request, hashlib
from datetime import datetime, timedelta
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
# id, min total, max total, max games
CATS = [("odd2",2,2.5,2),("sure3",3,3.75,3),("odd4",4,5,3),("odd5",5,6.25,3),
        ("odd10",10,12.5,5),("odd20",20,25,6),("akatambula",50,62.5,8)]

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

now, picks = datetime.now(TZ), []

for offset in (0,1):
    day = now + timedelta(days=offset)
    date, espn_date = day.strftime("%Y-%m-%d"), day.strftime("%Y%m%d")
    for code, league in LEAGUES.items():
        try:
            data = get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{code}/scoreboard?dates={espn_date}&limit=100")
        except Exception as e:
            print("Skip", code, e); continue
        for event in data.get("events", []):
            try:
                comp = event["competitions"][0]
                if comp["status"]["type"]["state"] != "pre": continue
                home = next(t for t in comp["competitors"] if t["homeAway"]=="home")
                away = next(t for t in comp["competitors"] if t["homeAway"]=="away")
                hn, an = home["team"]["displayName"], away["team"]["displayName"]
                hw, aw = strength(home), strength(away)
                market, odds, score = make_market(hn, an, hw, aw)
                kickoff = datetime.fromisoformat(event["date"].replace("Z","+00:00")).astimezone(TZ)
                if kickoff < now: continue
                picks.append({
                    "match": f"{hn} vs {an}", "league": league, "date": date,
                    "time": kickoff.strftime("%H:%M"),
                    "homeLogo": home["team"].get("logo",""),
                    "awayLogo": away["team"].get("logo",""),
                    "market": market, "score": score, "odds": odds,
                    "_fav": hn if hw>=aw else an, "_gap": abs(hw-aw)
                })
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
    p["odds"] = 2.00
    p["score"] = 72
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

tickets = {}
for date in sorted(set(p["date"] for p in clean)):
    day_picks = [p for p in clean if p["date"] == date]
    tickets[date] = {"single": make_single(day_picks)}
    for i, (cat_id, target, maximum, max_games) in enumerate(CATS):
        tickets[date][cat_id] = make_ticket(day_picks, target, maximum, max_games, i*3)
    for cat_id, t in tickets[date].items():
        total = 1.0
        for p in t: total *= p["odds"]
        print(date, cat_id, len(t), "games", round(total,2))

with open("picks.json","w") as f:
    json.dump({"picks":[public(p) for p in clean], "tickets":tickets,
               "updated":now.isoformat()}, f, indent=2)

print(f"Saved {len(clean)} picks")
