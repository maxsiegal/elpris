"""Adds this run's nibe.json to the encrypted heat pump log, site/history.enc.
The log lives only on the published site, so each run downloads and extends it.
Same format as frames.enc: IV in hex, a newline, AES-256-CBC. Contents: JSON lines."""
import json, os, re, secrets, subprocess, sys, time, urllib.error, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
URL = os.environ.get("HISTORY_URL", "https://maxsiegal.github.io/elpris/history.enc")
KEEP = 400 * 86400

key = os.environ.get("KINDLE_KEY", "").strip()
if not re.fullmatch(r"[0-9a-f]{64}", key):
    print("no valid KINDLE_KEY, not logging")
    sys.exit()


def crypt(data, iv, *flags):
    return subprocess.run(["openssl", "enc", "-aes-256-cbc", "-K", key, "-iv", iv, *flags],
                          input=data, capture_output=True)


def download():
    for wait in (5, 20, 60, None):
        try:
            with urllib.request.urlopen(f"{URL}?{time.time_ns()}", timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None  # first run
            err = e
        except OSError as e:
            err = e
        if wait is None:
            sys.exit(f"could not read the old log, stopping so it is not lost: {err}")
        time.sleep(wait)


rows, old = [], download()
if old:
    r = crypt(old[33:], old[:32].decode(), "-d")
    try:
        rows = [json.loads(x) for x in r.stdout.decode().splitlines()] if r.returncode == 0 else []
    except ValueError:
        rows = []
    if not rows:
        print("old log is unreadable with this key, starting a new one")
try:
    rows.append(json.load(open(os.path.join(ROOT, "nibe.json"))))
except FileNotFoundError:
    pass
rows = [x for x in rows if x["at"] > time.time() - KEEP]
if rows:
    iv = secrets.token_hex(16)
    enc = crypt("\n".join(json.dumps(x, separators=(",", ":")) for x in rows).encode(), iv)
    enc.check_returncode()
    with open(os.path.join(ROOT, "site", "history.enc"), "wb") as f:
        f.write(iv.encode() + b"\n" + enc.stdout)
print("heat pump log:", len(rows), "entries")
