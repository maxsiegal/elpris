"""Writes site/prices.json. Uses Tibber if TIBBER_TOKEN is set, otherwise the
public spot price for ZONE. Standard library only."""
import json, os, sys, urllib.error, urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "site", "prices.json")
ZONE = os.environ.get("ZONE", "SE4")
UA = {"User-Agent": "kindle-elpris/1.0"}
QUERY = """{ viewer { homes { currentSubscription {
  priceInfo(resolution: QUARTER_HOURLY) {
    today { total startsAt } tomorrow { total startsAt } } } } } }"""


def get(req):
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def tibber(token):
    d = get(urllib.request.Request(
        "https://api.tibber.com/v1-beta/gql",
        data=json.dumps({"query": QUERY}).encode(),
        headers={**UA, "Authorization": "Bearer " + token,
                 "Content-Type": "application/json"}))
    if d.get("errors"):
        sys.exit("Tibber error: " + d["errors"][0].get("message", "unknown"))
    for home in d["data"]["viewer"]["homes"]:
        info = (home.get("currentSubscription") or {}).get("priceInfo")
        if info and info.get("today"):
            return [[p["startsAt"], round(p["total"] * 100, 2)]
                    for p in info["today"] + (info.get("tomorrow") or [])]
    sys.exit("Tibber returned no home with an active price")


def spot():
    now, slots = datetime.now(ZoneInfo("Europe/Stockholm")), []
    for add in (0, 1):
        day = (now + timedelta(days=add)).strftime("%Y/%m-%d")
        url = f"https://www.elprisetjustnu.se/api/v1/prices/{day}_{ZONE}.json"
        try:
            slots += [[p["time_start"], round(p["SEK_per_kWh"] * 100, 2)]
                      for p in get(urllib.request.Request(url, headers=UA))]
        except urllib.error.HTTPError as e:
            if not (add and e.code == 404):  # tomorrow is not out until ~13:00
                raise
    return slots


token = os.environ.get("TIBBER_TOKEN", "").strip()
slots = tibber(token) if token else spot()
label = "Tibber price, incl. tax" if token else f"Spot price {ZONE}, before tax and fees"
with open(OUT, "w") as f:
    json.dump({"label": label, "slots": slots}, f, separators=(",", ":"))
print(label, len(slots), "slots")
