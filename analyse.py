import json, math, urllib.request
from datetime import datetime, timedelta, timezone
from collections import defaultdict

LEAGUES=[("eng.1","Premier League"),("esp.1","La Liga"),("ger.1","Bundesliga"),("ita.1","Serie A"),("fra.1","Ligue 1"),("ned.1","Eredivisie"),("por.1","Primeira Liga"),("uefa.champions","Champions League"),("uefa.europa","Europa League"),("usa.1","MLS"),("bra.1","Brasileirao"),("sau.1","Saudi Pro League"),("uga.1","Uganda Premier"),("rsa.1","South Africa PSL"),("egy.1","Egypt Premier"),("mar.1","Morocco Botola"),("aus.1","A-League"),("tur.1","Super Lig"),("bel.1","Belgium Pro"),("sco.1","Scotland Premiership")]

def get(url):
    req=urllib.request.Request(url,headers={"User-Agent":"python-requests/2.31.0"})
    with urllib.request.urlopen(req,timeout=25) as r:
        return json.load(r)

def board(code,start,end):
    url=f"https://site.api.espn.com/apis/site/v2/sports/soccer/{code}/scoreboard?dates={start:%Y%m%d}-{end:%Y%m%d}&limit=500"
    try:return get(url).get("events",[])
    except Exception as e:
        print(code,e);return []

def teams(e):
    c=e["competitions"][0]
    h=[x for x in c["competitors"] if x["homeAway"]=="home"][0]
    a=[x for x in c["competitors"] if x["homeAway"]=="away"][0]
    return c,h,a

def american(x):
    try:x=float(str(x).replace("+",""))
    except:return None
    return round(1+(x/100 if x>0 else 100/abs(x)),2)

def real_odds(c):
    out={}
    try:
        o=c.get("odds",[{}])[0]
        m=o.get("moneyline",{})
        for k in ["home","draw","away"]:
            v=m.get(k,{}).get("close",{}).get("odds")
            if v:out[k]=american(v)
        t=o.get("total",{})
        if t:out["total_line"]=t.get("over",{}).get("close",{}).get("line")
    except:pass
    return out

def pois(k,l):return math.exp(-l)*l**k/math.factorial(k)

def probs(lh,la):
    p=defaultdict(float)
    for h in range(9):
        for a in range(9):
            pr=pois(h,lh)*pois(a,la);t=h+a
            if h>a:p["1 Win"]+=pr
            if a>h:p["2 Win"]+=pr
            if h>=a:p["1X"]+=pr
            if a>=h:p["X2"]+=pr
            if t>1:p["Over 1.5"]+=pr
            if t>2:p["Over 2.5"]+=pr
            if t<5:p["Under 4.5"]+=pr
            if t<4:p["Under 3.5"]+=pr
            if h>0 and a>0:p["BTTS"]+=pr
            if h>1:p["Home Over 1.5"]+=pr
            if a>1:p["Away Over 1.5"]+=pr
            if h>0:p["Home Over 0.5"]+=pr
            if a>0:p["Away Over 0.5"]+=pr
            # combos calculated together, not multiplied blindly
            if h>a and t>2 and a>0:p["1 Win + Over 2.5 + BTTS"]+=pr
            if a>h and t>2 and h>0:p["2 Win + Over 2.5 + BTTS"]+=pr
            if h>a and a>0:p["1 Win + BTTS"]+=pr
            if a>h and h>0:p["2 Win + BTTS"]+=pr
            if h>=a and t>1:p["1X + Over 1.5"]+=pr
            if a>=h and t>1:p["X2 + Over 1.5"]+=pr
            if h>=a and h>0 and a>0:p["1X + BTTS"]+=pr
            if a>=h and h>0 and a>0:p["X2 + BTTS"]+=pr
            if t>2 and h>0 and a>0:p["Over 2.5 + BTTS"]+=pr
            if h>a and t>1:p["1 Win + Over 1.5"]+=pr
            if a>h and t>1:p["2 Win + Over 1.5"]+=pr
            if h>=a and t<5:p["1X + Under 4.5"]+=pr
            if a>=h and t<5:p["X2 + Under 4.5"]+=pr
    return p

now=datetime.now(timezone.utc)
picks=[]

for code,league in LEAGUES:
    past=board(code,now-timedelta(days=45),now)
    future=board(code,now,now+timedelta(days=6))
    stats=defaultdict(lambda:{"gf":0,"ga":0,"n":0,"pts":0,"btts":0,"over25":0})
    for e in past:
        try:
            c,h,a=teams(e)
            if not c["status"]["type"]["completed"]:continue
            hs,as_=int(h["score"]),int(a["score"])
            for team,gf,ga in [(h,hs,as_),(a,as_,hs)]:
                s=stats[team["team"]["displayName"]]
                s["gf"]+=gf;s["ga"]+=ga;s["n"]+=1
                s["pts"]+=3 if gf>ga else 1 if gf==ga else 0
                s["btts"]+=1 if hs>0 and as_>0 else 0
                s["over25"]+=1 if hs+as_>2 else 0
        except:continue

    for e in future:
        try:
            c,h,a=teams(e)
            if c["status"]["type"]["completed"]:continue
            hn,an=h["team"]["displayName"],a["team"]["displayName"]
            hs,ans=stats[hn],stats[an]
            if hs["n"]<3 or ans["n"]<3:continue
            # expected goals from real recent scoring/conceding
            lh=max(.25,min(3.2,((hs["gf"]/hs["n"])+(ans["ga"]/ans["n"]))/2*1.12))
            la=max(.2,min(3.0,((ans["gf"]/ans["n"])+(hs["ga"]/hs["n"]))/2*.92))
            p=probs(lh,la)
            # choose safe researched market, prefer combos when probability is good
            candidates=[]
            for market,pr in p.items():
                if .55<=pr<=.92:
                    bonus=.04 if "+" in market else 0
                    candidates.append((pr+bonus,market,pr))
            if not candidates:continue
            candidates.sort(reverse=True)
            _,market,pr=candidates[0]
            ro=real_odds(c)
            model_odds=round(1/pr,2)
            picks.append({
                "match":f"{hn} vs {an}",
                "league":league,
                "time":e["date"],
                "pick":market,
                "market":market,
                "confidence":round(pr*100),
                "odds":model_odds,
                "real_odds":ro,
                "reason":f"Form goals: {hn} {hs['gf']}/{hs['n']} scored, {an} {ans['gf']}/{ans['n']} scored. Expected goals {lh:.2f}-{la:.2f}."
            })
        except Exception as ex:
            print("skip",ex)

picks=sorted(picks,key=lambda x:(x["time"],-x["confidence"]))[:120]
with open("picks.json","w") as f:
    json.dump({"updated":now.isoformat(),"picks":picks},f,indent=2)
print("picks",len(picks))
