"""Reads the heat pump from myUplink into nibe.json (kept out of site/ and git).
This repo and its logs are public: never print or publish a reading from here."""
import json, os, time, urllib.parse, urllib.request

API = "https://api.myuplink.com"
WANT = {"40013": "hotwater", "43084": "heater", "40025": "air", "45001": "alarm", "47275": "filter_months"}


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
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "nibe.json"), "w") as f:
    json.dump(out, f)
print("heat pump: got", len(out) - 1, "of", len(WANT), "values")
