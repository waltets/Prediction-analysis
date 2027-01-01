import json, math, urllib.request, re
from datetime import datetime, timedelta, timezone
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed

FORCE=[("uga.1","Uganda Premier League"),("uga.2","Uganda Big League"),("ken.1","Kenya Premier League"),("tan.1","Tanzania Premier League"),("rwa.1","Rwanda Premier League"),("sui.1","Swiss Super League"),("isr.1","Israel Premier League")]

def get(url):
    req=urllib.request.Request(url,headers={"User-Agent":"curl/8.0"})
    with urllib.request.urlopen(req,timeout=20) as r:
        return json.load(r)

def discover():
    leagues=dict(FORCE)
    try:
        data=get("https://sports.core.api.espn.com/v2/sports/soccer/leagues?limit=1000")
        for item in data.get("items",[]):
            ref=item.get("$ref","")
            m=re.search(r"/leagues/([^/?]+)",ref)
            if m:leagues.setdefault(m.group(1),m.group(1))
    except Exception as e:print("discover failed",e)
    print("leagues discovered",len(leagues))
    return list(leagues.items())

def board(code,start,end):
    url=f"https://site.api.espn.com/apis/site/v2/sports/soccer/{code}/scoreboard?dates={start:%Y%m%d}-{end:%Y%m%d}&limit=500"
    try:
        d=get(url)
        name=d.get("leagues",[{}])[0].get("name",code)
        return name,d.get("events",[])
    except Exception:
        return code,[]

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
        o=c.get("odds",[{}])[0];m=o.get("moneyline",{})
        for k in ["home","draw","away"]:
            v=m.get(k,{}).get("close",{}).get("odds")
            if v:out[k]=american(v)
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

def scan(item):
    code,fallback=item;out=[]
    league,future=board(code,now,now+timedelta(days=6))
    if league==code:league=fallback
    future=[e for e in future if not e["competitions"][0]["status"]["type"]["completed"]]
    if not future:return out
    _,past=board(code,now-timedelta(days=60),now)
    stats=defaultdict(lambda:{"gf":0,"ga":0,"n":0,"pts":0})
    for e in past:
        try:
            c,h,a=teams(e)
            if not c["status"]["type"]["completed"]:continue
            hs,as_=int(h["score"]),int(a["score"])
            for team,gf,ga in [(h,hs,as_),(a,as_,hs)]:
                s=stats[team["team"]["displayName"]]
                s["gf"]+=gf;s["ga"]+=ga;s["n"]+=1
                s["pts"]+=3 if gf>ga else 1 if gf==ga else 0
        except:continue
    for e in future:
        try:
            c,h,a=teams(e)
            hn,an=h["team"]["displayName"],a["team"]["displayName"]
            hs,ans=stats[hn],stats[an]
            if hs["n"]<3 or ans["n"]<3:continue
            lh=max(.25,min(3.2,((hs["gf"]/hs["n"])+(ans["ga"]/ans["n"]))/2*1.12))
            la=max(.2,min(3.0,((ans["gf"]/ans["n"])+(hs["ga"]/hs["n"]))/2*.92))
            p=probs(lh,la);candidates=[]
            for market,pr in p.items():
                if "+" in market and pr>=.64:candidates.append((pr+.03,market,pr))
                if "+" not in market and pr>=.72:candidates.append((pr,market,pr))
            if not candidates:continue
            candidates.sort(reverse=True);_,market,pr=candidates[0]
            out.append({"match":f"{hn} vs {an}","league":league,"league_code":code,"time":e["date"],"pick":market,"market":market,"confidence":round(pr*100),"odds":round(1/pr,2),"real_odds":real_odds(c),"reason":f"Expected goals {lh:.2f}-{la:.2f}"})
        except:continue
    return out

picks=[]
with ThreadPoolExecutor(max_workers=12) as ex:
    for f in as_completed([ex.submit(scan,x) for x in discover()]):
        try:picks+=f.result()
        except Exception as e:print(e)

# remove duplicates
seen=set();unique=[]
for p in picks:
    k=(p["match"],p["time"])
    if k not in seen:seen.add(k);unique.append(p)
picks=sorted(unique,key=lambda x:(x["time"],-x["confidence"]))[:500]
with open("picks.json","w") as f:json.dump({"updated":now.isoformat(),"picks":picks},f,indent=2)
print("picks",len(picks))
