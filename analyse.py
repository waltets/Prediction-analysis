import json, urllib.request, math
from datetime import datetime, timedelta, timezone

LEAGUES = {
 "eng.1":"Premier League","eng.2":"Championship","esp.1":"La Liga","esp.2":"La Liga 2",
 "ger.1":"Bundesliga","ger.2":"2. Bundesliga","ita.1":"Serie A","ita.2":"Serie B",
 "fra.1":"Ligue 1","fra.2":"Ligue 2","ned.1":"Eredivisie","por.1":"Primeira Liga",
 "bel.1":"Belgian Pro League","sco.1":"Scottish Premiership","tur.1":"Super Lig",
 "aut.1":"Austrian Bundesliga","sui.1":"Swiss Super League","den.1":"Danish Superliga",
 "nor.1":"Eliteserien","swe.1":"Allsvenskan","fin.1":"Veikkausliiga","pol.1":"Ekstraklasa",
