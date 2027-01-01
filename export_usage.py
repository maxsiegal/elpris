"""One-off export of usage history for analysis. Output is encrypted to
analysis-cert.pem before it leaves the runner. Prints counts only."""
import json, os, subprocess, urllib.request, datetime as dt

UA = {"User-Agent": "kindle-elpris/1.0"}
def tib(q):
    r = urllib.request.Request("https://api.tibber.com/v1-beta/gql", json.dumps({"query": q}).encode(),
        {**UA, "Authorization": "Bearer " + os.environ["TIBBER_TOKEN"].strip(), "Content-Type": "application/json"})
    try:
        d = json.load(urllib.request.urlopen(r, timeout=60))
    except urllib.error.HTTPError as e:
        print("http", e.code); return None
    if d.get("errors"): print("tibber error:", d["errors"][0].get("message", "")[:120])
    return d.get("data")
out = {}
info = tib("""{viewer{homes{size type numberOfResidents primaryHeatingSource hasVentilationSystem mainFuseSize
  features{realTimeConsumptionEnabled} meteringPointData{gridCompany priceAreaCode energyTaxType estimatedAnnualConsumption}
  currentSubscription{validFrom status}}}}""")
out["home"] = info
homes = len(info["viewer"]["homes"]) if info else 0
print("homes:", homes)
node = "nodes{from to consumption cost unitPrice unitPriceVAT}"
out["monthly"] = tib("{viewer{homes{consumption(resolution:MONTHLY,last:48){%s}}}}" % node)
out["daily"] = tib("{viewer{homes{consumption(resolution:DAILY,last:800){%s}}}}" % node)
pages, cur = [[] for _ in range(homes)], None
for h in range(homes):
    before = ""
    for _ in range(20):
        d = tib("{viewer{homes{consumption(resolution:HOURLY,last:700%s){pageInfo{startCursor hasPreviousPage} %s}}}}" % (before, node))
        c = d and d["viewer"]["homes"][h]["consumption"]
        if not c or not c["nodes"]: break
        pages[h] = c["nodes"] + pages[h]
        if not c["pageInfo"]["hasPreviousPage"]: break
        before = ',before:"%s"' % c["pageInfo"]["startCursor"]
out["hourly"] = pages
print("hours:", [len(p) for p in pages])
end = dt.date.today() - dt.timedelta(days=1); start = end - dt.timedelta(days=600)
try:
    u = f"https://archive-api.open-meteo.com/v1/archive?latitude=55.47&longitude=13.02&start_date={start}&end_date={end}&hourly=temperature_2m&timeformat=unixtime&timezone=UTC"
    out["temp"] = json.load(urllib.request.urlopen(u, timeout=90))["hourly"]; print("temps:", len(out["temp"]["time"]))
except Exception as e: print("weather failed", type(e).__name__)
try: out["nibe"] = json.load(open("nibe.json"))
except OSError: print("no nibe")
r = subprocess.run(["openssl","cms","-encrypt","-binary","-aes-256-cbc","-outform","DER","-out","usage.cms","analysis-cert.pem"], input=json.dumps(out).encode(), check=True)
# run 20270101
