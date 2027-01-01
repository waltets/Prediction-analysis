import json, urllib.request, math
from datetime import datetime, timedelta, timezone

LEAGUES = {
 "eng.1":"Premier League","eng.2":"Championship","esp.1":"La Liga","esp.2":"La Liga 2",
 "ger.1":"Bundesliga","ger.2":"2. Bundesliga","ita.1":"Serie A","ita.2":"Serie B",
 "fra.1":"Ligue 1","fra.2":"Ligue 2","ned.1":"Eredivisie","por.1":"Primeira Liga",
 "bel.1":"Belgian Pro League","sco.1":"Scottish Premiership","tur.1":"Super Lig",
 "aut.1":"Austrian Bundesliga","sui.1":"Swiss Super League","den.1":"Danish Superliga",
 "nor.1":"Eliteserien","swe.1":"Allsvenskan","fin.1":"Veikkausliiga","pol.1":"Ekstraklasa",
 "cze.1":"Czech Liga","gre.1":"Greek Super League","cro.1":"Croatian HNL","ukr.1":"Ukrainian Premier",
 "usa.1":"MLS","mex.1":"Liga MX","bra.1":"Brasileirao","arg.1":"Argentina Primera",
 "col.1":"Colombia Primera","chi.1":"Chile Primera","per.1":"Peru Liga 1","ury.1":"Uruguay Primera",
 "jpn.1":"J1 League","kor.1":"K League 1","aus.1":"A-League","chn.1":"Chinese Super League",
 "sau.1":"Saudi Pro League","rsa.1":"South Africa PSL","egy.1":"Egypt Premier","mar.1":"Morocco Botola",
 "uefa.champions":"Champions League","uefa.europa":"Europa League","uefa.europa.conf":"Conference League",
 "eng.3":"League One","eng.4":"League Two","ned.2":"Eerste Divisie","por.2":"Liga Portugal 2",
 "bel.2":"Belgian Challenger","sco.2":"Scottish Championship","tur.2":"Turkish 1. Lig",
 "den.2":"Danish 1st Division","nor.2":"Norwegian 1st Division","swe.2":"Superettan",
 "pol.2":"Polish I Liga","rou.1":"Romania Liga I","hun.1":"Hungary NB I","svk.1":"Slovakia Liga",
 "svn.1":"Slovenia PrvaLiga","srb.1":"Serbia SuperLiga","bul.1":"Bulgaria First League",
 "isr.1":"Israel Premier","cyp.1":"Cyprus First Division","irl.1":"Ireland Premier",
 "wal.1":"Welsh Premier","isl.1":"Iceland Besta deild","est.1":"Estonia Meistriliiga",
 "lva.1":"Latvia Virsliga","ltu.1":"Lithuania A Lyga","kaz.1":"Kazakhstan Premier",
 "ind.1":"Indian Super League","tha.1":"Thai League 1","idn.1":"Indonesia Liga 1",
 "mys.1":"Malaysia Super League","sgp.1":"Singapore Premier","nzl.1":"New Zealand National",
 "ecu.1":"Ecuador Serie A","par.1":"Paraguay Primera","bol.1":"Bolivia Primera","ven.1":"Venezuela Primera",
 "crc.1":"Costa Rica Primera","hon.1":"Honduras Liga","gua.1":"Guatemala Liga","pan.1":"Panama LPF",
 "nga.1":"Nigeria NPFL","gha.1":"Ghana Premier","ken.1":"Kenya Premier","uga.1":"Uganda Premier",
 "zam.1":"Zambia Super League","zim.1":"Zimbabwe Premier","ang.1":"Angola Girabola",
 "tun.1":"Tunisia Ligue 1","alg.1":"Algeria Ligue 1"
}
BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer"

