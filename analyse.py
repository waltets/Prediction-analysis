import json,urllib.request,math
from datetime import datetime,timedelta,timezone
L="eng.1:Premier League,eng.2:Championship,eng.3:League One,eng.4:League Two,esp.1:La Liga,esp.2:La Liga 2,ger.1:Bundesliga,ger.2:2 Bundesliga,ita.1:Serie A,ita.2:Serie B,fra.1:Ligue 1,fra.2:Ligue 2,ned.1:Eredivisie,ned.2:Eerste Divisie,por.1:Primeira Liga,por.2:Liga Portugal 2,bel.1:Belgian Pro,bel.2:Belgian Challenger,sco.1:Scottish Prem,sco.2:Scottish Champ,tur.1:Super Lig,tur.2:Turkish 1 Lig,aut.1:Austria Bundesliga,sui.1:Swiss Super,den.1:Danish Superliga,den.2:Danish 1st,nor.1:Eliteserien,nor.2:Norwegian 1st,swe.1:Allsvenskan,swe.2:Superettan,fin.1:Veikkausliiga,pol.1:Ekstraklasa,pol.2:Polish I Liga,cze.1:Czech Liga,gre.1:Greek Super,cro.1:Croatian HNL,ukr.1:Ukrainian Prem,rou.1:Romania Liga I,hun.1:Hungary NB I,svk.1:Slovakia Liga,svn.1:Slovenia Liga,srb.1:Serbia Super,bul.1:Bulgaria First,isr.1:Israel Premier,cyp.1:Cyprus First,irl.1:Ireland Premier,wal.1:Welsh Premier,isl.1:Iceland Liga,est.1:Estonia Liga,lva.1:Latvia Liga,ltu.1:Lithuania Liga,kaz.1:Kazakhstan Prem,usa.1:MLS,mex.1:Liga MX,bra.1:Brasileirao,arg.1:Argentina Prem,col.1:Colombia Prem,chi.1:Chile Prem,per.1:Peru Liga 1,ury.1:Uruguay Prem,ecu.1:Ecuador Serie A,par.1:Paraguay Prem,bol.1:Bolivia Prem,ven.1:Venezuela Prem,crc.1:Costa Rica Prem,hon.1:Honduras Liga,gua.1:Guatemala Liga,pan.1:Panama LPF,jpn.1:J1 League,kor.1:K League 1,aus.1:A-League,chn.1:Chinese Super,sau.1:Saudi Pro,ind.1:Indian Super,tha.1:Thai League,idn.1:Indonesia Liga,mys.1:Malaysia Super,sgp.1:Singapore Prem,nzl.1:NZ National,rsa.1:South Africa PSL,egy.1:Egypt Premier,mar.1:Morocco Botola,nga.1:Nigeria NPFL,gha.1:Ghana Premier,ken.1:Kenya Premier,uga.1:Uganda Premier,zam.1:Zambia Super,zim.1:Zimbabwe Prem,ang.1:Angola Girabola,tun.1:Tunisia Ligue 1,alg.1:Algeria Ligue 1,uefa.champions:Champions League,uefa.europa:Europa League,uefa.europa.conf:Conference League"
LEAGUES=dict(x.split(":",1) for x in L.split(","))
B="https://site.api.espn.com/apis"
def get(u):
 try:
  r=urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"})
  return json.load(urllib.request.urlopen(r,timeout=20))
 except Exception:return {}
def table(code):
 d=get(f"{B}/v2/sports/soccer/{code}/standings");t={}
 def walk(x):
  if isinstance(x,dict):
   if isinstance(x.get("standings"),dict):
    for e in x["standings"].get("entries",[]):
     s={i.get("name"):i.get("value",0) for i in e.get("stats",[])}
     g=s.get("gamesPlayed",0) or 0
     if g>=3:t[str(e["team"]["id"])]=(s.get("points",0)/g,s.get("pointsFor",0)/g,s.get("pointsAgainst",0)/g,s.get("rank",99))
   for v in x.values():walk(v)
  elif isinstance(x,list):
   for v in x:walk(v)
 walk(d);return t
def over(lam,line):
 return 1-sum(math.exp(-lam)*lam**i/math.factorial(i) for i in range(int(line)+1))
picks=[];today=datetime.now(timezone.utc)
for day in range(3):
 date=(today+timedelta(days=day)).strftime("%Y%m%d")
 for code,league in LEAGUES.items():
  evs=get(f"{B}/site/v2/sports/soccer/{code}/scoreboard?dates={date}&limit=100").get("events",[])
  if not evs:continue
  tab=table(code)
  for ev in evs:
   try:
    c=ev["competitions"][0]
    if c["status"]["type"]["state"]!="pre":continue
    home=[x for x in c["competitors"] if x["homeAway"]=="home"][0]
    away=[x for x in c["competitors"] if x["homeAway"]=="away"][0]
    d=(1.3,1.3,1.3,10);h=tab.get(str(home["team"]["id"]),d);a=tab.get(str(away["team"]["id"]),d)
    hn,an=home["team"]["displayName"],away["team"]["displayName"]
    xg=max(.3,(h[1]+a[2])/2*1.12)+max(.2,(a[1]+h[2])/2*.92)
    diff=h[0]-a[0]+.25
    opts=[(over(xg,1.5),"Over 1.5 Goals",f"Expected goals {xg:.1f}")]
    if xg<2.1:opts.append((1-over(xg,2.5),"Under 3.5 Goals",f"Expected goals {xg:.1f}"))
    if diff>.55:
     opts.append((min(.88,.58+diff*.16),hn+" Win",f"{h[0]:.1f} pts/game vs {a[0]:.1f}"))
     opts.append((min(.93,.72+diff*.13),hn+" or Draw (1X)",f"Rank {int(h[3])} vs {int(a[3])}"))
    if diff<-.55:
     opts.append((min(.88,.58-diff*.16),an+" Win",f"{a[0]:.1f} pts/game vs {h[0]:.1f}"))
     opts.append((min(.93,.72-diff*.13),an+" or Draw (X2)",f"Rank {int(a[3])} vs {int(h[3])}"))
    p,pick,why=max(opts)
    picks.append({"league":league,"match":hn+" vs "+an,"time":ev.get("date",""),"pick":pick,"confidence":round(p*100),"reason":why})
   except Exception:continue
picks.sort(key=lambda x:-x["confidence"])
final=[];seen=set()
for p in picks:
 if p["match"] not in seen:
  seen.add(p["match"]);final.append(p)
 if len(final)>=15:break
json.dump({"updated":today.isoformat(),"picks":final},open("picks.json","w"),indent=2)
print("Saved",len(final),"safe picks")
