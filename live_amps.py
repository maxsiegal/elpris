"""Samples the heat pump's current sensors for a few minutes. The output is
encrypted to analysis-cert.pem; the public log shows progress only."""
import json, os, subprocess, time, urllib.parse, urllib.request

RUN = 3  # change to start another run
MINUTES = 0.4
API = "https://api.myuplink.com"
IDS = "40079,40081,40083,43084,43427,49994,47376,47137,47370,40067,40013"


def call(path, data=None, token=None):
    h = {"Accept": "application/json", "User-Agent": "kindle-display/1.0"}
    if token:
        h["Authorization"] = "Bearer " + token
    body = urllib.parse.urlencode(data).encode() if data else None
    with urllib.request.urlopen(urllib.request.Request(API + path, body, h), timeout=20) as r:
        return json.load(r)


token = call("/oauth/token", {"grant_type": "client_credentials", "scope": "READSYSTEM",
                              "client_id": os.environ["MYUPLINK_ID"].strip(),
                              "client_secret": os.environ["MYUPLINK_SECRET"].strip()})["access_token"]
dev = call("/v2/systems/me", token=token)["systems"][0]["devices"][0]["id"]
rows, end = [], time.time() + MINUTES * 60
print("sampling", flush=True)
while time.time() < end:
    try:
        p = call(f"/v2/devices/{dev}/points?parameters={IDS}", token=token)
        rows.append({"t": time.time(), **{x["parameterId"]: [x["value"], x["timestamp"]] for x in p}})
    except Exception as e:
        print("skip", type(e).__name__)
    time.sleep(10)
subprocess.run(["openssl", "cms", "-encrypt", "-binary", "-aes-256-cbc", "-outform", "DER", "-out", "amps.cms",
                "analysis-cert.pem"], input=json.dumps(rows).encode(), check=True)
print("samples:", len(rows))
