"""Pre-renders site/kindle.html as grayscale PNGs for a jailbroken Kindle
Paperwhite 11 (1236x1648), one image per hour from now until prices run out.

site/frames.tar.gz   <hours since 1970>.png for each hour; the Kindle picks by clock
site/dashboard.png   the current hour, for looking at in a browser
site/frames.enc      the same images plus heat pump data, encrypted with KINDLE_KEY
                     (32 hex characters of IV, a newline, then AES-256-CBC)

Needs: pip install playwright pillow; playwright install chromium"""
import datetime as dt
import functools
import http.server
import io
import json
import os
import re
import secrets
import subprocess
import tarfile
import threading
import time

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(ROOT, "site")
W, H = 1236, 1648

handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=SITE)
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()

slots = json.load(open(os.path.join(SITE, "prices.json")))["slots"]
hours = sorted({int(dt.datetime.fromisoformat(s[0]).timestamp()) // 3600 for s in slots})
now = int(time.time()) // 3600
hours = [h for h in hours if h >= now]
if not hours:
    raise SystemExit("prices.json has no current prices")


def heat_pump():
    try:
        n = json.load(open(os.path.join(ROOT, "nibe.json")))
    except FileNotFoundError:
        return None
    f = json.load(open(os.path.join(ROOT, "filter.json")))
    cleaned = f["cleaned"]
    if cleaned:
        months = n.get("filter_months") or 0
        days = 30 * int(months) if 1 <= months <= 24 else 90
        n["filter"] = dt.datetime.fromisoformat(cleaned).timestamp() + days * 86400
        if f.get("replaced"):  # NIBE: a new filter after about a year
            n["filter_new"] = dt.datetime.fromisoformat(f["replaced"]).timestamp() + 365 * 86400 <= n["filter"]
    return n


def message(text, size, height):
    """A white image with one centred line, for the Kindle's own notices."""
    im = Image.new("L", (W, height), 255)
    ImageDraw.Draw(im).text((W / 2, height / 2), text, 0, ImageFont.load_default(size), "mm")
    return im


def render(page, preview=None):
    """All hours as a tar.gz, in memory. The Kindle hangs upside down (its power
    button is on the bottom edge), so everything in the archive is turned 180 degrees."""
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as tar:
        def add(name, im):
            buf = io.BytesIO()
            im.transpose(Image.Transpose.ROTATE_180).save(buf, "PNG")
            info = tarfile.TarInfo(name)
            info.size, info.mtime = buf.tell(), int(time.time())
            buf.seek(0)
            tar.addfile(info, buf)

        add("none.png", message("No current prices. Check the Wi-Fi.", 56, H))
        add("low.png", message("Battery low - please charge", 40, 64))
        for h in hours:
            page.clock.set_fixed_time(dt.datetime.fromtimestamp(h * 3600 + 60, dt.timezone.utc))
            page.evaluate("draw()")
            im = Image.open(io.BytesIO(page.screenshot())).convert("L")
            if preview and h == hours[0]:
                im.save(preview, "PNG")
            add(f"{h}.png", im)
    return out.getvalue()


with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get("CHROME"))
    page = browser.new_page(viewport={"width": W, "height": H})
    page.clock.set_fixed_time(dt.datetime.fromtimestamp(hours[0] * 3600 + 60, dt.timezone.utc))
    page.goto(f"http://127.0.0.1:{srv.server_port}/kindle.html")
    page.wait_for_function("ready")
    with open(os.path.join(SITE, "frames.tar.gz"), "wb") as f:
        f.write(render(page, os.path.join(SITE, "dashboard.png")))
    key = os.environ.get("KINDLE_KEY", "").strip()
    if re.fullmatch(r"[0-9a-f]{64}", key):
        page.evaluate("n => { N = n }", heat_pump())
        page.evaluate("b => { B = b }", json.load(open(os.path.join(ROOT, "bins.json"))))
        iv = secrets.token_hex(16)
        enc = subprocess.run(["openssl", "enc", "-aes-256-cbc", "-K", key, "-iv", iv],
                             input=render(page, os.environ.get("PRIVATE_PREVIEW")), capture_output=True, check=True).stdout
        with open(os.path.join(SITE, "frames.enc"), "wb") as f:
            f.write(iv.encode() + b"\n" + enc)
        print("wrote encrypted images")
    elif key:
        print("KINDLE_KEY is not 64 hex characters, skipping encrypted images")
    browser.close()
print(f"wrote {len(hours)} images")
