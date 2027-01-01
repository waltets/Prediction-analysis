import json, math, urllib.request, re
from datetime import datetime, timedelta, timezone
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed

FORCE=[("uga.1","Uganda Premier League"),("uga.2","Uganda Big League"),("ken.1","Kenya Premier League"),("tan.1","Tanzania Premier League"),("rwa.1","Rwanda Premier League"),("sui.1","Swiss Super League"),("isr.1","Israel Premier League")]

def get(url):
    req=urllib.request.Request(url,headers={"User-Agent":"curl/8.0"})
    with urllib.request.urlopen(req,timeout=20) as r:return json.load(r)

def discover():
    leagues=dict(FORCE)
    try:
        data=get("https://sports.core.api.espn.com/v2/sports/soccer/leagues?limit=1000")
        for item in data.get("items",[]):
            m=re.search(r"/leagues/([^/?]+)",item.get("$ref",""))
            if m:leagues.setdefault(m.group(1),m.group(1))
    except Exception as e:print("discover failed",e)
    print("leagues discovered",len(leagues));return list(leagues.items())

def board(code,start,end):
    url=f"https://site.api.espn.com/apis/site/v2/sports/soccer/{code}/scoreboard?dates={start:%Y%m%d}-{end:%Y%m%d}&limit=500"
    try:
        d=get(url);return d.get("leagues",[{}])[0].get("name",code),d.get("events",[])
    except:return code,[]

def teams(e):
    c=e["competitions"][0]
    h=[x for x in c["competitors"] if x["homeAway"]=="home"][0]
    a=[x for x in c["competitors"] if x["homeAway"]=="away"][0]
    return c,h,a

def pois(k,l):return math.exp(-l)*l**k/math.factorial(k)

def probs(lh,la):
    p=defaultdict(float)
    for h in range(10):
        for a in range(10):
            pr=pois(h,lh)*pois(a,la);t=h+a
            if h>a:p["1 Win"]+=pr
            if a>h:p["2 Win"]+=pr
            if h==a:p["Draw"]+=pr
            if h>=a:p["1X"]+=pr
            if a>=h:p["X2"]+=pr
            if h!=a:p["12"]+=pr
            if t>0:p["Over 0.5"]+=pr
            if t>1:p["Over 1.5"]+=pr
            if t>2:p["Over 2.5"]+=pr
            if t>3:p["Over 3.5"]+=pr
            if t<3:p["Under 2.5"]+=pr
            if t<4:p["Under 3.5"]+=pr
            if t<5:p["Under 4.5"]+=pr
            if h>0 and a>0:p["BTTS"]+=pr
            else:p["BTTS No"]+=pr
            if h>0:p["Home Over 0.5"]+=pr
            if a>0:p["Away Over 0.5"]+=pr
            if h>1:p["Home Over 1.5"]+=pr
            if a>1:p["Away Over 1.5"]+=pr
            if h<2:p["Home Under 1.5"]+=pr
            if a<2:p["Away Under 1.5"]+=pr
            if h-a>=2:p["Home -1.5"]+=pr
            if a-h>=2:p["Away -1.5"]+=pr
            if a-h<2:p["Home +1.5"]+=pr
            if h-a<2:p["Away +1.5"]+=pr
            if h>a and t>1:p["1 Win + Over 1.5"]+=pr
            if a>h and t>1:p["2 Win + Over 1.5"]+=pr
            if h>a and a>0:p["1 Win + BTTS"]+=pr
            if a>h and h>0:p["2 Win + BTTS"]+=pr
            if h>a and t>2:p["1 Win + Over 2.5"]+=pr
            if a>h and t>2:p["2 Win + Over 2.5"]+=pr
            if h>=a and t>1:p["1X + Over 1.5"]+=pr
            if a>=h and t>1:p["X2 + Over 1.5"]+=pr
            if h>=a and h>0 and a>0:p["1X + BTTS"]+=pr
            if a>=h and h>0 and a>0:p["X2 + BTTS"]+=
