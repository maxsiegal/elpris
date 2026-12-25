"""Reads the heat pump from myUplink into nibe.json (kept out of site/ and git).
This repo and its logs are public: never print or publish a reading from here."""
import json, os, re, time, urllib.parse, urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

API = "https://api.myuplink.com"
WANT = {"40013": "hotwater", "43084": "heater", "40025": "air", "45001": "alarm", "47275": "filter_months",
        "40067": "outdoor", "49994": "priority", "50004": "lux", "43427": "compressor", "43081": "heater_count",
        "47376": "stop_heater", "47007": "curve", "43416": "starts", "43420": "hours", "43424": "hours_water",
        "40079": "amp3", "40081": "amp2", "40083": "amp1"}


def call(path, data=None, token=None):
    h = {"Accept": "application/json", "User-Agent": "kindle-display/1.0"}
    if token:
        h["Authorization"] = "Bearer " + token
    body = urllib.parse.urlencode(data).encode() if data else None
    with urllib.request.urlopen(urllib.request.Request(API + path, body, h), timeout=30) as r:
        return json.load(r)


token = call("/oauth/token", {"grant_type": "client_credentials", "scope": "READSYSTEM",
                              "client_id": os.environ["MYUPLINK_ID"].strip(),
                              "client_secret": os.environ["MYUPLINK_SECRET"].strip()})["access_token"]
device = call("/v2/systems/me", token=token)["systems"][0]["devices"][0]["id"]
out = {"at": int(time.time())}
for p in call(f"/v2/devices/{device}/points", token=token):
    if p["parameterId"] in WANT:
        out[WANT[p["parameterId"]]] = p["value"]
    if p["parameterId"] == "50249":  # "Next periodic increase: 07 . 01 . 2027"
        m = re.search(r"(\d+) *\. *(\d+) *\. *(\d{4})", p["parameterName"])
        today = datetime.now(ZoneInfo("Europe/Stockholm")).date()
        out["periodic"] = bool(m) and tuple(map(int, m.groups())) == (today.day, today.month, today.year)
out["water"] = out.get("priority") == 20
out["lux"] = out.get("lux") == 1
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "nibe.json"), "w") as f:
    json.dump(out, f)
print("heat pump: got", sum(v in out for v in WANT.values()), "of", len(WANT), "values")
