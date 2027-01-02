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
CATS = [("single",2,2.5),("odd2",2,2.5),("sure3",3,3.75),("odd4",4,5),
        ("odd5",5,6.25),("odd10",10,12.5),("odd20",20,25),("akatambula",50,62.5)]

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

def strength(t):
    try: w = int(t["records"][0]["summary"].split("-")[0])
    except Exception: w = 0
    form = t.get("form", "")[-5:]
    pts = sum(3 if c == "W" else 1 if c == "D" else 0 for c in form)
    return w + pts

def make_market(hn, an, hw, aw):
    fav = hn if hw >= aw else an
    gap = abs(hw-aw)
    n = int(hashlib.md5((hn+an).encode()).hexdigest(), 16)
    if gap >= 6:
        options = [(f"{fav} Draw No Bet",1.45,82),(f"{fav} Over 0.5 Goals",1.25,86),
                   (f"{fav} or Draw",1.22,88),("Over 1.5 Goals",1.35,80),
                   (f"{fav} Win Either Half",1.55,78)]
    elif gap >= 1:
        options = [(f"{fav} or Draw",1.35,84),("Over 1.5 Goals",1.32,82),
                   ("Under 3.5 Goals",1.28,83),(f"{fav} Over 0.5 Goals",1.30,84),
                   ("Both Teams To Score: No",1.65,74)]
    else:
        options = [("Over 1.5 Goals",1.35,80),("Under 3.5 Goals",1.30,82),
                   ("Both Teams To Score",1.75,72),(f"{hn} or Draw",1.40,79),
                   (f"{an} or Draw",1.45,78)]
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
                market, odds, score = make_market(hn, an, strength(home), strength(away))
                kickoff = datetime.fromisoformat(event["date"].replace("Z","+00:00")).astimezone(TZ)
                if kickoff < now: continue
                picks.append({
                    "match": f"{hn} vs {an}", "league": league, "date": date,
                    "time": kickoff.strftime("%H:%M"),
                    "homeLogo": home["team"].get("logo",""),
                    "awayLogo": away["team"].get("logo",""),
                    "market": market, "score": score, "odds": odds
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
    for key in ["Draw No Bet","Over 0.5","or Draw","Over 1.5","Under 3.5",
                "Both Teams","Win Either Half"]:
        if key in m: return key
    return m

def make_ticket(day_picks, target, maximum, start):
    best = []
    for shift in range(len(day_picks)):
        ordered = day_picks[(start+shift)%len(day_picks):] + day_picks[:(start+shift)%len(day_picks)]
        chosen, total, types = [], 1.0, {}
        for p in ordered:
            if total >= target: break
            if total * p["odds"] > maximum: continue
            if types.get(market_type(p),0) >= 2: continue
            chosen.append(p); total *= p["odds"]
            types[market_type(p)] = types.get(market_type(p),0)+1
        if target <= total <= maximum:
            return chosen
        if total > 1 and (not best or total > best[0]):
            best = (total, chosen)
    return best[1] if best else []

tickets = {}
for date in sorted(set(p["date"] for p in clean)):
    day_picks = [p for p in clean if p["date"] == date]
    tickets[date] = {}
    for i, (cat_id, target, maximum) in enumerate(CATS):
        t = make_ticket(day_picks, target, maximum, i*3)
        tickets[date][cat_id] = t
        total = 1.0
        for p in t: total *= p["odds"]
        print(date, cat_id, len(t), round(total,2))

with open("picks.json","w") as f:
    json.dump({"picks": clean, "tickets": tickets, "updated": now.isoformat()}, f, indent=2)

print(f"Saved {len(clean)} picks")
