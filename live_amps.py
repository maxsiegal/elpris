"""Takes a short snapshot of all heat pump values. The output is
encrypted to analysis-cert.pem; the public log shows progress only."""
import json, os, re, subprocess, time, urllib.parse, urllib.request

RUN = 17  # change to start another run
MINUTES = 0.4
API = "https://api.myuplink.com"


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
        p = call(f"/v2/devices/{dev}/points", token=token)
        rows.append({"t": time.time(), **{x["parameterId"]: [x["value"], x["timestamp"], x["parameterName"], x["parameterUnit"]] for x in p}})
    except Exception as e:
        print("skip", type(e).__name__)
    time.sleep(10)
log, key = [], os.environ.get("KINDLE_KEY", "").strip()
if re.fullmatch(r"[0-9a-f]{64}", key):  # the hourly log, passed on under the other key
    try:
        old = urllib.request.urlopen("https://maxsiegal.github.io/elpris/history.enc", timeout=30).read()
        d = subprocess.run(["openssl", "enc", "-d", "-aes-256-cbc", "-K", key, "-iv", old[:32].decode()],
                           input=old[33:], capture_output=True, check=True).stdout
        log = [json.loads(x) for x in d.decode().splitlines()]
    except Exception as e:
        print("no log:", type(e).__name__)
rows.append({"log": log})
subprocess.run(["openssl", "cms", "-encrypt", "-binary", "-aes-256-cbc", "-outform", "DER", "-out", "amps.cms",
                "analysis-cert.pem"], input=json.dumps(rows).encode(), check=True)
print("samples:", len(rows))
