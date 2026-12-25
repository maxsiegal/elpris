"""Tests the myUplink login and lists which values the heat pump offers.
The logs of this repo are public, so it prints names and units only: never
readings, serial numbers, addresses or system ids."""
import json, os, sys, urllib.error, urllib.parse, urllib.request

API = "https://api.myuplink.com"
ENUMS = "43389 49994 43427 44259 50249 43113 43081 47376 50004 45001 44262 43108 49993 43084 40067 47007 47275 43416 43420 43424 40083 40081 40079".split()


def call(path, data=None, token=None):
    h = {"Accept": "application/json", "User-Agent": "kindle-display/1.0"}
    if token:
        h["Authorization"] = "Bearer " + token
    body = urllib.parse.urlencode(data).encode() if data else None
    try:
        with urllib.request.urlopen(urllib.request.Request(API + path, body, h), timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        step = "login" if data else "reading"
        sys.exit(f"myUplink {step} failed: HTTP {e.code}")


cid, secret = os.environ.get("MYUPLINK_ID", "").strip(), os.environ.get("MYUPLINK_SECRET", "").strip()
if not cid or not secret:
    sys.exit("secrets missing: " + ", ".join(n for n, v in (("MYUPLINK_ID", cid), ("MYUPLINK_SECRET", secret)) if not v))
token = call("/oauth/token", {"grant_type": "client_credentials", "client_id": cid,
                              "client_secret": secret, "scope": "READSYSTEM"})["access_token"]
print("login ok")
systems = call("/v2/systems/me", token=token)["systems"]
print("systems:", len(systems))
for s in systems:
    for d in s["devices"]:
        print("device:", d.get("product", {}).get("name"), "-", d.get("connectionState"))
        for p in call(f"/v2/devices/{d['id']}/points", token=token):
            if p["parameterId"] in ENUMS:  # what the codes mean, not the current one
                print(p["parameterId"], "|", p["parameterName"].replace("\u00ad", "").split(":")[0], "|",
                      p["parameterUnit"], "|", type(p["value"]).__name__, "|",
                      {e["value"]: e["text"] for e in p.get("enumValues") or []})