def get(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0"})
        return json.load(urllib.request.urlopen(req, timeout=20))
    except Exception:
        return {}

def standings(code):
    data = get(f"{BASE}/{code}/standings")
    teams = {}
    def walk(x):
        if isinstance(x, dict):
            if "standings" in x and isinstance(x["standings"], dict):
                for e in x["standings"].get("entries", []):
                    stats = {s.get("name"): s.get("value", 0) for s in e.get("stats", [])}
                    gp = stats.get("gamesPlayed", 0) or 0
                    if gp >= 3:
                        teams[str(e["team"]["id"])] = {
                            "ppg": stats.get("points",0)/gp,
                            "gf": stats.get("pointsFor",0)/gp,
                            "ga": stats.get("pointsAgainst",0)/gp,
                            "rank": stats.get("rank", 99)
                        }
            for v in x.values(): walk(v)
        elif isinstance(x, list):
            for v in x: walk(v)
    walk(data)
    return teams

def poisson_over(lam, line):
    # P(goals > line) for line 1.5 or 2.5
    k = int(line)
    cdf = sum(math.exp(-lam) * lam**i / math.factorial(i) for i in range(k+1))
    return 1 - cdf

picks = []
today = datetime.now(timezone.utc)
for day in range(2):
    date = (today + timedelta(days=day)).strftime("%Y%m%d")
    for code, league in LEAGUES.items():
        data = get(f"{BASE}/{code}/scoreboard?dates={date}&limit=100")
        events = data.get("events", [])
        if not events: continue
        table = standings(code)
        if not table: continue
        for ev in events:
            try:
                comp = ev["competitions"][0]
                if comp["status"]["type"]["state"] != "pre": continue
                home = next(c for c in comp["competitors"] if c["homeAway"]=="home")
                away = next(c for c in comp["competitors"] if c["homeAway"]=="away")
                h = table.get(str(home["team"]["id"])); a = table.get(str(away["team"]["id"]))
                if not h or not a: continue
                hn, an = home["team"]["displayName"], away["team"]["displayName"]
                xg_h = max(0.3, (h["gf"] + a["ga"]) / 2 * 1.12)
                xg_a = max(0.2, (a["gf"] + h["ga"]) / 2 * 0.92)
                total_xg = xg_h + xg_a
                diff = (h["ppg"] - a["ppg"]) + 0.25
                options = []
                over15 = poisson_over(total_xg, 1.5)
                options.append((over15, "Over 1.5 Goals", f"Expected goals {total_xg:.1f}"))
                if total_xg < 2.1:
                    options.append((1-poisson_over(total_xg,2.5), "Under 3.5 Goals", f"Expected goals {total_xg:.1f}"))
                if diff > 0.55:
                    options.append((min(0.88, 0.58 + diff*0.16), f"{hn} Win", f"Home {h['ppg']:.1f} pts/game vs {a['ppg']:.1f}"))
                    options.append((min(0.93, 0.72 + diff*0.13), f"{hn} or Draw (1X)", f"Home rank {int(h['rank'])} vs {int(a['rank'])}"))
                if diff < -0.55:
                    options.append((min(0.88, 0.58 - diff*0.16), f"{an} Win", f"Away {a['ppg']:.1f} pts/game vs {h['ppg']:.1f}"))
                    options.append((min(0.93, 0.72 - diff*0.13), f"{an} or Draw (X2)", f"Away rank {int(a['rank'])} vs {int(h['rank'])}"))
                prob, pick, reason = max(options)
                picks.append({
                    "league": league, "match": f"{hn} vs {an}",
                    "time": ev.get("date",""), "pick": pick,
                    "confidence": round(prob*100), "reason": reason
                })
            except Exception:
                continue

picks.sort(key=lambda x: x["confidence"], reverse=True)
seen, final = set(), []
for p in picks:
    if p["match"] in seen: continue
    seen.add(p["match"]); final.append(p)
    if len(final) >= 15: break

with open("picks.json","w") as f:
    json.dump({"updated": today.isoformat(), "picks": final}, f, indent=2)
print(f"Saved {len(final)} safe picks")